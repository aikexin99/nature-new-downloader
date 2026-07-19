#!/usr/bin/env python3
"""Download a single OA paper PDF using playwright-cli.

Usage:
    python download_one.py --pmcid PMC13379977 --doi 10.1186/s12871-026-03946-1 \
        --journal "BMC anesthesiology" --out "C:\\Users\\Mac\\麻醉文献" \
        --filename "03_PMC13379977.pdf"
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, Tuple

def _find_playwright_cli() -> str:
    """Locate playwright-cli executable."""
    is_win = sys.platform.startswith("win")
    candidates = [
        "playwright-cli",
        os.path.expandvars(r"C:\Users\%USERNAME%\AppData\Roaming\npm\playwright-cli"),
        os.path.expanduser("~/.npm-global/bin/playwright-cli"),
        "/usr/local/bin/playwright-cli",
        "/usr/bin/playwright-cli",
    ]
    for c in candidates:
        # On Windows, prefer .cmd/.ps1 over extensionless shell script.
        if is_win:
            for ext in [".cmd", ".exe", ".ps1", ""]:
                path = c + ext
                if os.path.isfile(path):
                    return path
        else:
            for ext in ["", ".cmd", ".exe"]:
                path = c + ext
                if os.path.isfile(path):
                    return path
    # Fallback: search PATH via `where`/`which`
    for cmd in ["where playwright-cli", "which playwright-cli"]:
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().splitlines()[0]
        except Exception:
            pass
    raise FileNotFoundError("playwright-cli not found. Please install it or add it to PATH.")


PLAYWRIGHT_CLI = _find_playwright_cli()
PLAYWRIGHT_DOWNLOAD_DIR = Path.home() / ".playwright-cli"


def _run(cmd: list, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run a playwright-cli command and return the result."""
    full_cmd = [PLAYWRIGHT_CLI] + cmd
    return subprocess.run(full_cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="ignore")


def _find_ref(output: str, text: str) -> Optional[str]:
    """Extract ref id for a link/button containing text from a playwright-cli find output."""
    # Match patterns like: link "Download PDF" [ref=f7e94]
    pattern = re.compile(r'(?:link|button)\s+"([^"]*' + re.escape(text) + r'[^"]*)"\s+\[ref=([^\]]+)\]')
    for line in output.splitlines():
        m = pattern.search(line)
        if m:
            return m.group(2)
    # Fallback: any [ref=...] near the text
    pattern2 = re.compile(r'\[ref=([^\]]+)\].*' + re.escape(text))
    for line in output.splitlines():
        m = pattern2.search(line)
        if m:
            return m.group(1)
    return None


def _accept_cookies() -> bool:
    """Try to accept cookies if banner is present."""
    r = _run(["find", "Accept all cookies"], timeout=15)
    if r.returncode != 0 or "Found" not in r.stdout:
        return False
    ref = _find_ref(r.stdout, "Accept all cookies")
    if ref:
        cr = _run(["click", ref], timeout=15)
        return cr.returncode == 0
    return False


def _get_landing_url(doi: str, journal: str) -> str:
    """Build the publisher article landing URL from DOI and journal."""
    journal_lower = (journal or "").lower()

    # Springer Nature journals (BMC, Sci Rep, Nat Commun, etc.)
    if any(k in journal_lower for k in ["bmc", "springer", "scientific reports", "sci rep", "nature communications", "nat commun"]):
        return f"https://link.springer.com/article/{doi}"

    # Nature.com journals (Nature Communications also works on nature.com, but springer link redirects there)
    if "nature" in journal_lower:
        suffix = doi.split("/", 1)[1] if "/" in doi else doi
        return f"https://www.nature.com/articles/{suffix}"

    # Medical Science Monitor
    if "medical science monitor" in journal_lower or "med sci monit" in journal_lower:
        m = re.search(r'\.(\d+)$', doi)
        article_id = m.group(1) if m else doi.split("/")[-1]
        return f"https://medscimonit.com/abstract/index/idArt/{article_id}"

    # Generic DOI resolver fallback
    return f"https://doi.org/{doi}"


