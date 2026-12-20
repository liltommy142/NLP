import base64
import binascii
import asyncio
import json
import re
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urljoin, urlsplit

from playwright.async_api import async_playwright


POST_SELECTOR = "[data-virtualized]"
CAPTION_SELECTOR = '[data-ad-rendering-role="story_message"]'
IMAGE_SELECTOR = 'img[data-imgperflogname="feedImage"]'


def load_cookies(path: Path) -> list[dict]:
    """Đọc và chuẩn hóa cookie Facebook."""

    with path.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    if isinstance(raw, dict):
        raw = raw.get("cookies", [])

    if not isinstance(raw, list):
        raise ValueError("Định dạng cookies.json không hợp lệ")

    cookies = []

    for item in raw:
        if not isinstance(item, dict):
            continue

        name = item.get("name")
        value = item.get("value")
        domain = item.get("domain")

        if not name or not isinstance(value, str) or not domain:
            continue

        if not (
            domain.lstrip(".") == "facebook.com"
            or domain.lstrip(".").endswith(".facebook.com")
        ):
            continue

        cookie = {
            "name": name,
            "value": value,
            "domain": domain,
            "path": item.get("path") or "/",
            "httpOnly": bool(item.get("httpOnly", False)),
            "secure": bool(item.get("secure", False)),
        }

        expires = item.get("expires", item.get("expirationDate"))

        if isinstance(expires, (int, float)) and expires > 0:
            cookie["expires"] = expires

        same_site = str(item.get("sameSite") or "").lower()

        same_site_map = {
            "strict": "Strict",
            "lax": "Lax",
            "none": "None",
            "no_restriction": "None",
        }

        if same_site in same_site_map:
            cookie["sameSite"] = same_site_map[same_site]

        cookies.append(cookie)

    names = {cookie["name"] for cookie in cookies}

    if not {"c_user", "xs"}.issubset(names):
        raise ValueError("Thiếu cookie đăng nhập Facebook: c_user hoặc xs")

    return cookies


async def check_browser(
    cookie_file: Path,
    group_url: str,
    show: bool = False,
    user_url: str | None = None,
) -> None:
    """Kiểm tra cookie và khả năng truy cập nhóm."""

    cookies = load_cookies(cookie_file)

    print(f"[OK] Đã đọc {len(cookies)} cookie")
    print("[INFO] Đang khởi tạo Chromium")

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not show)

        try:
            context = await browser.new_context()

            await context.add_cookies(cookies)

            page = await context.new_page()

            print("[INFO] Đang mở nhóm Facebook")

            response = await page.goto(
                group_url,
                wait_until="domcontentloaded",
                timeout=60000,
            )

            await page.wait_for_timeout(3000)

            current_url = page.url
            title = await page.title()

            print(f"[INFO] URL: {current_url}")
            print(f"[INFO] Title: {title}")

            if response and response.status >= 400:
                raise RuntimeError(f"Facebook trả về HTTP {response.status}")

            if any(
                keyword in current_url.lower()
                for keyword in (
                    "/login",
                    "/checkpoint",
                    "/recover",
                )
            ):
                raise RuntimeError("Phiên đăng nhập hết hạn hoặc cần xác minh")

            group_path = group_url.rstrip("/")

            if not current_url.startswith(group_path):
                raise RuntimeError("Không mở được đúng URL nhóm")

            print("[OK] Đã mở URL nhóm Facebook")

            if user_url:
                await inspect_user_posts(
                    page,
                    user_url,
                    group_url,
                )
            else:
                await inspect_members_page(
                    page,
                    group_url,
                )

            if show:
                print("[INFO] Kiểm tra cửa sổ Chromium, sau đó nhấn Enter để đóng.")

                await asyncio.to_thread(input)

        finally:
            await browser.close()


async def inspect_members_page(
    page,
    group_url: str,
) -> None:
    """Kiểm tra trang danh sách thành viên."""

    members_url = group_url.rstrip("/") + "/members/"

    print("[INFO] Đang mở trang thành viên")

    response = await page.goto(
        members_url,
        wait_until="domcontentloaded",
        timeout=60000,
    )

    await page.wait_for_timeout(3000)

    if response and response.status >= 400:
        raise RuntimeError(f"HTTP {response.status}")

    print(f"[INFO] URL: {page.url}")
    print(f"[INFO] Title: {await page.title()}")

    if any(
        keyword in page.url.lower()
        for keyword in (
            "/login",
            "/checkpoint",
            "/recover",
        )
    ):
        raise RuntimeError("Phiên đăng nhập cần xác minh")

    print("[INFO] Hãy kiểm tra danh sách thành viên")

    await inspect_member_links(page, group_url)


