"""
Lightweight PR review helper.
Iterates over provided source files, sends them to the running API, and prints a markdown summary.

Usage (after backend is running and accessible at BASE_URL):
  python scripts/ci_review.py --base-url http://127.0.0.1:8000 --files file1.py file2.js

In CI, you can populate --files from the git diff of a pull request.
"""

import argparse
import pathlib
import sys
import textwrap
from typing import Iterable, List

import requests


def read_file(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def detect_lang(path: pathlib.Path) -> str | None:
    ext = path.suffix.lower()
    if ext in {".py"}:
        return "python"
    if ext in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}:
        return "javascript"
    return None


def review_files(base_url: str, files: Iterable[pathlib.Path], mode: str = "BEGINNER") -> List[str]:
    summary = []
    session = requests.Session()
    for fp in files:
        lang = detect_lang(fp)
        if not lang:
            continue
        code = read_file(fp)
        if not code.strip():
            continue
        payload = {"lang": lang, "code": code, "mode": mode}
        try:
            resp = session.post(f"{base_url}/v1/review/snippet", json=payload, timeout=15)
            resp.raise_for_status()
        except Exception as e:
            summary.append(f"- {fp} ({lang}): review failed ({e})")
            continue
        data = resp.json()
        findings = data.get("findings", [])
        if not findings:
            summary.append(f"- {fp} ({lang}): no findings")
            continue
        for f in findings:
            summary.append(
                f"- {fp} ({lang}) [{f.get('category','?').upper()}] "
                f"lines {f.get('line_start')}–{f.get('line_end')}: {f.get('explanation','')}"
            )
    return summary


def main():
    ap = argparse.ArgumentParser(description="Send files to AIReviewHub API and print markdown summary.")
    ap.add_argument("--base-url", default="http://127.0.0.1:8000", help="API base URL")
    ap.add_argument("--mode", default="BEGINNER", help="Review mode (BEGINNER|PRO)")
    ap.add_argument("--output", default=None, help="Optional output markdown file")
    ap.add_argument("files", nargs="*", help="Files to review")
    args = ap.parse_args()

    files = [pathlib.Path(f) for f in args.files]
    findings = review_files(args.base_url, files, args.mode)
    header = textwrap.dedent(
        f"""\
        ## AIReviewHub Automated Review
        Base URL: {args.base_url}
        Files reviewed: {len(files)}
        """
    )
    body = "\n".join(findings) if findings else "- No findings"
    report = f"{header}\n{body}\n"

    if args.output:
        pathlib.Path(args.output).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    sys.exit(main())

