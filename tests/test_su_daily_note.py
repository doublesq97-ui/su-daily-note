"""Run from the skill directory with python3 -B -m unittest discover -s tests."""

from datetime import date, datetime
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from scripts import su_daily_note as note


class WorkdayTests(unittest.TestCase):
    def test_leap_day_and_cutoff(self):
        before = datetime.fromisoformat("2028-03-01T03:59:59")
        after = datetime.fromisoformat("2028-03-01T04:00:00")
        self.assertEqual(note.dates(before, "04:00"), (date(2028, 2, 29), date(2028, 3, 1)))
        self.assertEqual(note.dates(after, "04:00"), (date(2028, 3, 1), date(2028, 3, 2)))

    def test_same_instant_in_two_zones(self):
        instant = datetime.fromisoformat("2027-12-31T22:00:00+00:00")
        for region, expected in [("Asia/Shanghai", date(2028, 1, 1)), ("Europe/Paris", date(2027, 12, 31))]:
            with self.subTest(region=region):
                day, _ = note.dates(instant.astimezone(ZoneInfo(region)), "04:00")
                self.assertEqual(day, expected)

    def test_short_day_uses_wall_clock(self):
        local = datetime.fromisoformat("2028-03-12T08:00:00+00:00").astimezone(
            ZoneInfo("America/New_York")
        )
        self.assertEqual(note.dates(local, "04:00")[0], date(2028, 3, 12))


class MarkdownTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "当天.md"

    def write(self, key, body, revise=False):
        return note.put(self.path, key, note.revision(note.read(self.path)), body, revise)

    def test_round_trip_and_no_duplicate(self):
        self.path = self.path.parent / "日记" / "2028-02-29.md"
        self.assertEqual(self.write("chat-map", "核到 8 号"), "verified")
        before = self.path.stat()
        self.assertEqual(self.write("chat-map", "核到 8 号"), "unchanged")
        self.assertEqual(self.path.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(self.path.read_text().count("核到 8 号"), 1)

    def test_in_place_edit_preserves_unrelated_bytes(self):
        self.path.write_bytes("---\r\ntags: [展览]\r\n---\r\n手记".encode("utf-8-sig"))
        self.write("chat-map", "from 9")
        self.write("chat-audio", "录音已存")
        original = self.path.read_bytes()
        self.write("chat-map", "from 11")
        self.assertEqual(self.path.read_bytes(), original.replace(b"from 9", b"from 11"))
        self.assertNotIn(b"\n", original.replace(b"\r\n", b""))

    def test_closed_day_and_explicit_revision(self):
        self.write("chat-map", "地图")
        self.write("day", "已收口，核到 8 号")
        before = self.path.read_bytes()
        self.assertEqual(self.write("day", "已收口，核到 8 号"), "unchanged")
        for key, revise in [("chat-map", False), ("chat-new", False), ("day", False), ("chat-new", True)]:
            with self.assertRaises(ValueError):
                self.write(key, "不应写入", revise)
        self.assertEqual(self.path.read_bytes(), before)
        self.write("day", "已收口，核到 10 号", revise=True)
        self.assertEqual(self.path.read_bytes(), before.replace(b"8", b"10"))

    def test_checklist_preserves_checks_and_other_days(self):
        self.write("todo-2028-03-01", "- [x] 送印")
        self.write("todo-2028-03-02", "- [ ] 布展")
        with self.assertRaises(ValueError):
            self.write("todo-2028-03-01", "- [ ] 送印")
        with self.assertRaises(ValueError):
            self.write("day", "小结")
        self.write("todo-2028-03-01", "- [x] 送印\n- [ ] 核对地图")
        content = self.path.read_text()
        self.assertIn("- [x] 送印", content)
        self.assertIn("- [ ] 布展", content)

    def test_refuses_stale_or_missing_version(self):
        self.path.write_bytes(b"")
        with self.assertRaises(ValueError):
            note.put(self.path, "day", "new", "不应写入")
        base = note.revision(note.read(self.path))
        self.path.write_text("新手记")
        with self.assertRaises(ValueError):
            note.put(self.path, "day", base, "不应写入")
        self.assertEqual(self.path.read_text(), "新手记")

    def test_read_only_file_in_writable_directory(self):
        self.path.write_text("原文")
        self.path.chmod(0o444)
        self.addCleanup(self.path.chmod, 0o600)
        with self.assertRaises(PermissionError):
            self.write("day", "替换")
        self.assertEqual(self.path.read_text(), "原文")

    def test_failed_replace_preserves_original_and_removes_temp(self):
        self.path.write_text("原文")
        with patch.object(note.os, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.write("chat-map", "新进度")
        self.assertEqual(self.path.read_text(), "原文")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_competing_writer_must_reread_and_merge(self):
        self.path.write_text("手记")
        replace = os.replace

        def compete(source, target):
            with self.assertRaisesRegex(ValueError, "locked"):
                self.write("chat-audio", "录音")
            replace(source, target)

        with patch.object(note.os, "replace", side_effect=compete):
            self.write("chat-map", "地图")
        self.write("chat-audio", "录音")
        saved = self.path.read_text()
        for entry in ("手记", "地图", "录音"):
            self.assertEqual(saved.count(entry), 1)

    @unittest.skipUnless(sys.platform == "darwin", "macOS extended attributes")
    def test_preserves_mac_metadata(self):
        self.path.write_text("手记")
        key = "org.example.su-note"
        subprocess.run(["xattr", "-w", key, "example", self.path], check=True)
        self.write("chat-map", "地图")
        self.assertEqual(subprocess.check_output(["xattr", "-p", key, self.path]).strip(), b"example")

    def test_ambiguous_and_protected_content(self):
        self.write("chat-map", "核对")
        block = self.path.read_text()
        for text in [block * 2, block.splitlines()[0], "~~~md\n" + block + "~~~", "## 当日小结（已收口）"]:
            with self.subTest(text=text):
                self.path.write_text(text)
                with self.assertRaises(ValueError):
                    self.write("chat-map", "新进度")
                self.assertEqual(self.path.read_text(), text)

    def test_no_overwrite_on_decode_failure(self):
        self.path.write_bytes(b"\xff\xfe")
        with self.assertRaises(UnicodeDecodeError):
            self.write("chat-map", "新进度")
        self.assertEqual(self.path.read_bytes(), b"\xff\xfe")
