"""Export reviewable contracts from a clean, disposable database."""

import json
import tempfile
from pathlib import Path

from backend import main, store
from backend.intel import experiments, patterns, scans, scores, service
from backend.lab import jobs
from backend.lab.agents import registry
from backend.lab.models import REGISTRY


def export(folder):
    original = store.ROOT
    try:
        with tempfile.TemporaryDirectory() as tmp:
            store.ROOT = Path(tmp)
            store.boot()
            jobs.init()
            with store.transaction() as db:
                sql = [
                    row[0]
                    for row in db.execute(
                        "select sql from sqlite_master where type in ('table','trigger') order by type,name"
                    )
                ]
            (folder / "schema.sql").write_text(
                ";\n\n".join(sql) + ";\n", encoding="utf-8"
            )
    finally:
        store.ROOT = original
    for name, data in [
        ("openapi", main.app.openapi()),
        (
            "registry",
            {
                "skills": registry(),
                "reviewRoles": service.ROLES,
                "patternVersion": patterns.VERSION,
                "patterns": patterns.NAMES,
                "dailyExperiments": experiments.RULES,
                "momentumWeights": scores.WEIGHTS,
                "standaloneScreens": sum(key.count(".") < 2 for key in scans.BUILTINS),
                "totalScreens": len(scans.BUILTINS),
                "models": {name: method for name, (_, method) in REGISTRY.items()},
            },
        ),
    ]:
        (folder / (name + ".json")).write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    export(Path("docs"))
