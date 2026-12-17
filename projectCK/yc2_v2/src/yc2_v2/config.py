from __future__ import annotations

import math
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class BrowserConfig:
    headless: bool
    viewport_width: int
    viewport_height: int
    navigation_timeout_seconds: int


@dataclass(frozen=True, slots=True)
class CrawlConfig:
    max_posts_per_run: int
    max_pages_per_run: int
    max_minutes_per_run: int
    page_pause_seconds: float
    max_idle_scrolls: int
    dom_prune_every: int


@dataclass(frozen=True, slots=True)
class PathsConfig:
    root: Path
    cookies: Path
    runs: Path
    database: Path
    session: Path
    exports: Path
    logs: Path


@dataclass(frozen=True, slots=True)
class AppConfig:
    group_id: str
    group_url: str
    target_posts: int
    browser: BrowserConfig
    crawl: CrawlConfig
    paths: PathsConfig


def _positive(value: object, name: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _positive_number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive")
    return float(value)


def load_config(path: Path) -> AppConfig:
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f"Missing config file: {path}. Copy config.example.toml to config.toml.")
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    try:
        group = data["group"]
        browser = data["browser"]
        crawl = data["crawl"]
        paths = data["paths"]
        gid = group["id"]
        url = group["url"]
    except KeyError as exc:
        raise ValueError(f"Missing configuration key: {exc.args[0]}") from None
    if not isinstance(gid, str) or not re.fullmatch(r"[0-9]+", gid):
        raise ValueError("group.id must contain digits only")
    if not isinstance(url, str):
        raise ValueError("group.url must be a string")
    parts = urlsplit(url)
    match = re.fullmatch(r"/groups/([0-9]+)/?", parts.path)
    if (parts.scheme != "https" or parts.netloc.lower() not in {"facebook.com", "www.facebook.com"}
            or not match or parts.query or parts.fragment):
        raise ValueError("group.url must be a canonical Facebook group URL")
    if match.group(1) != gid:
        raise ValueError("group.id does not match group.url")

    root = path.parent
    runs = (root / paths["runs"]).resolve()
    path_config = PathsConfig(
        root=root,
        cookies=(root / paths["cookies"]).resolve(),
        runs=runs,
        database=runs / "crawler.sqlite3",
        session=runs / "session",
        exports=runs / "exports",
        logs=runs / "logs",
    )
    return AppConfig(
        group_id=gid,
        group_url=url.rstrip("/") + "/",
        target_posts=_positive(group["target_posts"], "group.target_posts"),
        browser=BrowserConfig(
            headless=bool(browser["headless"]),
            viewport_width=_positive(browser["viewport_width"], "browser.viewport_width"),
            viewport_height=_positive(browser["viewport_height"], "browser.viewport_height"),
            navigation_timeout_seconds=_positive(
                browser["navigation_timeout_seconds"], "browser.navigation_timeout_seconds"
            ),
        ),
        crawl=CrawlConfig(
            max_posts_per_run=_positive(crawl["max_posts_per_run"], "crawl.max_posts_per_run"),
            max_pages_per_run=_positive(crawl["max_pages_per_run"], "crawl.max_pages_per_run"),
            max_minutes_per_run=_positive(crawl["max_minutes_per_run"], "crawl.max_minutes_per_run"),
            page_pause_seconds=_positive_number(crawl["page_pause_seconds"], "crawl.page_pause_seconds"),
            max_idle_scrolls=_positive(crawl["max_idle_scrolls"], "crawl.max_idle_scrolls"),
            dom_prune_every=_positive(crawl["dom_prune_every"], "crawl.dom_prune_every"),
        ),
        paths=path_config,
    )
