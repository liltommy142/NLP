import ast
import base64
import json
import sqlite3
import sys
import tempfile
import time
import unittest
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import duo
import teacher
from crawler import Collector, Session, Pause, parse_body
from storage import Store

A, B = "322453387859386", "1419233735117325"


def story(pid, gid=A, text="書法同好", width=600):
    return dict(__typename="Story", id=str(pid), group_id=gid, actors=[dict(name="Author")],
                creation_time=1767225600, comet_sections=dict(content=dict(story=dict(
                    message=dict(text=text), attachments=[dict(media=dict(__typename="Photo",
                        image=dict(uri="https://scontent.fbcdn.net/image.jpg", width=width)))]))))


def feed(gid, ids, cursor="next"):
    return dict(data=dict(node=dict(id=gid, group_feed=dict(
        edges=[dict(node=story(pid, gid)) for pid in ids],
        page_info=dict(has_next_page=bool(cursor), end_cursor=cursor)))))


def row(pid, gid=A):
    return teacher.candidate(story(pid, gid), gid)[0]


def simulated_worker(name, config, goal, show, cookie_path, check, base, folder, stopped, pause_lock, results):
    mode = config["mode"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.ready").touch()
    deadline = time.monotonic() + 10
    while not all((folder / f"{group}.ready").exists() for group in "AB"):
        if time.monotonic() >= deadline:
            raise RuntimeError("Workers did not overlap")
        time.sleep(0.02)
    session = Session(folder, stopped, pause_lock)
    with closing(Store(base, config["id"])) as store:
        if name == "A" and mode == "pause":
            session.pause("Facebook HTTP 429", "60")
        elif name == "B":
            if mode == "pause":
                if not stopped.wait(timeout=10):
                    raise RuntimeError("Missing shared stop")
                try:
                    Collector(store, session, goal).consume([feed(store.gid, [1])], {"id": store.gid})
                except Pause:
                    results.put((name, "Peer paused"))
                    return
            else:
                while not (folder / "A.done").exists():
                    if time.monotonic() >= deadline:
                        raise RuntimeError("A did not finish")
                    time.sleep(0.02)
        if not stopped.is_set():
            Collector(store, session, goal).consume([feed(store.gid, [1, 2, 3])], {"id": store.gid})
        (folder / f"{name}.done").touch()
        results.put((name, session.reason or "Fixture completed"))


class Fixture:
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.session = Session(self.root / "session")
        self.stores = {name: Store(self.root, gid) for name, gid in zip("AB", (A, B))}
        self.a, self.b = self.stores.values()
        for store in self.stores.values():
            self.addCleanup(store.close)


class StorageTests(Fixture, unittest.TestCase):
    def test_teacher_parity(self):
        with zipfile.ZipFile(ROOT.parent / "reference/code.zip") as z:
            original = ast.parse(z.read("code/crawler.py"))
        current = ast.parse((ROOT / "teacher.py").read_text(encoding="utf-8"))
        def rules(tree):
            return [ast.dump(n) for n in tree.body if (
                isinstance(n, ast.FunctionDef) and n.name in
                ("filter_chinese", "should_skip_caption", "find_has_next", "extract_cursor")
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in
                ("SKIP_PATTERNS", "MIN_CHINESE_CHARS"))]
        self.assertEqual(len(rules(original)), 6)
        self.assertEqual(rules(current), rules(original))

    def test_rejections(self):
        for caption in ("字", "週一書法練", "毎日一字", "每日一字", "老師的新作品", "讀字時光"):
            self.assertIsNone(teacher.candidate(story(1, text=caption), A)[0])
        for node in (story(2, width=400), story(2, gid=B), dict(story(2), actors=[]),
                     dict(story(2), creation_time=None)):
            self.assertIsNone(teacher.candidate(node, A)[0])
        self.assertIsNotNone(teacher.candidate(story(2, width=401), A)[0])
        node = story(3)
        media = node["comet_sections"]["content"]["story"]["attachments"][0]["media"]
        media["__typename"] = "Video"
        self.assertIsNone(teacher.candidate(node, A)[0])
        media["__typename"] = "Photo"
        media["image"]["uri"] = "https://fbcdn.net.example.org/1.jpg"
        self.assertIsNone(teacher.candidate(node, A)[0])

    def test_group_isolation_and_canonical_id(self):
        for db in self.stores.values():
            collector = Collector(db, self.session, 10)
            collector.consume([feed(db.gid, [1, 1], db.gid)], {"groupID": db.gid})
            self.assertEqual(db.get("cursor"), db.gid)
            self.assertEqual(db.count, 1)
        collector.consume([feed(A, [2])], {"groupID": B})
        self.assertEqual(self.b.count, 1)
        encoded = base64.b64encode(b"S:999:VK:1").decode()
        self.assertEqual(self.a.ingest([dict(row(1), post_id=encoded)], "url", 10), 0)

    def test_crash_rollback(self):
        with self.assertRaises(ValueError):
            self.a.ingest([row(1), row(2, B)], "feed", 10, "oops")
        self.assertFalse(self.a.get("cursor"))
        self.assertEqual(self.a.status()["complete_posts"], 0)
        self.a.ingest([row(1)], "feed", 10, "ok")
        with sqlite3.connect(self.a.work / "history.db") as other:
            self.assertEqual(other.execute("SELECT count(*) FROM posts").fetchone()[0], 1)
            self.assertEqual(other.execute("SELECT v FROM meta WHERE k='cursor'").fetchone()[0], "ok")
        other.close()

    def test_mid_page_and_partial_replay(self):
        page = feed(A, [1, 2, 3])
        Collector(self.a, self.session, 2).consume([page], {"id": A})
        self.assertEqual((self.a.count, self.a.get("cursor")), (2, ""))
        c = Collector(self.a, self.session, 4)
        docs, bad = parse_body(json.dumps(page) + '\n{"truncated"', self.session)
        c.consume(docs, {"id": A}, bad)
        self.assertEqual((self.a.count, self.a.get("cursor")), (3, ""))
        Collector(self.a, self.session, 4).consume([page], {"id": A})
        self.assertEqual((self.a.count, self.a.get("cursor")), (3, "next"))

    def test_incremental_feed_page_and_unrelated_pagination(self):
        connection = ["node", "group_feed"]
        docs = [{"incremental": [
            {"path": [*connection, "edges", 0], "data": {"node": story(1)}},
            {"path": ["comments", "page_info"], "data": {"has_next_page": False}},
            {"path": [*connection, "page_info"], "data": {"has_next_page": True, "end_cursor": "next"}},
        ]}]
        Collector(self.a, self.session, None).consume(docs, {"id": A})
        self.assertEqual((self.a.count, self.a.get("cursor")), (1, "next"))
        Collector(self.a, self.session, None).consume([feed(A, [2], "")], {"id": A, "cursor": "next"})
        self.assertEqual(self.a.get("feed_ended"), "1")
        self.assertTrue(Collector(self.a, self.session, None).ended)

    def test_conflicting_fragments_cannot_commit_cursor(self):
        docs = [feed(A, [1]), {"path": ["node", "group_feed", "page_info"],
                               "data": {"has_next_page": True, "end_cursor": "other"}}]
        Collector(self.a, self.session, 10).consume(docs, {"id": A})
        self.assertEqual(self.a.get("cursor"), "")
        Collector(self.a, self.session, 10).consume([feed(A, [1])], {"id": A})
        self.assertEqual(self.a.get("cursor"), "next")

    def test_limit_stops_both_and_persists(self):
        with self.assertRaises(Pause):
            parse_body('{"errors":[{"code":1675004}]}', self.session)
        with self.assertRaises(Pause):
            Collector(self.b, self.session, 10).consume([feed(B, [1])], {})
        self.assertEqual(self.b.count, 0)
        self.assertTrue((self.session.folder / "facebook_retry_after.txt").exists())

    def test_fixed_resume_goals(self):
        with patch.object(duo, "SESSION", self.root):
            args = SimpleNamespace(command="run", new_per_group=10, configured=False)
            before = duo.targets(self.stores, duo.settings(), args)
            self.a.ingest([row(1)], "feed", 10)
            args.command = "resume"
            self.assertEqual(duo.targets(self.stores, duo.settings(), args), before)
            with self.assertRaises(ValueError):
                duo.targets({"A": self.a}, duo.settings(), args)

    def test_configured_goals_allow_uncapped_b_and_resume(self):
        with patch.object(duo, "SESSION", self.root):
            groups = duo.settings()
            args = SimpleNamespace(command="run", configured=True)
            self.assertEqual(duo.targets(self.stores, groups, args), {A: 200000, B: None})
            args.command = "resume"
            self.assertEqual(duo.targets(self.stores, groups, args), {A: 200000, B: None})

    def test_import_idempotent_and_disjoint_export(self):
        v1 = self.root / "v1"
        raw, clean = v1 / "legacy_raw/merged_posts.jsonl", v1 / "final_valid/clean.jsonl"
        for path, rows in ((raw, [row(1), row(2), dict(row(3), caption="每日一字")]), (clean, [row(1), row(4)])):
            path.parent.mkdir(parents=True)
            path.write_text("".join(json.dumps(r)+"\n" for r in rows))
        original = raw.read_bytes(), clean.read_bytes()
        for _ in range(2):
            self.a.import_v1(v1)
        self.assertEqual(self.a.count, 2)
        self.assertEqual(self.a.next_url()[0], "2")
        self.assertEqual(self.a.next_search(["書法"], 2012), ("書法", datetime.now().year))
        with self.assertRaises(ValueError):
            self.b.import_v1(v1)
        self.a.ingest([row(2)], "url", 10)
        dest = self.a.publish(pair=True)
        def ids(name):
            return {json.loads(s)["post_id"] for s in (dest / name).read_text(encoding="utf-8").splitlines()}
        self.assertEqual(ids("merged_posts_clean.jsonl"), {"1", "2", "4"})
        self.assertEqual(ids("merged_posts_notclean.jsonl"), {"3"})
        self.assertEqual(original, (raw.read_bytes(), clean.read_bytes()))

    def test_keyword_discovery_and_separate_queues(self):
        self.a.ingest([row(pid) for pid in range(1, 9)], "feed", 10)
        word, year = self.a.next_search(["行書"], 2012)
        self.assertIn(word, "書法同好")
        self.assertEqual(year, 2026)
        self.a.defer_search((word, year))
        self.assertNotEqual(self.a.next_search(["行書"], 2012), (word, year))
        self.assertEqual(self.b.next_search(["行書"], 2012)[0], "行書")

    def test_first_feed_request_has_existing_page_cursor(self):
        c = Collector(self.a, self.session, 10)
        c.consume([feed(A, [1])], {"id": A, "cursor": "start-of-scroll"})
        self.assertEqual(self.a.get("cursor"), "next")
        c.consume([feed(A, [2], "unrelated")], {"id": A, "cursor": "different"})
        self.assertEqual(self.a.get("cursor"), "next")

    def test_multi_photo_one_post_and_frozen_goal(self):
        node = story(17)
        attachments = node["comet_sections"]["content"]["story"]["attachments"]
        attachments.append(dict(media=dict(image=dict(uri="https://scontent.fbcdn.net/second.png", width=700))))
        self.assertEqual(len(teacher.extract_post_info(node)[1]), 2)
        page = feed(A, [])
        page["data"]["node"]["group_feed"]["edges"] = [dict(node=node)]
        Collector(self.a, self.session, 1).consume([page], {"id": A})
        self.assertEqual(self.a.count, 1)
        self.assertEqual(self.a.status()["with_photo_evidence"], 1)
        saved = self.a.publish() / "clean.jsonl"
        self.assertEqual(len(saved.read_text(encoding="utf-8").splitlines()), 1)
        self.assertEqual(list(json.loads(saved.read_text(encoding="utf-8"))),
                         ["post_id", "url", "caption", "date", "author"])

    def test_shared_writer_and_cooldown(self):
        with patch.object(duo, "SESSION", self.session.folder), patch.object(duo, "V1", self.root):
            with duo.writer():
                with self.assertRaises(ValueError), duo.writer():
                    pass
            path = self.root / ".runs/new_crawl/facebook_retry_after.txt"
            path.parent.mkdir(parents=True)
            path.write_text("4102444800")
            with self.assertRaisesRegex(ValueError, "cooldown"):
                duo.cooldown()

    def test_year_requires_chain(self):
        self.assertFalse(teacher.verified_search_end([("unknown", {"has_next_page": False})]))
        self.assertTrue(teacher.verified_search_end([(None, {"has_next_page": False})]))
        self.assertFalse(teacher.verified_search_end([(None, {"has_next_page": True})]))

    def test_url_and_search_scope(self):
        c = Collector(self.a, self.session, 10, expected=("8", "書法同好"))
        c.consume([story(6), story(8, text="不同內容"), story(8, B)], {})
        self.assertEqual(self.a.count, 0)
        c.consume([story(8)], {})
        query = Collector(self.a, self.session, 10, pair=("書法", 2026))
        query.consume([story(9)], {"year": 2025})
        self.assertEqual(self.a.count, 1)
        query.consume([story(9)], {"year": 2026})
        self.assertEqual(self.a.count, 2)


class ParallelTests(Fixture, unittest.TestCase):
    def launch(self, mode):
        selected = {name: {"id": store.gid, "mode": mode} for name, store in self.stores.items()}
        with patch.object(duo, "BASE", self.root), patch.object(duo, "SESSION", self.session.folder):
            return duo.supervise(selected, {A: 1, B: None}, False, None, False, process_target=simulated_worker)

    def test_both_start_and_b_continues_after_a_reaches_goal(self):
        results, paused, interrupted = self.launch("normal")
        self.assertEqual(results, {"A": "Fixture completed", "B": "Fixture completed"})
        self.assertFalse(paused or interrupted)
        self.assertEqual([s.status()["complete_posts"] for s in self.stores.values()], [1, 3])

    def test_shared_rate_limit_stops_peer_and_persists(self):
        results, paused, interrupted = self.launch("pause")
        self.assertEqual(results, {"A": "Facebook HTTP 429", "B": "Peer paused"})
        self.assertTrue(paused)
        self.assertFalse(interrupted)
        self.assertEqual(self.b.status()["complete_posts"], 0)
        self.assertTrue((self.session.folder / "facebook_retry_after.txt").exists())