async def inspect_member_links(
    page,
    group_url: str,
) -> None:
    """Kiểm tra cấu trúc link trên trang thành viên."""

    prefix = group_url.rstrip("/") + "/user/"

    links = page.locator(f'a[href*="{prefix}"], a[href*="/user/"]')

    count = await links.count()

    print(f"[DEBUG] Số link khớp selector: {count}")

    for index in range(min(count, 5)):
        href = await links.nth(index).get_attribute("href")

        if not href:
            continue

        masked = re.sub(
            r"(/user/)\d+",
            r"\1<USER_ID>",
            href.split("?")[0],
        )

        print(f"[DEBUG] Link {index + 1}: {masked}")


def normalize_member_link(
    href: str,
    group_url: str,
) -> str | None:
    """Chuẩn hóa đường dẫn thành viên trong nhóm."""

    if not href:
        return None

    absolute_url = urljoin(group_url, href)

    parsed = urlsplit(absolute_url)

    if parsed.hostname not in {
        "facebook.com",
        "www.facebook.com",
    }:
        return None

    group_path = urlsplit(group_url).path.rstrip("/")

    pattern = re.escape(group_path) + r"/user/([0-9]+)/?"

    match = re.fullmatch(pattern, parsed.path)

    if not match:
        return None

    user_id = match.group(1)

    return f"https://www.facebook.com{group_path}/user/{user_id}/"


async def inspect_post_containers(page) -> list[dict]:
    """Thống kê cấu trúc container trên DOM."""

    containers = page.locator(POST_SELECTOR)

    results = []

    for index in range(await containers.count()):
        container = containers.nth(index)

        caption_count = await container.locator(CAPTION_SELECTOR).count()

        image_count = await container.locator(IMAGE_SELECTOR).count()

        nested_count = await container.locator(POST_SELECTOR).count()

        results.append(
            {
                "index": index,
                "captions": caption_count,
                "images": image_count,
                "nested": nested_count,
            }
        )

    return results


def is_post_candidate(item: dict) -> bool:
    """Kiểm tra container ứng viên cho OCR và matching."""

    return item["captions"] == 1 and item["images"] >= 1 and item["nested"] == 0


async def inspect_user_posts(
    page,
    user_url: str,
    group_url: str,
) -> None:
    """Kiểm tra cấu trúc trang bài viết của một user."""

    normalized = normalize_member_link(
        user_url,
        group_url,
    )

    if not normalized:
        raise ValueError("URL thành viên không hợp lệ")

    print("[INFO] Đang mở trang bài viết thành viên")

    response = await page.goto(
        normalized,
        wait_until="domcontentloaded",
        timeout=60000,
    )

    await page.wait_for_timeout(3000)

    if response and response.status >= 400:
        raise RuntimeError(f"HTTP {response.status}")

    if any(
        keyword in page.url.lower()
        for keyword in (
            "/login",
            "/checkpoint",
            "/recover",
        )
    ):
        raise RuntimeError("Phiên đăng nhập cần xác minh")

    print(f"[INFO] Title: {await page.title()}")

    selectors = {
        "Feed": '[role="feed"]',
        "Article": '[role="article"]',
        "Caption": CAPTION_SELECTOR,
        "Post link": 'a[href*="/posts/"]',
        "Permalink": 'a[href*="/permalink/"]',
        "Image": IMAGE_SELECTOR,
        "Time": "time",
    }

    print("=" * 50)
    print("POST DOM INSPECTION")
    print("=" * 50)

    for name, selector in selectors.items():
        count = await page.locator(selector).count()

        print(f"[DEBUG] {name:<15}: {count}")

    print("=" * 50)

    results = await inspect_post_containers(page)

    print("=" * 50)
    print("POST CONTAINER INSPECTION")
    print("=" * 50)

    for item in results:
        print(
            f"[DEBUG] Container {item['index']:03d} | "
            f"Caption: {item['captions']} | "
            f"Image: {item['images']} | "
            f"Nested: {item['nested']}"
        )

    candidates = [item for item in results if is_post_candidate(item)]

    print(f"[INFO] Total containers: {len(results)}")
    print(f"[INFO] Post candidates: {len(candidates)}")
    print(f"[INFO] Other containers: {len(results) - len(candidates)}")

    print("=" * 50)


