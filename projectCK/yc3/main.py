import argparse
import asyncio
import json
import math

from decimal import Decimal
from pathlib import Path

from crawler import (
    check_browser,
    build_post_record,
    deduplicate_posts,
    prepare_post_images,
)

from matching import (
    contains_han,
    is_matching,
    match_post_images,
    create_ocr_client,
)


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
COOKIE_FILE = BASE_DIR / "cookies.json"
RESULT_FILE = DATA_DIR / "result.jsonl"

GROUP_ID = "1792625541124212"
GROUP_URL = f"https://www.facebook.com/groups/{GROUP_ID}/"

VERSION = "0.1.0"
MAX_EVALUATED_POSTS = 10


def evaluate_post(
    client,
    post: dict,
    base_dir: str | Path,
    model: str | None = None,
) -> dict:
    """Chuẩn bị ảnh và đánh giá một bài viết."""

    if post.get("status") not in {
        "pending",
        "skipped",
        "no_image",
    }:
        raise ValueError("Bài viết không ở trạng thái trước OCR")

    result = prepare_post_images(
        post=post,
        base_dir=base_dir,
    )

    result["similarity"] = None
    result["matched"] = None
    result["ocr_results"] = []
    result["ocr_success_count"] = 0
    result["ocr_error_count"] = 0

    preparation_status = result["status"]

    if preparation_status in {
        "skipped",
        "no_image",
        "error",
    }:
        return result

    matching_result = match_post_images(
        client=client,
        caption=result["caption"],
        image_paths=result["images"],
        model=model,
    )

    result["similarity"] = matching_result["similarity"]
    result["matched"] = matching_result["matched"]
    result["ocr_results"] = matching_result["image_results"]
    result["ocr_success_count"] = matching_result["success_count"]
    result["ocr_error_count"] = matching_result["error_count"]
    result["status"] = matching_result["status"]

    if preparation_status == "partial" and result["status"] == "completed":
        result["status"] = "partial"

    if result["status"] == "partial":
        similarity = result["similarity"]

        result["matched"] = (
            True if similarity is not None and is_matching(similarity) else None
        )

    return result


def evaluate_user_posts(
    client,
    user_id: str,
    user_link: str,
    posts: list[dict],
    base_dir: str | Path = BASE_DIR,
    model: str | None = None,
) -> list[dict]:
    """Đánh giá toàn bộ bài chứa chữ Hán."""

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id không hợp lệ")

    if not isinstance(user_link, str) or not user_link.strip():
        raise ValueError("user_link không hợp lệ")

    unique_posts = deduplicate_posts(posts)

    for post in unique_posts:
        if post["user_id"] != user_id:
            raise ValueError("Bài viết không thuộc user đang đánh giá")

        if post["user_link"] != user_link:
            raise ValueError("user_link không nhất quán")

    results = []

    for post in unique_posts:
        if not contains_han(post["caption"]):
            result = dict(post)
            result["status"] = "skipped"
            results.append(result)
            continue

        result = evaluate_post(
            client=client,
            post=post,
            base_dir=base_dir,
            model=model,
        )

        results.append(result)

    return results


def summarize_user(
    user_id: str,
    user_link: str,
    posts: list[dict],
) -> dict:
    """Tổng hợp kết quả matching của một user."""

    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id không hợp lệ")

    if not isinstance(user_link, str) or not user_link.strip():
        raise ValueError("user_link không hợp lệ")

    unique_posts = {}

    for post in posts:
        if post.get("user_id") != user_id:
            raise ValueError("Bài viết không thuộc user đang đánh giá")

        post_id = post.get("post_id")

        if not isinstance(post_id, str) or not post_id.strip():
            raise ValueError("Thiếu post_id hợp lệ")

        caption = post.get("caption", "")

        if not isinstance(caption, str):
            raise ValueError("Caption không hợp lệ")

        if post_id in unique_posts:
            previous = unique_posts[post_id]

            if previous.get("caption", "") != caption:
                raise ValueError(f"Caption không nhất quán: {post_id}")

            if (
                previous.get("status") != "completed"
                and post.get("status") == "completed"
            ):
                unique_posts[post_id] = post

            elif (
                previous.get("status") == "completed"
                and post.get("status") == "completed"
                and previous.get("similarity") != post.get("similarity")
            ):
                raise ValueError(f"Similarity không nhất quán: {post_id}")

            continue

        unique_posts[post_id] = post

    han_posts = [
        post for post in unique_posts.values() if contains_han(post.get("caption", ""))
    ]

    result = {
        "user_id": user_id,
        "user_link": user_link,
        "post_number": len(han_posts),
        "selected_count": 0,
        "evaluated_count": 0,
        "matched_count": 0,
        "incomplete_count": 0,
        "percent": None,
        "matched": None,
        "status": "pending",
    }

    if not han_posts:
        result["status"] = "no_han_posts"
        return result

    scores = []

    for post in han_posts:
        if post.get("status") == "no_image":
            continue
        if post.get("status") != "completed":
            result["incomplete_count"] += 1
            continue

        similarity = post.get("similarity")

        if (
            isinstance(similarity, bool)
            or not isinstance(similarity, (int, float))
            or not math.isfinite(similarity)
            or not 0.0 <= similarity <= 1.0
        ):
            raise ValueError(f"Similarity không hợp lệ: {post['post_id']}")

        scores.append(Decimal(str(similarity)))

    result["evaluated_count"] = len(scores)

    if result["incomplete_count"]:
        result["status"] = "incomplete"
        return result

    if not scores:
        result["status"] = "no_scorable_posts"
        return result

    selected = sorted(scores, reverse=True)[:MAX_EVALUATED_POSTS]
    result["selected_count"] = len(selected)
    result["matched_count"] = sum(is_matching(float(score)) for score in selected)
    percent = sum(selected) / Decimal(len(selected))

    result["percent"] = float(percent)
    result["matched"] = is_matching(result["percent"])
    result["status"] = "completed"

    return result