def _get_pdf_button_text(journal: str) -> str:
    journal_lower = (journal or "").lower()
    if "medical science monitor" in journal_lower or "med sci monit" in journal_lower:
        return "Download PDF version"
    return "Download PDF"


def _wait_for_new_pdf(before: set) -> Optional[Path]:
    """Wait for a new PDF to appear in .playwright-cli/."""
    for _ in range(30):
        time.sleep(1)
        candidates = set(glob.glob(str(PLAYWRIGHT_DOWNLOAD_DIR / "*.pdf")))
        new = candidates - before
        if new:
            return Path(sorted(new, key=os.path.getmtime, reverse=True)[0])
    return None


def _verify_pdf(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 1024:
        return False
    with open(path, "rb") as f:
        return f.read(4) == b"%PDF"


def _ensure_browser_open(timeout: int = 30) -> None:
    """Open playwright-cli browser if it is not already open."""
    r = _run(["snapshot"], timeout=10)
    if r.returncode != 0 and "not open" in (r.stderr or r.stdout):
        _run(["open"], timeout=timeout)


def download_paper(pmcid: str, doi: str, journal: str, out_dir: Path, filename: str, verbose: bool = False) -> dict:
    """Download a single paper PDF. Returns status dict."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / filename

    result = {
        "pmcid": pmcid,
        "doi": doi,
        "journal": journal,
        "filename": filename,
        "status": "pending",
        "bytes": 0,
        "error": None,
    }

    _ensure_browser_open()

    landing_url = _get_landing_url(doi, journal)
    if verbose:
        print(f"[download_one] Landing URL: {landing_url}", file=sys.stderr)

    # Navigate to landing page
    r = _run(["goto", landing_url], timeout=120)
    if r.returncode != 0:
        result["status"] = "navigate_failed"
        result["error"] = r.stderr or r.stdout
        return result

    # Accept cookies if present
    _accept_cookies()

    # Find PDF button
    button_text = _get_pdf_button_text(journal)
    r = _run(["find", button_text], timeout=30)
    if r.returncode != 0 or "Found" not in r.stdout:
        result["status"] = "pdf_button_not_found"
        result["error"] = f"Could not find '{button_text}' on page"
        return result

    ref = _find_ref(r.stdout, button_text)
    if not ref:
        result["status"] = "ref_not_found"
        result["error"] = f"Found '{button_text}' but could not extract ref"
        return result

    if verbose:
        print(f"[download_one] Clicking ref {ref} for '{button_text}'", file=sys.stderr)

    before = set(glob.glob(str(PLAYWRIGHT_DOWNLOAD_DIR / "*.pdf")))
    r = _run(["click", ref], timeout=120)
    if r.returncode != 0:
        result["status"] = "click_failed"
        result["error"] = r.stderr or r.stdout
        return result

    # Wait for download
    downloaded = _wait_for_new_pdf(before)
    if not downloaded:
        result["status"] = "download_timeout"
        result["error"] = "No new PDF appeared in .playwright-cli/"
        return result

    # Move and verify
    shutil.move(str(downloaded), str(out_path))
    if not _verify_pdf(out_path):
        out_path.unlink(missing_ok=True)
        result["status"] = "invalid_pdf"
        result["error"] = "Downloaded file is not a valid PDF"
        return result

    result["status"] = "downloaded"
    result["bytes"] = out_path.stat().st_size
    return result


def main():
    parser = argparse.ArgumentParser(description="Download one OA paper PDF via Playwright")
    parser.add_argument("--pmcid", required=True)
    parser.add_argument("--doi", required=True)
    parser.add_argument("--journal", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--filename", required=True)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    result = download_paper(args.pmcid, args.doi, args.journal, Path(args.out), args.filename, verbose=args.verbose)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["status"] == "downloaded" else 1)


if __name__ == "__main__":
    main()
