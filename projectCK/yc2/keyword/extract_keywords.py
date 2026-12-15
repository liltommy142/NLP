"""Rank Chinese search terms by how many unique YC2 posts contain them."""

import argparse
import json
import re
import sqlite3
import sys
from contextlib import closing
from collections import Counter
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from core.yc2_progress import facebook_post_id


HAN_TEXT = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U000323af]+")


def captions(paths):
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
                post_id = facebook_post_id(post_id) or post_id
                if post_id in seen_ids:
                    continue
                seen_ids.add(post_id)
                yield post_id, caption


def terms(caption):
    return {text[start:start + size] for text in HAN_TEXT.findall(caption)
            for size in (2, 3, 4) for start in range(len(text) - size + 1)}


def incremental_counts(paths, minimum, cache):
    # A temporary snapshot also detects removed posts and corrected captions.
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, caption TEXT) WITHOUT ROWID")
        db.execute("CREATE TABLE IF NOT EXISTS counts(term TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID")
        db.execute("CREATE TEMP TABLE current(id TEXT PRIMARY KEY, caption TEXT) WITHOUT ROWID")
        db.executemany("INSERT INTO current VALUES(?,?)", captions(paths))
        delta = Counter()

        def flush():
            db.executemany("INSERT INTO counts VALUES(?,?) ON CONFLICT(term) DO UPDATE SET n=n+excluded.n",
                           delta.items())
            delta.clear()

        for before, after, sign in [("posts", "current", -1), ("current", "posts", 1)]:
            for (caption,) in db.execute(f"SELECT a.caption FROM {before} a LEFT JOIN {after} b "
                                         "ON a.id=b.id WHERE b.id IS NULL OR a.caption!=b.caption"):
                if sign == 1:
                    delta.update(terms(caption))
                else:
                    delta.subtract(terms(caption))
                if len(delta) >= 100000:
                    flush()
        flush()
        db.execute("DELETE FROM counts WHERE n<=0")
        db.execute("DELETE FROM posts WHERE id NOT IN (SELECT id FROM current)")
        db.execute("INSERT INTO posts SELECT * FROM current WHERE true ON CONFLICT(id) "
                   "DO UPDATE SET caption=excluded.caption WHERE caption!=excluded.caption")
        return (db.execute("SELECT COUNT(*) FROM posts").fetchone()[0],
                Counter(dict(db.execute("SELECT term,n FROM counts WHERE n>=?", (minimum,)))))


def extract(paths, min_posts, limit, cache=None):
    if cache:
        total, counts = incremental_counts(paths, min_posts, cache)
    else:
        total = 0
        counts = Counter()
        for _, caption in captions(paths):
            total += 1
            counts.update(terms(caption))

    # A shorter fragment adds little if a longer term contains it in nearly all posts.
    fragments = set()
    for term, count in counts.items():
        if len(term) <= 2 or count < min_posts:
            continue
        for fragment in (term[:-1], term[1:]):
            if count * 100 >= counts[fragment] * 95:
                fragments.add(fragment)

    ranked = sorted((t for t in counts if counts[t] >= min_posts and t not in fragments),
                    key=lambda term: (-counts[term], -len(term), term))
    keywords = [
        {"keyword": term, "post_count": counts[term]}
        for term in ranked
    ][:limit]
    return {"unique_posts": total, "keywords": keywords}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="YC2 JSONL files")
    parser.add_argument("--limit", type=int, help="maximum keywords to return (default: all eligible keywords)")
    parser.add_argument("--min-posts", type=int, default=20)
    parser.add_argument("--cache", type=Path, help="SQLite cache for successive snapshots")
    parser.add_argument("--quiet", action="store_true", help="print only a summary")
    parser.add_argument("--output", type=Path, help="write the keyword list as UTF-8 JSON")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.min_posts < 1:
        parser.error("--limit and --min-posts must be positive")
    if args.output and args.output.resolve() in {path.resolve() for path in args.inputs}:
        parser.error("the output must differ from each input")
    if args.cache and args.cache.resolve() in {p.resolve() for p in [*args.inputs, args.output] if p}:
        parser.error("the SQLite cache must differ from input and output")
    try:
        results = extract(args.inputs, args.min_posts, args.limit, args.cache)
        if args.output:
            args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(f"Unique posts: {results['unique_posts']:,}")
    if args.quiet:
        print(f"Eligible keywords: {len(results['keywords']):,}")
        return
    for row in results["keywords"]:
        print(f"{row['keyword']}\t{row['post_count']:,}")


if __name__ == "__main__":
    main()
