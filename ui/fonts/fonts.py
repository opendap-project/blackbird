#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The OpenDAP Project
# SPDX-License-Identifier: MPL-2.0
"""The vendored fonts, from fonts.toml: the tables of export/fonts/README.md (between its generated
markers) and every font file's SHA-256.

Run: python3 fonts/fonts.py           write the README's tables
     python3 fonts/fonts.py --check   exit 1 if the tables are not current or a file is missing or
                                      differs from its hash (a Git LFS pointer left unfetched is skipped)
"""
import hashlib
import pathlib
import sys
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
FONTS = HERE.parent / "export" / "fonts"
README = FONTS / "README.md"
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"
MARKS = {
    "files": ("<!-- >>> font files: generated from fonts/fonts.toml; do not edit -->", "<!-- <<< font files -->"),
    "hashes": ("<!-- >>> font hashes: generated from fonts/fonts.toml; do not edit -->", "<!-- <<< font hashes -->"),
}


def fonts():
    return tomllib.loads((HERE / "fonts.toml").read_text())["font"]


def files_table(entries):
    """One row per family and source, its files together, in the file's order."""
    rows, seen = [], {}
    for f in entries:
        key = (f["family"], f["source"])
        if key in seen:
            seen[key].append(f["file"])
        else:
            seen[key] = [f["file"]]
            rows.append(key)
    lines = ["| File | Family | Source |", "|---|---|---|"]
    lines += [f"| {', '.join(f'`{n}`' for n in seen[k])} | {k[0]} | {k[1]} |" for k in rows]
    return "\n".join(lines)


def hashes_table(entries):
    lines = ["  | File | SHA-256 |", "  |---|---|"]
    lines += [f"  | `{f['file']}` | `{f['sha256']}` |" for f in entries if f["companion"]]
    return "\n".join(lines)


def render(text, entries):
    for name, body in (("files", files_table(entries)), ("hashes", hashes_table(entries))):
        begin, end = MARKS[name]
        head, rest = text.split(begin, 1)
        _, tail = rest.split(end, 1)
        indent = "  " if name == "hashes" else ""
        text = f"{head}{begin}\n\n{body}\n\n{indent}{end}{tail}"
    return text


def bad_files(entries):
    """(file, why) for every file missing or different from its hash."""
    out = []
    listed = {f["file"] for f in entries}
    for f in entries:
        path = FONTS / f["file"]
        if not path.is_file():
            out.append((f["file"], "missing"))
            continue
        data = path.read_bytes()
        if data.startswith(LFS_POINTER):
            continue
        if hashlib.sha256(data).hexdigest() != f["sha256"]:
            out.append((f["file"], "differs from its SHA-256"))
    out += [(p.name, "not in fonts.toml") for p in sorted(FONTS.iterdir()) if p.suffix in (".ttf", ".otf")
            and p.name not in listed]
    return out


def main(argv):
    entries = fonts()
    text = README.read_text()
    new = render(text, entries)
    if "--check" in argv:
        problems = [(README.name, "tables not current: run python3 fonts/fonts.py")] if new != text else []
        problems += bad_files(entries)
        for name, why in problems:
            print(f"fonts: {name}: {why}", file=sys.stderr)
        return 1 if problems else 0
    README.write_text(new)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