def export_jsonl(
    summaries: list[dict],
    output_path: str | Path = RESULT_FILE,
) -> int:
    """Xuất danh sách user hợp lệ sang JSONL."""

    path = Path(output_path)

    unique_summaries = {}
    unique_results = {}

    for summary in summaries:
        user_id = summary.get("user_id")

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id không hợp lệ")

        signature = {
            "user_link": summary.get("user_link"),
            "post_number": summary.get("post_number"),
            "percent": summary.get("percent"),
            "status": summary.get("status"),
        }

        if user_id in unique_summaries:
            if unique_summaries[user_id] != signature:
                raise ValueError(f"Kết quả không nhất quán: {user_id}")
        else:
            unique_summaries[user_id] = signature

        if summary.get("status") != "completed":
            continue

        percent = summary.get("percent")

        if (
            isinstance(percent, bool)
            or not isinstance(percent, (int, float))
            or not math.isfinite(percent)
            or not 0.0 <= percent <= 1.0
        ):
            raise ValueError("Percent không hợp lệ")

        if not is_matching(percent):
            continue

        user_link = summary.get("user_link")
        post_number = summary.get("post_number")

        if not isinstance(user_link, str) or not user_link.strip():
            raise ValueError("user_link không hợp lệ")

        if type(post_number) is not int or post_number <= 0:
            raise ValueError("post_number không hợp lệ")

        unique_results[user_id] = {
            "user_link": user_link,
            "post_number": post_number,
            "percent": percent,
        }

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temp_path = path.with_name(path.name + ".tmp")

    try:
        with temp_path.open(
            "w",
            encoding="utf-8",
        ) as file:
            for record in unique_results.values():
                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                    + "\n"
                )

        temp_path.replace(path)

    finally:
        if temp_path.exists():
            temp_path.unlink()

    return len(unique_results)


def run_pipeline(
    client,
    users: list[dict],
    base_dir: str | Path = BASE_DIR,
    output_path: str | Path = RESULT_FILE,
    model: str | None = None,
) -> dict:
    """Điều phối đánh giá nhiều user và xuất JSONL."""

    if not isinstance(users, list):
        raise ValueError("Users phải là list")

    unique_users = {}

    for user in users:
        if not isinstance(user, dict):
            raise ValueError("User record không hợp lệ")

        user_id = user.get("user_id")
        user_link = user.get("user_link")
        posts = user.get("posts")

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id không hợp lệ")

        if not isinstance(user_link, str) or not user_link.strip():
            raise ValueError("user_link không hợp lệ")

        if not isinstance(posts, list):
            raise ValueError(f"Posts không hợp lệ: {user_id}")

        if user_id not in unique_users:
            unique_users[user_id] = {
                "user_id": user_id,
                "user_link": user_link,
                "posts": list(posts),
            }

        else:
            previous = unique_users[user_id]

            if previous["user_link"] != user_link:
                raise ValueError(f"user_link không nhất quán: {user_id}")

            previous["posts"].extend(posts)

    for user in unique_users.values():
        user["posts"] = deduplicate_posts(user["posts"])

        for post in user["posts"]:
            if post["user_id"] != user["user_id"]:
                raise ValueError("Bài viết không thuộc user")

            if post["user_link"] != user["user_link"]:
                raise ValueError("user_link của bài viết không nhất quán")

    summaries = []

    stats = {
        "total_users": len(unique_users),
        "completed_users": 0,
        "matched_users": 0,
        "unmatched_users": 0,
        "incomplete_users": 0,
        "no_han_users": 0,
        "exported_users": 0,
    }

    for user in unique_users.values():
        results = evaluate_user_posts(
            client=client,
            user_id=user["user_id"],
            user_link=user["user_link"],
            posts=user["posts"],
            base_dir=base_dir,
            model=model,
        )

        summary = summarize_user(
            user_id=user["user_id"],
            user_link=user["user_link"],
            posts=results,
        )

        summaries.append(summary)

        status = summary["status"]

        if status == "completed":
            stats["completed_users"] += 1

            if summary["matched"]:
                stats["matched_users"] += 1
            else:
                stats["unmatched_users"] += 1

        elif status in {"incomplete", "no_scorable_posts"}:
            stats["incomplete_users"] += 1

        elif status == "no_han_posts":
            stats["no_han_users"] += 1

    stats["exported_users"] = export_jsonl(
        summaries=summaries,
        output_path=output_path,
    )

    return {
        **stats,
        "output_path": str(Path(output_path).resolve()),
        "summaries": summaries,
    }


