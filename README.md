# nature-new-downloader

[中文介绍](README_CN.md)

A pragmatic Playwright-first downloader for English open-access biomedical literature, optimized for environments where direct HTTP/PMC PDF downloads are blocked by anti-bot protection.

## Quick start

```bash
python C:\Users\Mac\.claude\skills\nature-new-downloader\scripts\batch_download.py \
  --topic "regional anesthesia" \
  --count 5 \
  --out "C:\Users\Mac\麻醉文献" \
  --verbose
```

## What it does

1. Searches **PubMed Central** via NCBI E-utilities API (avoids PubMed/PMC reCAPTCHA).
2. Filters candidates to publishers known to work with Playwright in this environment.
3. Uses `playwright-cli` to open each article page, accept cookies, and click "Download PDF".
4. Moves the downloaded PDF from `.playwright-cli/` to your target folder.
5. Saves metadata `.txt` and a `manifest.json` for each paper.
6. If a publisher blocks, automatically skips to the next candidate.

## Known publisher status

| Publisher | Status |
|---|---|
| Springer Nature (BMC, Nature Communications, Scientific Reports) | ✅ Working |
| Medical Science Monitor | ✅ Working |
| Sage | ❌ Blocked (403) |
| Elsevier / ScienceDirect | ❌ Blocked (403) |
| PMC direct-PDF URL | ❌ Blocked (reCAPTCHA) |

## Files

- `scripts/search_pmc.py` — PMC search via E-utilities
- `scripts/download_one.py` — single-paper PDF download via Playwright
- `scripts/batch_download.py` — search + download N papers
- `SKILL.md` — detailed instructions and pitfall notes for the agent

## Output

```text
<out_folder>/
  01_<PMCID>.pdf
  01_<PMCID>_metadata.txt
  02_<PMCID>.pdf
  02_<PMCID>_metadata.txt
  ...
  manifest.json
```

## Requirements

- Python 3
- `playwright-cli` available on PATH
- Internet connection

No institutional login, CDP proxy, or publisher API key is required for the OA publishers listed as working.
