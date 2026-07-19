#!/usr/bin/env python3
"""Batch search PMC and download OA PDFs via Playwright.

Usage:
    python batch_download.py --topic "regional anesthesia" --count 5 --out "C:\\Users\\Mac\\麻醉文献"
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# Add scripts dir to path so we can import search_pmc.
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from search_pmc import search_pmc, classify_publisher


def _write_metadata(paper: dict, idx: int, out_dir: Path) -> Path:
    """Write human-readable metadata txt."""
    p = paper
    txt = f"标题: {p['title']}\n"
    txt += f"作者: {', '.join(p.get('authors', []))}\n"
    txt += f"年份: {p.get('year', '')}\n"
    txt += f"期刊: {p['journal']}\n"
    if p.get("volume"):
        txt += f"卷: {p['volume']}\n"
    if p.get("issue"):
        txt += f"期: {p['issue']}\n"
    if p.get("pages"):
        txt += f"页: {p['pages']}\n"
    if p.get("pmid"):
        txt += f"PMID: {p['pmid']}\n"
    txt += f"PMCID: {p['pmcid']}\n"
    txt += f"DOI: {p['doi']}\n"
    txt += f"PDF 文件名: {p['pdf_filename']}\n"
    txt += f"来源: PubMed Central (PMC) / 出版社 OA\n"
    txt += f"检索关键词: {p.get('query', '')}\n"

    fn = out_dir / f"{idx:02d}_{p['pmcid']}_metadata.txt"
    fn.write_text(txt, encoding="utf-8")
    return fn


def _download_with_playwright_cli(paper: dict, out_dir: Path, filename: str, verbose: bool = False) -> dict:
    """Call download_one.py as a subprocess."""
    import subprocess

    cmd = [
        sys.executable,
        str(SCRIPT_DIR / "download_one.py"),
        "--pmcid", paper["pmcid"],
        "--doi", paper["doi"],
        "--journal", paper["journal"],
        "--out", str(out_dir),
        "--filename", filename,
    ]
    if verbose:
        cmd.append("--verbose")

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180, encoding="utf-8", errors="ignore")
    if verbose:
        print(f"[batch_download] subprocess stdout: {result.stdout[:500]}")
        print(f"[batch_download] subprocess stderr: {result.stderr[:500]}")
        print(f"[batch_download] subprocess rc: {result.returncode}")
    try:
        data = json.loads(result.stdout)
    except Exception:
        data = {
            "status": "subprocess_error",
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
        }
    return data


def _run(cmd: list, timeout: int = 30) -> subprocess.CompletedProcess:
    """Run a playwright-cli command."""
    import os
    is_win = sys.platform.startswith("win")
    candidates = [
        "playwright-cli",
        os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Roaming\npm\playwright-cli"),
    ]
    cli = None
    for c in candidates:
        exts = [".cmd", ".exe", ".ps1", ""] if is_win else ["", ".cmd", ".exe"]
        for ext in exts:
            path = c + ext
            if os.path.isfile(path):
                cli = path
                break
        if cli:
            break
    if not cli:
        raise FileNotFoundError("playwright-cli not found")
    return subprocess.run([cli] + cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="ignore")


def _ensure_browser_open():
    r = _run(["snapshot"], timeout=10)
    if r.returncode != 0 and "not open" in (r.stderr or r.stdout):
        _run(["open"], timeout=30)


def batch_download(topic: str, count: int, out_dir: Path, verbose: bool = False) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Open browser once for the whole batch.
    _ensure_browser_open()

    if verbose:
        print(f"[batch_download] Searching PMC for: {topic}")

    # Search with a larger retmax to allow replacements for blocked publishers.
    retmax = max(count * 3, 20)
    papers = search_pmc(topic, retmax=retmax)
    for p in papers:
        p["publisher_status"] = classify_publisher(p)
        p["query"] = topic

    if verbose:
        print(f"[batch_download] Found {len(papers)} candidates")

    downloaded = []
    for paper in papers:
        if len(downloaded) >= count:
            break

        status = paper.get("publisher_status", "unknown")
        if status == "blocked":
            if verbose:
                print(f"[batch_download] Skip blocked publisher: {paper['journal']} ({paper['pmcid']})")
            continue

        filename = f"{len(downloaded)+1:02d}_{paper['pmcid']}.pdf"
        if verbose:
            print(f"[batch_download] Trying {paper['pmcid']} from {paper['journal']} ...")

        result = _download_with_playwright_cli(paper, out_dir, filename, verbose=verbose)
        paper["pdf_filename"] = filename
        paper["download_status"] = result.get("status")
        paper["download_bytes"] = result.get("bytes", 0)
        paper["download_error"] = result.get("error")

        if result.get("status") == "downloaded":
            _write_metadata(paper, len(downloaded) + 1, out_dir)
            downloaded.append(paper)
            if verbose:
                print(f"[batch_download] OK {filename} ({result.get('bytes')} bytes)")
        else:
            if verbose:
                print(f"[batch_download] FAILED {paper['pmcid']}: {result.get('error', result.get('status'))}")

    manifest = {
        "count": len(downloaded),
        "requested": count,
        "folder": str(out_dir),
        "topic": topic,
        "papers": downloaded,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    return manifest


def main():
    parser = argparse.ArgumentParser(description="Batch download OA papers from PMC")
    parser.add_argument("--topic", required=True, help="Search query")
    parser.add_argument("--count", type=int, default=5, help="Number of papers")
    parser.add_argument("--out", required=True, help="Output folder")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    manifest = batch_download(args.topic, args.count, Path(args.out), verbose=args.verbose)
    print(json.dumps({
        "downloaded": manifest["count"],
        "requested": manifest["requested"],
        "folder": manifest["folder"],
        "papers": [{"pmcid": p["pmcid"], "title": p["title"], "journal": p["journal"], "filename": p["pdf_filename"]} for p in manifest["papers"]]
    }, indent=2, ensure_ascii=False))

    if manifest["count"] < manifest["requested"]:
        print(f"\nWARNING: Only {manifest['count']}/{manifest['requested']} papers could be downloaded. See manifest.json for details.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