def load_users(input_path: str | Path) -> list[dict]:
    """Đọc và chuẩn hóa dữ liệu user từ file JSON."""

    path = Path(input_path)

    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file: {path}")

    with path.open("r", encoding="utf-8") as file:
        raw_users = json.load(file)

    if not isinstance(raw_users, list):
        raise ValueError("File đầu vào phải chứa một JSON array")

    users = []

    for raw_user in raw_users:
        if not isinstance(raw_user, dict):
            raise ValueError("User record không hợp lệ")

        user_id = raw_user.get("user_id")
        user_link = raw_user.get("user_link")
        raw_posts = raw_user.get("posts")

        if not isinstance(user_id, str) or not user_id.isdigit():
            raise ValueError("user_id không hợp lệ")

        if not isinstance(user_link, str) or not user_link.strip():
            raise ValueError("user_link không hợp lệ")

        if not isinstance(raw_posts, list):
            raise ValueError("Posts phải là list")

        posts = []

        for raw_post in raw_posts:
            if not isinstance(raw_post, dict):
                raise ValueError("Post record không hợp lệ")

            if raw_post.get("user_id", user_id) != user_id:
                raise ValueError("user_id của bài viết không nhất quán")

            if raw_post.get("user_link", user_link) != user_link:
                raise ValueError("user_link của bài viết không nhất quán")

            post = build_post_record(
                user_id=user_id,
                user_link=user_link,
                post_id=raw_post.get("post_id"),
                post_link=raw_post.get("post_link"),
                caption=raw_post.get("caption", ""),
                images=raw_post.get("images", []),
            )

            posts.append(post)

        users.append(
            {
                "user_id": user_id,
                "user_link": user_link,
                "posts": posts,
            }
        )

    return users


def run_from_file(
    input_path: str | Path,
    output_path: str | Path = RESULT_FILE,
) -> dict:
    """Chạy pipeline từ file dữ liệu JSON."""

    input_path = Path(input_path).resolve()
    output_path = Path(output_path).resolve()

    if input_path == output_path:
        raise ValueError("File đầu vào và đầu ra không được trùng nhau")

    if output_path.suffix.lower() != ".jsonl":
        raise ValueError("File đầu ra phải có phần mở rộng .jsonl")

    users = load_users(input_path)

    print(f"[INFO] Input : {input_path}")
    print(f"[INFO] Output: {output_path}")
    print(f"[INFO] User records: {len(users)}")

    client = create_ocr_client()

    try:
        result = run_pipeline(
            client=client,
            users=users,
            base_dir=BASE_DIR,
            output_path=output_path,
        )

    finally:
        client.close()

    return result


def print_pipeline_summary(result: dict) -> None:
    """Hiển thị thống kê sau khi chạy pipeline."""

    print("=" * 50)
    print("PIPELINE SUMMARY")
    print("=" * 50)

    print(f"Total users      : {result['total_users']}")
    print(f"Completed users  : {result['completed_users']}")
    print(f"Matched users    : {result['matched_users']}")
    print(f"Unmatched users  : {result['unmatched_users']}")
    print(f"Incomplete users : {result['incomplete_users']}")
    print(f"No Han users     : {result['no_han_users']}")
    print(f"Exported users   : {result['exported_users']}")

    print("=" * 50)
    print(f"Output: {result['output_path']}")
    print("=" * 50)


