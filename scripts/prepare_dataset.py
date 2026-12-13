"""Collect a bounded, reproducible live collection from TMDB discovery lists."""
import argparse
import json
import tempfile
from itertools import zip_longest
from pathlib import Path
from flask import Flask

from app.services.catalog import content_key
from app.services.tmdb import TMDB, UpstreamError
from config import configure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=600, choices=range(20, 2001),
                        metavar="20..2000")
    parser.add_argument("--enrich", type=int, default=60, metavar="0..SIZE",
                        help="Maximum titles to enrich with credits and keywords")
    args = parser.parse_args()
    if not 0 <= args.enrich <= args.size:
        parser.error("--enrich must be in the range 0..SIZE")
    context = Flask(__name__)
    configure(context)
    config = context.config
    if config["DEMO_MODE"]:
        parser.error("Set DEMO_MODE=false for live collection. Use scripts.seed_demo_data for demo.")
    tmdb = TMDB(config)
    catalog = {}
    queues = {"movie": {}, "tv": {}}
    targets = {"movie": (args.size + 1) // 2, "tv": args.size // 2}
    for page in range(1, 101):
        for kind, limit in targets.items():
            if len(queues[kind]) >= limit:
                continue
            rows, _ = tmdb.listing(f"discover/{kind}", kind, page=page, include_adult="false",
                                   sort_by="popularity.desc")
            for row in rows:
                queues[kind][content_key(row)] = row
                if len(queues[kind]) >= limit:
                    break
        if all(len(queues[kind]) >= limit for kind, limit in targets.items()):
            break
    for movie, show in zip_longest(queues["movie"].values(), queues["tv"].values()):
        for row in (movie, show):
            if row:
                catalog[content_key(row)] = row
    if not catalog:
        raise SystemExit("TMDB returned no valid titles. Existing dataset kept.")
    enriched = 0
    for key, row in list(catalog.items())[:args.enrich]:
        try:
            catalog[key] = tmdb.detail(row["content_type"], row["tmdb_id"])
            enriched += 1
        except UpstreamError as exc:
            if exc.status == 404:
                catalog.pop(key)
            else:
                print("Enrichment stopped when TMDB became unavailable.")
                break
    # Store metadata used by ranking only. Regional availability is queried live.
    rows = [{k: v for k, v in row.items() if k not in ("availability", "full")}
            for row in catalog.values()]
    target = Path(config["DATASET_PATH"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".tmp",
                                     dir=target.parent, delete=False) as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=2)
        temporary = Path(handle.name)
    try:
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Prepared {len(rows)} titles. Enriched {enriched} with detailed metadata.")


if __name__ == "__main__":
    try:
        main()
    except UpstreamError as exc:
        raise SystemExit(str(exc)) from None
