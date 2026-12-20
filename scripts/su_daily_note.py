"""Local workday dates and guarded edits of Daily Note Markdown blocks."""

import argparse
from datetime import datetime, timedelta
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys


KEY = r"chat-[a-z0-9][a-z0-9-]*|day|todo-\d{4}-\d{2}-\d{2}"
MARKER = re.compile(r"<!-- (/?)su-daily-note:(" + KEY + r") -->")
RESERVED = re.compile(r"<!--\s*/?su-daily-note:")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)")


def dates(now, boundary):
    cutoff = datetime.strptime(boundary, "%H:%M").time()
    day = now.date() - timedelta(days=int(now.time() < cutoff))
    return day, day + timedelta(days=1)


def read(path):
    if path.suffix.lower() != ".md":
        raise ValueError("Expected a Markdown file (.md)")
    if path.is_symlink() or Path(__file__).resolve().parents[1] in path.resolve().parents:
        raise ValueError("Refusing a symlink or a file inside the skill")
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a regular file with no other hard links")
    return path.read_bytes()


def revision(data):
    return "new" if data is None else hashlib.sha256(data).hexdigest()


def blocks(text):
    """Return character ranges, refusing ambiguous or damaged delimiters."""
    found = {}
    active = None
    fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        delimiter = FENCE.match(line)
        if delimiter:
            marks, tail = delimiter.groups()
            if fence is None:
                fence = marks
            elif marks.startswith(fence) and not tail.strip():
                fence = None
        if RESERVED.search(line):
            if fence:
                raise ValueError("Daily Note marker inside a code example")
            marker = MARKER.fullmatch(line.rstrip("\r\n"))
            if not marker:
                raise ValueError("Malformed Daily Note marker")
            closing, key = marker.groups()
            if closing and active == key:
                found[key] = (start, offset + len(marker[0]))
                active = None
            elif not closing and active is None and key not in found:
                start, active = offset, key
            else:
                raise ValueError("Duplicate or mismatched Daily Note markers")
        offset += len(line)
    if active or fence:
        raise ValueError("Incomplete Daily Note block or code fence")
    return found


def merge(text, key, body, revise):
    body = body.replace("\r\n", "\n").strip("\n")
    if not body.strip() or RESERVED.search(body):
        raise ValueError("Supply nonempty Markdown without Daily Note markers")
    if not re.fullmatch(KEY, key):
        raise ValueError("Invalid block key")
    found = blocks(text)
    blocks(body)  # An unfinished fence would hide the end marker.
    if any(k.startswith("todo-") != key.startswith("todo-") for k in found):
        raise ValueError("Keep the note and the separate checklist in different files")
    if revise and key not in found:
        raise ValueError("Cannot revise a missing block")
    if "day" not in found and re.search(
        r"(?m)^(?:日状态[：:]\s*已收口|## 当日小结（已收口）)\s*$", text
    ):
        raise ValueError("Closed note without a managed day block")
    nl = "\r\n" if "\r\n" in text else "\n"
    block = f"<!-- su-daily-note:{key} -->\n{body}\n<!-- /su-daily-note:{key} -->".replace("\n", nl)
    if key in found:
        start, end = found[key]
        old = text[start:end]
        if old == block:
            return text
        if key.startswith("todo-"):
            lines = set(block.splitlines())
            for line in old.splitlines():
                if re.match(r"\s*[-*+]\s+\[[xX]\]", line) and line not in lines:
                    raise ValueError("Keep completed tasks intact")
        result = text[:start] + block + text[end:]
    else:
        separator = "" if not text else nl if text.endswith(("\n", "\r")) else nl * 2
        result = text + separator + block + nl
    if "day" in found and not revise:
        raise ValueError("Day already closed")
    return result


def put(path, key, base, body, revise=False):
    data = read(path)
    if revision(data) != base:
        raise ValueError("File changed, read again")
    text = (data or b"").decode("utf-8-sig")
    updated = merge(text, key, body, revise)
    if updated == text:
        return "unchanged"
    if data is not None:
        # A writable parent directory alone can allow replacing a read-only file.
        if not (path.stat().st_mode & 0o222) or not os.access(path, os.W_OK):
            raise PermissionError("Read-only file")
    codec = "utf-8-sig" if data and data.startswith(b"\xef\xbb\xbf") else "utf-8"
    output = updated.encode(codec)
    path.parent.mkdir(parents=True, exist_ok=True)
    # The lock must survive a file replacement, so keep it beside the note.
    lock = path.with_name(f".{path.name}.su-daily-note.lock")
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise ValueError("Note locked, read again after the other write finishes") from None
    tmp = lock / "draft"
    try:
        if data is not None and sys.platform == "darwin":
            # macOS copystat doesn't preserve Finder tags or access control lists.
            subprocess.run(["/bin/cp", "-p", str(path.absolute()), str(tmp)], check=True)
        else:
            tmp.touch(mode=0o600, exist_ok=False)
            if data is not None:
                shutil.copystat(path, tmp)
        tmp.write_bytes(output)
        if read(path) != data:
            raise ValueError("File changed during edit, read again")
        if data is None:
            os.link(tmp, path)  # Create only if the target is still absent.
            tmp.unlink()
        else:
            os.replace(tmp, path)
        if read(path) != output:
            raise ValueError("Could not verify the saved content, read again")
        return "verified"
    finally:
        tmp.unlink(missing_ok=True)
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    clock = actions.add_parser("dates")
    clock.add_argument("zone")
    clock.add_argument("boundary")
    actions.add_parser("read").add_argument("path", type=Path)
    write = actions.add_parser("put")
    write.add_argument("path", type=Path)
    write.add_argument("key")
    write.add_argument("base")
    write.add_argument("--revise", action="store_true")
    args = parser.parse_args()
    if args.action == "dates":
        from zoneinfo import ZoneInfo
        print(*dates(datetime.now(ZoneInfo(args.zone)), args.boundary))
    elif args.action == "read":
        data = read(args.path)
        content = (data or b"").decode("utf-8-sig")
        print("base", revision(data))
        print(content, end="")
    else:
        body = sys.stdin.buffer.read().decode("utf-8")
        print(put(args.path, args.key, args.base, body, args.revise))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ImportError, subprocess.CalledProcessError) as error:
        sys.exit(f"Daily Note: {error}")