def normalize_post_link(
    href: str,
    group_url: str,
) -> str | None:
    """Chuẩn hóa permalink bài viết thuộc đúng nhóm."""

    if not href:
        return None

    parsed = urlsplit(urljoin(group_url, href))

    if parsed.scheme not in {"http", "https"}:
        return None

    if parsed.hostname not in {
        "facebook.com",
        "www.facebook.com",
    }:
        return None

    group_path = urlsplit(group_url).path.rstrip("/")

    pattern = re.escape(group_path) + r"/(?:posts|permalink)/([0-9]+)/?"

    match = re.fullmatch(pattern, parsed.path)

    if not match:
        return None

    post_id = match.group(1)

    return f"https://www.facebook.com{group_path}/posts/{post_id}/"


def build_post_record(
    user_id: str,
    user_link: str,
    post_id: str,
    post_link: str,
    caption: str,
    images: list[str | Path],
) -> dict:
    """Chuẩn hóa bản ghi bài viết từ dữ liệu được phép sử dụng."""

    from matching import contains_han

    identifiers = {
        "user_id": user_id,
        "post_id": post_id,
    }

    for name, value in identifiers.items():
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
            raise ValueError(f"{name} không hợp lệ")

    for name, value in {
        "user_link": user_link,
        "post_link": post_link,
    }.items():
        if not isinstance(value, str):
            raise ValueError(f"{name} không hợp lệ")

        parsed = urlsplit(value)

        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError(f"{name} không hợp lệ")

    if not isinstance(caption, str):
        raise ValueError("Caption không hợp lệ")

    if not isinstance(images, list):
        raise ValueError("Images phải là list")

    image_paths = []

    for image in images:
        if not isinstance(image, (str, Path)):
            raise ValueError("Đường dẫn ảnh không hợp lệ")

        if not str(image).strip():
            raise ValueError("Đường dẫn ảnh rỗng")

        image_path = str(Path(image))

        if image_path not in image_paths:
            image_paths.append(image_path)

    caption = caption.strip()
    has_han = contains_han(caption)

    if not has_han:
        status = "skipped"
    elif not image_paths:
        status = "no_image"
    else:
        status = "pending"

    return {
        "user_id": user_id,
        "user_link": user_link,
        "post_id": post_id,
        "post_link": post_link,
        "caption": caption,
        "images": image_paths,
        "contains_han": has_han,
        "similarity": None,
        "matched": None,
        "status": status,
    }


async def extract_sample_posts(
    page,
    user_id: str,
    user_link: str,
) -> list[dict]:
    """Trích xuất bài viết từ HTML mẫu cục bộ."""

    records = []

    containers = page.locator(POST_SELECTOR)

    for index in range(await containers.count()):
        container = containers.nth(index)

        if await container.locator(POST_SELECTOR).count():
            continue

        links = container.locator('a[href*="/posts/"]')

        if await links.count() != 1:
            continue

        post_link = await links.first.get_attribute("href")

        if not post_link:
            continue

        parsed = urlsplit(post_link)

        if parsed.scheme != "https" or parsed.hostname != "example.com":
            continue

        parts = parsed.path.strip("/").split("/")

        if (
            len(parts) != 2
            or parts[0] != "posts"
            or not re.fullmatch(r"[0-9]+", parts[1])
        ):
            continue

        post_id = parts[1]

        captions = container.locator(CAPTION_SELECTOR)

        caption_count = await captions.count()

        if caption_count > 1:
            continue

        caption = ""

        if caption_count == 1:
            caption = (await captions.first.inner_text()).strip()

        images = container.locator(IMAGE_SELECTOR)

        image_paths = []

        for image_index in range(await images.count()):
            src = await images.nth(image_index).get_attribute("src")

            if src:
                image_paths.append(src)

        record = build_post_record(
            user_id=user_id,
            user_link=user_link,
            post_id=post_id,
            post_link=post_link,
            caption=caption,
            images=image_paths,
        )

        records.append(record)

    return records


