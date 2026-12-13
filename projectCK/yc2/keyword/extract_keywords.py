"""Rank Chinese search terms by how many unique YC2 posts contain them."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path


HAN_TEXT = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U000323af]+")


def extract(paths, min_posts, limit):
    counts = Counter()
    seen_ids = set()
    for path in paths:
        with path.open(encoding="utf-8-sig") as source:
            for number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    post_id = row["post_id"]
                    caption = row["caption"]
                    if not isinstance(post_id, str) or not post_id or not isinstance(caption, str):
                        raise ValueError("expected a post ID and a caption")
                except (KeyError, TypeError, ValueError) as error:
                    raise ValueError(f"{path}:{number}: {error}") from error
                if post_id in seen_ids:
                    continue
                seen_ids.add(post_id)
                terms = set()
                for text in HAN_TEXT.findall(caption):
                    for length in (2, 3, 4):
                        terms.update(text[start:start + length] for start in range(len(text) - length + 1))
                counts.update(terms)

    # A shorter fragment adds little if a longer term contains it in nearly all posts.
    fragments = set()
    for term, count in counts.items():
        if len(term) <= 2 or count < min_posts:
            continue
        for fragment in (term[:-1], term[1:]):
            if count * 100 >= counts[fragment] * 95:
                fragments.add(fragment)

    ranked = sorted(counts, key=lambda term: (-counts[term], -len(term), term))
    keywords = [
        {"keyword": term, "post_count": counts[term]}
        for term in ranked
        if counts[term] >= min_posts and term not in fragments
    ][:limit]
    return {"unique_posts": len(seen_ids), "keywords": keywords}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="YC2 JSONL files")
    parser.add_argument("--limit", type=int, help="maximum keywords to return (default: all eligible keywords)")
    parser.add_argument("--min-posts", type=int, default=20)
    parser.add_argument("--output", type=Path, help="write the keyword list as UTF-8 JSON")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.min_posts < 1:
        parser.error("--limit and --min-posts must be positive")
    if args.output and args.output.resolve() in {path.resolve() for path in args.inputs}:
        parser.error("the output must differ from each input")
    try:
        results = extract(args.inputs, args.min_posts, args.limit)
        if args.output:
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Unique posts: {results['unique_posts']:,}")
    for row in results["keywords"]:
        print(f"{row['keyword']}\t{row['post_count']:,}")


if __name__ == "__main__":
    main()
