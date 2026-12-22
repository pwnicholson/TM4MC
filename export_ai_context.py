#!/usr/bin/env python3
"""Export selected repository context files for AI-assisted syncs."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CONTEXT_FILES = ("wishlist.md", "tm4mc_cache.py", "worker_fn_module.py")


def export_missing_files() -> None:
    sections = []
    for filename in CONTEXT_FILES:
        path = ROOT / filename
        content = path.read_text(encoding="utf-8")
        sections.append(f"=== FILE: {filename} ===\n{content.rstrip()}\n")
    (ROOT / "ai_missing_files.txt").write_text(
        "\n".join(sections), encoding="utf-8", newline="\n"
    )


def export_ui_tail() -> None:
    path = ROOT / "tm4mc.py"
    lines = path.read_text(encoding="utf-8").splitlines()
    start_line = 3400
    numbered = [f"{line_number:6d}: {line}" for line_number, line in enumerate(lines[start_line - 1 :], start=start_line)]
    (ROOT / "ai_ui_tail.txt").write_text(
        "\n".join(numbered) + "\n", encoding="utf-8", newline="\n"
    )


def export_diff() -> None:
    subprocess.run(["git", "add", "-N", "."], cwd=ROOT, check=True)
    main_ref = subprocess.run(
        ["git", "rev-parse", "--verify", "main"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    head_ref = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if main_ref.returncode == 0 and main_ref.stdout.strip() != head_ref.stdout.strip():
        diff_ref = "main"
    else:
        diff_ref = "HEAD"
    diff_command = [
        "git",
        "diff",
        diff_ref,
        "--",
        ".",
        ":!build_icon_test*",
        ":!.VSCodeCounter*",
        ":!Output*",
        ":!phase2_compare*",
    ]
    result = subprocess.run(
        diff_command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    (ROOT / "ai_latest_diff.txt").write_text(
        result.stdout, encoding="utf-8", newline="\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--diff",
        action="store_true",
        help="also export branch changes against main, or working-tree changes against HEAD",
    )
    args = parser.parse_args()

    if args.diff:
        export_diff()
    else:
        export_missing_files()
        export_ui_tail()


if __name__ == "__main__":
    main()