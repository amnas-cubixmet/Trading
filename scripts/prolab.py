"""Separate optional research process. Does not start the web or stream services."""

import argparse
import json

from backend import stocks
from backend.intel import studies


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("list", "qlib", "panel", "finrl", "sentiment"))
    parser.add_argument("--key")
    parser.add_argument("--boost", action="store_true")
    parser.add_argument("--steps", type=int, default=1024)
    parser.add_argument("--horizon", type=int, choices=(1, 5, 20), default=1)
    parser.add_argument("--local-model")
    parser.add_argument("--licence-reviewed", action="store_true")
    args = parser.parse_args()
    options = {}
    for name, _, key, _ in stocks.snapshots():
        if key and key.startswith(("NSE_EQ|", "BSE_EQ|")):
            options.setdefault(key, name)
    if args.mode == "list":
        for k, v in options.items():
            print(k, v)
        return
    if args.key not in options:
        parser.error("Select a verified local cash key using list")
    request = studies.Study(dataset=options[args.key], horizon=args.horizon)
    result = studies.execute(
        request,
        mode=args.mode,
        boost=args.boost,
        steps=args.steps,
        folder=args.local_model,
        licence=args.licence_reviewed,
    )
    print(json.dumps(result, allow_nan=False))
    if result["outcome"] != "Evaluated":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
