"""Build Group_Solo_DS_Project.zip for Moodle, then verify and print its exact content.

The archive contains ONLY the required tree (no data/, results/, slides/, figures, caches):

    requirements.txt
    notebooks/
    src/
    tests/
    report/Report_Group_Solo.pdf
    ai_governance/

Run:  python build_submission.py
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP_PATH = ROOT / "Group_Solo_DS_Project.zip"

REQUIRED_FILES = ["requirements.txt", "report/Report_Group_Solo.pdf"]
REQUIRED_DIRS = ["notebooks", "src", "tests", "ai_governance"]
JUNK_DIRS = {"__pycache__", ".ipynb_checkpoints", ".pytest_cache", ".venv", ".git"}
JUNK_SUFFIXES = {".pyc", ".pyo", ".DS_Store"}


def is_junk(path: Path) -> bool:
    return bool(JUNK_DIRS & set(path.parts)) or path.suffix in JUNK_SUFFIXES or path.name == ".DS_Store"


def collect() -> list[Path]:
    files = []
    for rel in REQUIRED_FILES:
        p = ROOT / rel
        if not p.is_file():
            sys.exit(f"ERROR: required file missing: {rel}")
        files.append(p)
    for d in REQUIRED_DIRS:
        base = ROOT / d
        if not base.is_dir():
            sys.exit(f"ERROR: required folder missing: {d}/")
        found = sorted(p for p in base.rglob("*") if p.is_file() and not is_junk(p.relative_to(ROOT)))
        if not found:
            sys.exit(f"ERROR: required folder is empty: {d}/")
        files.extend(found)
    return files


def build() -> None:
    files = collect()
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())


def verify() -> None:
    with zipfile.ZipFile(ZIP_PATH) as z:
        assert z.testzip() is None, "corrupted zip"
        names = sorted(z.namelist())
    allowed_top = set(REQUIRED_DIRS) | {"requirements.txt", "report"}
    tops = {n.split("/")[0] for n in names}
    assert tops == allowed_top, f"unexpected top-level entries: {tops ^ allowed_top}"
    assert [n for n in names if n.startswith("report/")] == ["report/Report_Group_Solo.pdf"], "report/ must hold only the PDF"
    bad = [n for n in names if is_junk(Path(n)) or n.startswith(("data/", "results/", "slides/"))]
    assert not bad, f"forbidden files in archive: {bad}"
    for d in REQUIRED_DIRS:
        assert any(n.startswith(d + "/") for n in names), f"{d}/ missing in archive"
    for f in REQUIRED_FILES:
        assert f in names, f"{f} missing in archive"

    print(f"Verified: {ZIP_PATH.name} ({ZIP_PATH.stat().st_size / 1024:.0f} KiB, {len(names)} files)\n")
    print(ZIP_PATH.name)
    tree: dict = {}
    for n in names:
        node = tree
        for part in n.split("/"):
            node = node.setdefault(part, {})

    def show(node: dict, prefix: str = "") -> None:
        items = sorted(node.items(), key=lambda kv: (not kv[1], kv[0]))
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            print(f"{prefix}{'`-- ' if last else '|-- '}{name}{'/' if child else ''}")
            if child:
                show(child, prefix + ("    " if last else "|   "))

    show(tree)


if __name__ == "__main__":
    build()
    verify()
