"""Report catalog coverage and list diversity, or relevance with provided labels."""
import argparse
import json
from pathlib import Path

from app import create_app
from app.services.catalog import content_key


def summarize(rankings, item_count, labels):
    coverage = len({content_key(row) for rows in rankings for row in rows}) / max(1, item_count)
    diversity = []
    for rows in rankings:
        pairs = [(a, b) for index, a in enumerate(rows) for b in rows[index + 1:]]
        overlaps = []
        for a, b in pairs:
            left, right = set(a.get("genres", [])), set(b.get("genres", []))
            if left or right:
                overlaps.append(1 - len(left & right) / len(left | right))
        if overlaps:
            diversity.append(sum(overlaps) / len(overlaps))
    result = dict(coverage=coverage, genre_diversity=sum(diversity) / len(diversity) if diversity else 0)
    if labels:
        precision, recall, reciprocal = [], [], []
        for rows, relevant in zip(rankings, labels, strict=True):
            matches = [i for i, row in enumerate(rows, 1) if content_key(row) in relevant]
            precision.append(len(matches) / max(1, len(rows)))
            recall.append(len(matches) / len(relevant))
            reciprocal.append(1 / matches[0] if matches else 0)
        result.update(precision_at_k=sum(precision) / len(precision),
                      recall_at_k=sum(recall) / len(recall),
                      mrr=sum(reciprocal) / len(reciprocal))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=10, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--labels", type=Path, help="JSON list of preference profiles and held-out relevant keys")
    args = parser.parse_args()
    app = create_app()
    model = app.extensions["ranker"].get()
    labels = []
    if args.labels:
        cases = json.loads(args.labels.read_text(encoding="utf-8"))
        if not cases or any(not case.get("relevant") for case in cases):
            parser.error("Provide one or more cases with nonempty held-out relevant lists.")
        profiles = [case.get("preferences", {}) for case in cases]
        labels = [set(case["relevant"]) for case in cases]
    else:
        profiles = [{"favourite_genres": [genre]} for genre in ("Comedy", "Drama", "Science Fiction", "Adventure")]
    rankings = [model.rank(profile, limit=args.k) for profile in profiles]
    baseline = []
    for profile in profiles:
        eligible = [row for row in model.rows
                    if (not profile.get("preferred_content_types")
                        or row["content_type"] in profile["preferred_content_types"])
                    and content_key(row) not in profile.get("selected_favourites", [])]
        baseline.append(sorted(eligible, key=lambda row: (
            -(row.get("popularity") or 0), content_key(row)))[:args.k])
    print(json.dumps(dict(k=args.k, scenarios=len(profiles), has_ground_truth=bool(labels),
                          ranking=summarize(rankings, len(model.rows), labels),
                          popularity_baseline=summarize(baseline, len(model.rows), labels)), indent=2))


if __name__ == "__main__":
    main()