def main():
    parser = argparse.ArgumentParser(description="YC3 Facebook User Crawler")

    parser.add_argument(
        "--version",
        action="version",
        version=f"YC3 v{VERSION}",
    )

    parser.add_argument(
        "--show",
        action="store_true",
        help="Hiển thị cửa sổ Chromium",
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--user",
        type=str,
        default=None,
        help="URL thành viên cần kiểm tra",
    )

    mode.add_argument(
        "--input",
        type=Path,
        default=None,
        help="File JSON chứa dữ liệu user và bài viết",
    )

    mode.add_argument(
        "--crawl", action="store_true", help="Thu thập thành viên, bài viết và chạy OCR"
    )
    live = parser.add_argument_group("Thiết lập --crawl")
    live.add_argument("--database", type=Path, default=DATA_DIR / "yc3.sqlite3")
    live.add_argument("--cookies", type=Path, default=COOKIE_FILE)
    live.add_argument("--member-url", help="Chạy thử với một URL thành viên trong nhóm")
    live.add_argument(
        "--member-limit", type=int, help="Giới hạn số thành viên khi chạy thử"
    )
    live.add_argument(
        "--member-scrolls", type=int, help="Giới hạn cuộn Members khi chạy thử"
    )
    live.add_argument("--post-scrolls", type=int, default=30)
    live.add_argument(
        "--skip-members",
        action="store_true",
        help="Duyệt bài từ danh sách thành viên đã lưu",
    )
    live.add_argument(
        "--resume-members",
        action="store_true",
        help="Dùng checkpoint phân trang Members",
    )
    phases = live.add_mutually_exclusive_group()
    phases.add_argument(
        "--parallel",
        action="store_true",
        help="Chạy Members, duyệt bài và OCR đồng thời",
    )
    phases.add_argument(
        "--members-only",
        action="store_true",
        help="Chỉ quét URL thành viên và lưu vào SQLite",
    )
    phases.add_argument(
        "--collect-only",
        action="store_true",
        help="Chỉ thu thập, giữ kết quả JSONL hiện tại",
    )
    phases.add_argument(
        "--ocr-only", action="store_true", help="Chỉ OCR và xuất từ dữ liệu đã lưu"
    )
    phases.add_argument(
        "--export-only", action="store_true", help="Chỉ xuất hai file JSONL từ SQLite"
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="File JSONL kết quả",
    )

    args = parser.parse_args()

    if args.resume_members and (
        not args.crawl
        or not (args.members_only or args.parallel)
        or args.member_limit is not None
    ):
        parser.error(
            "--resume-members cần --crawl với --members-only hoặc --parallel, không dùng cùng --member-limit"
        )

    if args.input and args.show:
        parser.error("--show không sử dụng cùng --input")

    if args.output and not (args.input or args.crawl):
        parser.error("--output yêu cầu --input hoặc --crawl")
    if not args.crawl and any(
        (
            args.members_only,
            args.collect_only,
            args.ocr_only,
            args.export_only,
            args.parallel,
            args.member_url,
            args.member_limit is not None,
            args.skip_members,
        )
    ):
        parser.error("Các tùy chọn thu thập và OCR yêu cầu --crawl")
    if args.crawl and (
        (args.member_scrolls is not None and args.member_scrolls < 0)
        or args.post_scrolls < 0
        or (args.member_limit is not None and args.member_limit < 1)
        or (args.member_url and args.member_limit)
        or (
            args.parallel
            and (args.skip_members or args.member_url or args.member_limit is not None)
        )
        or (args.members_only and (args.skip_members or args.member_url or args.output))
        or (
            args.skip_members
            and (args.member_url or args.member_scrolls is not None or args.ocr_only)
        )
        or (args.ocr_only and (args.member_url or args.member_limit))
        or (
            args.export_only
            and (args.skip_members or args.member_url or args.member_limit is not None
                 or args.member_scrolls is not None or args.show)
        )
    ):
        parser.error("Giới hạn hoặc chế độ thu thập không hợp lệ")

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 50)
    print(f"YC3 v{VERSION}")
    print("=" * 50)

    try:
        if args.crawl:
            from live_pipeline import run_live

            if args.output is None:
                args.output = (
                    DATA_DIR / "result-sample.jsonl"
                    if args.member_url or args.member_limit
                    else RESULT_FILE
                )
            print(json.dumps(run_live(args), ensure_ascii=False, indent=2))
            return 0

        # Chế độ xử lý dữ liệu từ file.
        if args.input:
            result = run_from_file(
                input_path=args.input,
                output_path=args.output or RESULT_FILE,
            )

            print_pipeline_summary(result)

            print("[OK] Hoàn thành pipeline")

            return 0

        # Chế độ kiểm tra Facebook browser.
        print(f"Group ID : {GROUP_ID}")
        print(f"Group URL: {GROUP_URL}")

        if not COOKIE_FILE.is_file():
            print("[ERROR] Không tìm thấy cookies.json")
            return 1

        asyncio.run(
            check_browser(
                cookie_file=COOKIE_FILE,
                group_url=GROUP_URL,
                show=args.show,
                user_url=args.user,
            )
        )

        print("[OK] Hoàn thành kiểm tra browser")

        return 0

    except KeyboardInterrupt:
        print("\n[INFO] Đã dừng chương trình")
        return 130

    except Exception as error:
        print(f"[ERROR] {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
