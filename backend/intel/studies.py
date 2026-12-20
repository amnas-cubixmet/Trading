"""Record fixed research and explicitly requested offline challengers separately."""

import json
import threading
import time
from contextlib import closing
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import evidence, provider, stocks, store
from . import panel

lock = threading.Lock()


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: str = Field(min_length=1, max_length=200)
    horizon: Literal[1, 5, 20] = 1


def execute(
    request, *, mode="panel", boost=False, steps=1024, folder=None, licence=False
):
    sha, bars = stocks.read(request.dataset)
    item = bars[-1]
    stamp = time.time()
    body = dict(
        created=stamp,
        digest=sha,
        instrument=item["instrument"],
        source=item["provider"],
        session=item["time"],
        mode=mode,
        boost=boost,
        promotion=False,
    )
    if not lock.acquire(blocking=False):
        raise ValueError("Another study is running")
    try:
        if mode == "sentiment":
            from .isolated import sentiment

            now = provider.now()
            meta = item["metadata"]
            with closing(store.connect()) as db:
                releases = evidence.records(db, meta, now, only_today=True)["today"]
            body.update(sentiment(meta, releases, now, folder, licence))
        else:
            data, manifest = panel.cohort(request.dataset)
            body.update(manifest)
            if mode == "finrl":
                from .isolated import allocation

                body.update(allocation(data, steps))
            elif mode in ("panel", "qlib"):
                body.update(panel.study(data, request.horizon, mode == "qlib", boost))
            else:
                raise ValueError("Unknown study")
        body["outcome"] = "Evaluated"
    except Exception as exc:
        # Never store model paths, document contents, provider tokens or exceptions.
        body.update(
            outcome="Insufficient evidence",
            problem=str(exc)
            if type(exc) is ValueError and not folder
            else type(exc).__name__,
        )
        if mode == "sentiment" and str(exc) == "NO VERIFIED NEWS TODAY":
            body["problem"] = "NO VERIFIED NEWS TODAY"
    finally:
        lock.release()
    serialized = json.dumps(body, allow_nan=False)
    with store.transaction() as db:
        trial = db.execute(
            "insert into research_trials(at,kind,digest,holding,outcome,body) values(?,?,?,?,?,?)",
            (
                stamp,
                "panel",
                sha,
                request.horizon if mode in ("panel", "qlib") else None,
                body["outcome"],
                serialized,
            ),
        ).lastrowid
    return dict(id=trial, **json.loads(serialized))


def history(dataset):
    sha, _ = stocks.read(dataset)
    with closing(store.connect()) as db:
        return [
            dict(id=i, **json.loads(raw))
            for i, raw in db.execute(
                "select id,body from research_trials where digest=? and kind='panel' order by id desc limit 20",
                (sha,),
            )
        ]