def deduplicate_posts(posts: list[dict]) -> list[dict]:
    """Loại trùng bản ghi trước khi thực hiện OCR."""

    unique_posts = {}

    for post in posts:
        if not isinstance(post, dict):
            raise ValueError("Bản ghi không hợp lệ")

        post_id = post.get("post_id")

        if not isinstance(post_id, str) or not re.fullmatch(r"[0-9]+", post_id):
            raise ValueError("post_id không hợp lệ")

        if post.get("status") not in {
            "pending",
            "skipped",
            "no_image",
        }:
            raise ValueError("Chỉ deduplicate trước OCR")

        if post_id not in unique_posts:
            unique_posts[post_id] = build_post_record(
                user_id=post["user_id"],
                user_link=post["user_link"],
                post_id=post_id,
                post_link=post["post_link"],
                caption=post["caption"],
                images=post["images"],
            )

            continue

        previous = unique_posts[post_id]

        for field in (
            "user_id",
            "user_link",
            "post_link",
            "caption",
        ):
            if previous[field] != post[field]:
                raise ValueError(f"Xung đột {field}: post_id={post_id}")

        merged_images = previous["images"] + post["images"]

        unique_posts[post_id] = build_post_record(
            user_id=previous["user_id"],
            user_link=previous["user_link"],
            post_id=post_id,
            post_link=previous["post_link"],
            caption=previous["caption"],
            images=merged_images,
        )

    return list(unique_posts.values())


def prepare_post_images(
    post: dict,
    base_dir: str | Path,
) -> dict:
    """Kiểm tra và chuẩn hóa ảnh cục bộ trước OCR."""

    from PIL import Image

    root = Path(base_dir).resolve()

    supported_formats = {
        ".jpg": "JPEG",
        ".jpeg": "JPEG",
        ".png": "PNG",
        ".webp": "WEBP",
    }

    valid_images = []
    image_errors = []
    seen = set()

    for source in post["images"]:
        try:
            parsed = urlsplit(str(source))

            if parsed.scheme in {"http", "https"}:
                raise ValueError("Chưa hỗ trợ ảnh trực tuyến")

            path = Path(source)

            if not path.is_absolute():
                path = root / path

            path = path.resolve()

            if path in seen:
                continue

            seen.add(path)

            if not path.is_relative_to(root):
                raise ValueError("Ảnh nằm ngoài thư mục dữ liệu")

            expected_format = supported_formats.get(path.suffix.lower())

            if not expected_format:
                raise ValueError("Định dạng ảnh không hỗ trợ")

            if not path.is_file():
                raise FileNotFoundError("Không tìm thấy ảnh")

            if path.stat().st_size == 0:
                raise ValueError("File ảnh rỗng")

            with Image.open(path) as image:
                if image.format != expected_format:
                    raise ValueError("Định dạng thực tế không khớp phần mở rộng")

                image.verify()

            with Image.open(path) as image:
                image.load()

            valid_images.append(str(path))

        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            image_errors.append(
                {
                    "source": str(source),
                    "error": str(exc),
                }
            )

    result = dict(post)

    result["images"] = valid_images
    result["image_errors"] = image_errors
    result["valid_image_count"] = len(valid_images)
    result["invalid_image_count"] = len(image_errors)

    if not post["contains_han"]:
        result["status"] = "skipped"

    elif not post["images"]:
        result["status"] = "no_image"

    elif not valid_images:
        result["status"] = "error"

    elif image_errors:
        result["status"] = "partial"

    else:
        result["status"] = "pending"

    return result


async def collect_members(
    page, group_url: str, limit: int = 20, max_scrolls: int = 30
) -> list[dict]:
    """Thu thập các thành viên quan sát được trong phạm vi được cấp quyền."""
    if limit < 1 or max_scrolls < 0:
        raise ValueError("Giới hạn không hợp lệ")
    members = {}
    expected_path = urlsplit(group_url).path.rstrip("/") + "/members"
    for step in range(max_scrolls + 1):
        current = urlsplit(page.url)
        if (
            current.hostname not in {"facebook.com", "www.facebook.com"}
            or current.path.rstrip("/") != expected_path
        ):
            raise RuntimeError("Không còn ở trang thành viên đúng nhóm")
        hrefs = await page.locator('a[href*="/user/"]').evaluate_all(
            "elements => elements.map(e => e.getAttribute('href'))"
        )
        for href in hrefs:
            link = normalize_member_link(href, group_url)
            if not link:
                continue
            user_id = urlsplit(link).path.rstrip("/").split("/")[-1]
            members.setdefault(
                user_id, {"user_id": user_id, "user_link": link, "posts": []}
            )
            if len(members) >= limit:
                return list(members.values())
        if step < max_scrolls:
            await page.mouse.wheel(0, 1200)
            await page.wait_for_timeout(1500)
    return list(members.values())


