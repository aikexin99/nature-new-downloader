#!/usr/bin/env python3
"""Search PubMed Central via NCBI E-utilities and return ranked candidates.

Usage:
    python search_pmc.py --topic "regional anesthesia" --retmax 20
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from typing import List, Dict, Any

ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

# Publishers observed to work with Playwright in this environment.
WORKING_PUBLISHERS = {
    "BMC anesthesiology",
    "BMC Anesthesiol",
    "Medical science monitor",
    "Med Sci Monit",
    "Nature communications",
    "Nat Commun",
    "Scientific reports",
    "Sci Rep",
}

# Publishers known to block direct/Playwright access in this environment.
BLOCKED_PUBLISHERS = {
    "Journal of feline medicine and surgery",  # Sage
    "Braz J Anesthesiol",                     # Elsevier
    "Brazilian Journal of Anesthesiology",
    "Journal of clinical anesthesia",         # Elsevier
    "Anesthesia and analgesia",               # Wolters Kluwer
}


def _fetch(url: str) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (NatureNewDownloader/1.0)"},
    )
    # Disable system proxies to avoid connection issues in some environments.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_pmc(topic: str, retmax: int = 20) -> List[Dict[str, Any]]:
    """Return list of paper dicts from PMC for the given topic."""
    encoded_topic = urllib.parse.quote(topic, safe="")
    search_url = f"{ESEARCH}?db=pmc&term={encoded_topic}&retmax={retmax}&retmode=json"
    search_data = _fetch(search_url)
    ids = search_data.get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []

    # NCBI asks for a short delay between eutils calls.
    time.sleep(0.4)

    ids_str = ",".join(ids)
    summary_url = f"{ESUMMARY}?db=pmc&id={ids_str}&retmode=json"
    summary_data = _fetch(summary_url)

    result = summary_data.get("result", {})
    papers = []
    for uid in result.get("uids", []):
        item = result[uid]
        article_ids = {aid["idtype"]: aid["value"] for aid in item.get("articleids", [])}
        authors = [a["name"] for a in item.get("authors", []) if "name" in a]
        journal = item.get("fulljournalname", item.get("source", ""))

        paper = {
            "uid": uid,
            "pmcid": article_ids.get("pmcid", f"PMC{uid}"),
            "pmid": article_ids.get("pmid"),
            "doi": article_ids.get("doi"),
            "pii": article_ids.get("pii"),
            "title": item.get("title", ""),
            "authors": authors,
            "year": item.get("pubdate", "").split()[0] if item.get("pubdate") else "",
            "pubdate": item.get("pubdate", ""),
            "journal": journal,
            "journal_abbrev": item.get("source", ""),
            "volume": item.get("volume", ""),
            "issue": item.get("issue", ""),
            "pages": item.get("pages", ""),
        }
        papers.append(paper)
    return papers


def classify_publisher(paper: Dict[str, Any]) -> str:
    """Return 'working', 'blocked', or 'unknown' for the paper's publisher."""
    journal = (paper.get("journal") or "").lower()
    abbrev = (paper.get("journal_abbrev") or "").lower()
    for name in BLOCKED_PUBLISHERS:
        if name.lower() in journal or name.lower() in abbrev:
            return "blocked"
    for name in WORKING_PUBLISHERS:
        if name.lower() in journal or name.lower() in abbrev:
            return "working"
    return "unknown"


def main():
    parser = argparse.ArgumentParser(description="Search PMC via E-utilities")
    parser.add_argument("--topic", required=True, help="Search query")
    parser.add_argument("--retmax", type=int, default=20, help="Max results")
    parser.add_argument("--working-only", action="store_true", help="Only return working publishers")
    parser.add_argument("--exclude-blocked", action="store_true", default=True, help="Exclude blocked publishers")
    args = parser.parse_args()

    papers = search_pmc(args.topic, args.retmax)
    for p in papers:
        p["publisher_status"] = classify_publisher(p)

    if args.exclude_blocked:
        papers = [p for p in papers if p["publisher_status"] != "blocked"]
    if args.working_only:
        papers = [p for p in papers if p["publisher_status"] == "working"]

    print(json.dumps({"count": len(papers), "papers": papers}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