async def crawl_members(
    cookie_file: Path,
    group_url: str,
    output_path: Path,
    limit: int = 20,
    max_scrolls: int = 30,
    show: bool = False,
) -> list[dict]:
    cookies = load_cookies(cookie_file)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not show)
        try:
            context = await browser.new_context()
            await context.add_cookies(cookies)
            page = await context.new_page()
            response = await page.goto(
                group_url.rstrip("/") + "/members/",
                wait_until="domcontentloaded",
                timeout=60000,
            )
            if response and response.status >= 400:
                raise RuntimeError(f"HTTP {response.status}")
            await page.wait_for_timeout(3000)
            members = await collect_members(page, group_url, limit, max_scrolls)
        finally:
            await browser.close()
    if not members:
        raise RuntimeError("Không tìm thấy thành viên; giữ nguyên file đầu ra")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(output_path.name + ".tmp")
    try:
        temporary.write_text(
            json.dumps(members, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(output_path)
    finally:
        temporary.unlink(missing_ok=True)
    return members


# ID normalization helpers adapted from YC2 V2 parser.py.
FACEBOOK_HOSTS = {"facebook.com", "www.facebook.com", "m.facebook.com", "mbasic.facebook.com"}

def nested_object(node: Any, *keys: str) -> dict[str, Any]:
    for key in keys:
        if not isinstance(node, dict):
            return {}
        node = node.get(key)
    return node if isinstance(node, dict) else {}


def group_post_url_parts(url: object) -> tuple[str, str] | None:
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or parts.netloc.lower() not in FACEBOOK_HOSTS:
        return None
    match = re.fullmatch(r"/groups/([0-9]+)/(?:posts|permalink)/([0-9]+)/?", parts.path)
    return match.groups() if match else None


def facebook_post_id(value: object) -> str | None:
    if type(value) is int and value > 0:
        return str(value)
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9]+", value):
        return value
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), validate=True).decode("ascii")
    except (binascii.Error, UnicodeError, ValueError):
        return None
    match = re.fullmatch(r"(?:Post:|S:[^:]+:VK:)([0-9]+)", decoded)
    return match.group(1) if match else None


def canonical_post_id(node: dict[str, Any], group_id: str, *, scoped: bool) -> str | None:
    story = nested_object(node, "comet_sections", "content", "story")
    ids = {pid for pid in (facebook_post_id(node.get("id")), facebook_post_id(node.get("post_id")),
                           facebook_post_id(story.get("id")), facebook_post_id(story.get("post_id"))) if pid}
    groups: set[str] = set()
    for source in (node, story):
        for field in ("permalink_url", "url", "wwwURL"):
            parts = group_post_url_parts(source.get(field))
            if parts:
                groups.add(parts[0])
                ids.add(parts[1])
        if source.get("group_id") is not None:
            groups.add(str(source["group_id"]))
        for field in ("group", "owning_group", "target", "to"):
            target = nested_object(source, field)
            if target.get("id") and (field in ("group", "owning_group") or target.get("__typename") == "Group"):
                groups.add(str(target["id"]))
    if len(ids) != 1 or (groups and groups != {group_id}):
        return None
    return next(iter(ids)) if groups or scoped else None


def _photo_size(image: dict[str, Any]) -> tuple[int, str, str] | None:
    uri = image.get("uri")
    if not isinstance(uri, str):
        return None
    try:
        url = urlsplit(uri)
        host = url.hostname or ""
        width = float(image.get("width", 0))
    except (TypeError, ValueError, OverflowError):
        return None
    if url.scheme != "https" or url.username is not None:
        return None
    facebook_cdn = host.endswith(".facebook.com") and host.startswith(("scontent.", "scontent-", "fbcdn.", "fbcdn-"))
    if not (host.endswith(".fbcdn.net") or facebook_cdn):
        return None
    extension = url.path.rpartition(".")[2].lower()
    if extension not in ("jpg", "jpeg", "png") or not width.is_integer() or not 400 < width < 2**63:
        return None
    return int(width), extension, uri


def _photo_evidence(story: dict[str, Any]) -> list[str]:
    """Collect qualifying attachment photo URLs."""
    excluded = ("Video", "Reel", "Story", "User", "Page", "Comment", "Link", "ExternalUrl", "Profile")

    def walk(value: Any, *, photo: bool = False) -> Iterable[tuple[int, str, str]]:
        if isinstance(value, list):
            for item in value:
                yield from walk(item, photo=photo)
            return
        if not isinstance(value, dict):
            return
        media = nested_object(value, "media")
        target = nested_object(value, "target")
        # Video previews and profile pictures can be siblings of media or target.
        for source in (value, media, target):
            if source.get("__typename") in excluded or source.get("is_video") or source.get("playable_url"):
                return
        photo = photo or any(source.get("__typename") == "Photo" for source in (value, media, target))
        if photo and (evidence := _photo_size(value)):
            yield evidence
        if media:
            # Some feeds omit __typename on the attachment's own media.
            yield from walk(media, photo=media.get("__typename") in (None, "Photo"))
        if target.get("__typename") == "Photo":
            yield from walk(target)
        for key in ("image", "large_image", "photo_image", "viewer_image"):
            if key in value and (photo or key == "photo_image"):
                yield from walk(value[key], photo=True)
        for key in ("styles", "attachment", "all_subattachments", "subattachments", "nodes", "edges", "node"):
            if key in value:
                yield from walk(value[key])

    photos = {}
    for width, _, url in walk(story.get("attachments")):
        address = urlsplit(url)
        # Facebook can supply several signed sizes of the same photo.
        key = (address.hostname, address.path)
        previous = photos.get(key)
        if previous is None or width > previous[0]:
            photos[key] = (width, url)
    return [url for _, url in photos.values()]



def extract_metadata(node: dict[str, Any]) -> tuple[str | None, int | None]:
    """Extract consistent author ID and exact Unix timestamp."""
    story = nested_object(node, "comet_sections", "content", "story")
    context = nested_object(node, "comet_sections", "context_layout", "story")
    header = nested_object(context, "comet_sections")
    sources = [node, story, context, nested_object(header, "actor_photo", "story"),
               nested_object(header, "title", "story")]
    metadata = header.get("metadata")
    if isinstance(metadata, list):
        sources.extend(nested_object(item, "story") for item in metadata)
    authors = set()
    times = set()
    for source in sources:
        actors = source.get("actors")
        candidates = list(actors) if isinstance(actors, list) else []
        candidates.append(source.get("author"))
        for actor in candidates:
            if isinstance(actor, dict):
                value = actor.get("id")
                if type(value) in (str, int) and re.fullmatch(r"[0-9]+", str(value)) and int(value) > 0:
                    authors.add(str(value))
        for field in ("creation_time", "publish_time"):
            value = source.get(field)
            if type(value) in (str, int) and re.fullmatch(r"[0-9]+", str(value)):
                stamp = int(value)
                if stamp >= 100_000_000_000:
                    stamp //= 1000
                if 0 < stamp <= 253402300799:
                    times.add(stamp)
    return (next(iter(authors)) if len(authors) == 1 else None,
            next(iter(times)) if len(times) == 1 else None)


def parse_candidate(node: dict[str, Any], group_id: str, user_id: str, *, scoped: bool = False) -> tuple[dict | None, str | None]:
    """Parse one story; scoped=True requires independently verified group scope."""
    if not isinstance(node, dict) or node.get("__typename") not in (None, "Story", "Post", "GroupPost"):
        return None, "identity"
    if any(not isinstance(v, str) or not re.fullmatch(r"[0-9]+", v) or int(v) == 0 for v in (group_id, user_id)):
        return None, "identity"
    pid = canonical_post_id(node, group_id, scoped=scoped)
    if not pid or int(pid) == 0:
        return None, "identity"
    author, timestamp = extract_metadata(node)
    if author != user_id:
        return None, "author_identity"
    story = nested_object(node, "comet_sections", "content", "story") or node
    message = nested_object(story, "message").get("text")
    caption = message if isinstance(message, str) else ""
    base = f"https://www.facebook.com/groups/{group_id}"
    record = build_post_record(user_id, f"{base}/user/{user_id}/", pid,
                               f"{base}/posts/{pid}/", caption, [])
    urls = _photo_evidence(story)
    record.update(group_id=group_id, created_at=timestamp, image_urls=urls)
    if record["contains_han"]:
        record["status"] = "missing_date" if timestamp is None else ("pending" if urls else "no_image")
    return record, None
