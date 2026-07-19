---
name: nature-new-downloader
description: Use when a user asks to download English open-access biomedical/anesthesia papers as PDFs, especially when direct HTTP/PMC downloads are blocked by anti-bot protection.
metadata:
  compatibility: Requires Python 3, Node.js (for playwright-cli), and a working internet connection. No institutional login or CDP proxy required for OA publishers that work with Playwright.
---

# Nature New Downloader

A pragmatic, Playwright-first downloader for English open-access (OA) biomedical literature. Born from the observation that many environments block direct HTTP/PMC PDF downloads with reCAPTCHA/403, while a real Chromium controlled by `playwright-cli` can still retrieve PDFs from several major OA publishers.

## When to use

- User wants full-text PDFs of English biomedical/anesthesia papers.
- Direct `requests`/`curl`/PMC PDF links fail with reCAPTCHA, 403, or connection reset.
- The user does not want to configure institutional access or CDP proxy.
- Target papers are OA or free-full-text in PMC.

## Core workflow

```text
1. Parse user request (topic, count, output folder, SI preference)
2. Search PMC via NCBI E-utilities API  (avoids PubMed/PMC web reCAPTCHA)
3. Score/filter candidate papers
4. For each candidate, route to the best publisher strategy
5. Use playwright-cli to open the article page, accept cookies, click "Download PDF"
6. Move downloaded PDF from .playwright-cli/ to the target folder
7. Save metadata .txt and manifest.json
8. If a publisher blocks, replace with another candidate from accessible publishers
```

## Lessons learned / pitfalls

These are the concrete blockers discovered during initial deployment and how to avoid them.

### 1. PubMed/PMC web pages trigger reCAPTCHA for Playwright
- **Pitfall:** `playwright-cli goto https://pubmed.ncbi.nlm.nih.gov/?term=anesthesia` immediately shows "正在检查您的浏览器".
- **Fix:** Never scrape PubMed/PMC HTML. Use NCBI E-utilities (`eutils.ncbi.nlm.nih.gov`) for search and metadata.
- **Command pattern:**
  ```bash
  https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pmc&term=<query>&retmax=<n>&retmode=json
  https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pmc&id=<pmcids>&retmode=json
  ```

### 2. PMC direct-PDF links return reCAPTCHA HTML, not PDF
- **Pitfall:** `https://www.ncbi.nlm.nih.gov/pmc/articles/PMC13380117/pdf/` returns HTML with Google reCAPTCHA.
- **Fix:** Do not download from PMC direct-PDF URLs. Go to the publisher article landing page and use the publisher's own PDF button.

### 3. Europe PMC closes connections from this environment
- **Pitfall:** `https://europepmc.org/backend/ptpmcrender.fcgi?accid=PMC...&blobtype=pdf` results in `RemoteDisconnected`.
- **Fix:** Skip Europe PMC in this environment; rely on publisher sites.

### 4. Direct publisher PDF URLs (Sage, Elsevier) return 403 or timeout
- **Pitfall:** `https://journals.sagepub.com/doi/pdf/...` and ScienceDirect give 403 even with User-Agent headers.
- **Fix:** Always navigate to the article landing page first via Playwright, accept cookies if prompted, then click the visible "Download PDF" button.

### 5. Cookie banners intercept clicks
- **Pitfall:** Clicking "Download PDF" fails with "<dialog class=cc-banner> intercepts pointer events".
- **Fix:** Search for "Accept all cookies" (or "Reject optional cookies") and click it before attempting PDF download on Springer Nature / Nature sites.

### 6. Some publishers are entirely inaccessible in this environment
- **Blocked publishers observed:** Sage (403 on article page), Elsevier/ScienceDirect (403).
- **Working publishers observed:** Springer Nature (BMC Anesthesiology, Nature Communications), Medical Science Monitor.
- **Strategy:** Maintain a publisher allow-list. If a candidate is from a blocked publisher, automatically replace it with the next best candidate from a working publisher.

### 7. Playwright downloads go to `.playwright-cli/`
- **Pitfall:** Downloaded files land in `C:\Users\<user>\.playwright-cli\` with their original filenames, not the target folder.
- **Fix:** After each successful download event, glob `~/.playwright-cli/*.pdf` and move/rename the newest file to the target folder with a readable name.

### 8. File naming and metadata
- Use pattern: `<order>_<PMCID>.pdf` and `<order>_<PMCID>_metadata.txt`.
- Verify every saved PDF starts with `%PDF` magic bytes.
- Save a `manifest.json` with title, authors, year, journal, DOI, PMCID, PMID, publisher, PDF filename, and download status.

## Publisher routing table

| Publisher / Journal family | Strategy | Status in test env |
|---|---|---|
| Springer Nature (BMC, Nature Communications) | Playwright article page → accept cookies → click Download PDF | ✅ Working |
| Medical Science Monitor (medscimonit.com) | Playwright abstract page → click "Download PDF version" | ✅ Working |
| Sage | Article page 403 | ❌ Blocked |
| Elsevier / ScienceDirect | 403 | ❌ Blocked |
| PMC direct PDF | reCAPTCHA | ❌ Blocked |
| Europe PMC | Connection closed | ❌ Blocked |

When a candidate is from a blocked publisher, replace it with the next candidate from ✅ Working publishers.

## Recommended candidate journals for anesthesia

High-yield, working journals observed during testing:
- `BMC Anesthesiology`
- `Medical Science Monitor`
- `Nature Communications` (when anesthesia/analgesia themed)

Search query template:
```text
anesthesia AND ("BMC Anesthesiol"[Journal] OR "Med Sci Monit"[Journal])
```

For broader topics, generalize to:
```text
<topic> AND ("BMC Anesthesiol"[Journal] OR "Med Sci Monit"[Journal] OR "Sci Rep"[Journal] OR "Nat Commun"[Journal])
```

## Main entry point

Use `scripts/batch_download.py`:

```bash
python scripts/batch_download.py \
  --topic "regional anesthesia" \
  --count 5 \
  --out "C:\Users\Mac\麻醉文献"
```

Arguments:
- `--topic`: search query for PMC E-utilities
- `--count`: number of papers to download
- `--out`: target folder (created if missing)
- `--si`: optional; include supplementary information if available (not implemented in v1)

## Single-paper helper

```bash
python scripts/download_one.py \
  --pmcid PMC13379977 \
  --doi 10.1186/s12871-026-03946-1 \
  --out "C:\Users\Mac\麻醉文献" \
  --filename "03_PMC13379977.pdf"
```

## Verification

After every download, verify:
1. File exists.
2. First 4 bytes are `%PDF`.
3. File size is plausible (>10 KB for a research article).
4. Metadata file is written.

## Boundaries

- Only download clearly open-access or free-full-text papers.
- Do not bypass paywalls, institutional login, or DRM.
- Do not ask users for passwords, OTPs, or cookies.
- If a publisher shows reCAPTCHA/Cloudflare that Playwright cannot solve automatically, mark the paper as blocked and replace it rather than retrying indefinitely.

## Output structure

```text
<out_folder>/
  01_<PMCID>.pdf
  01_<PMCID>_metadata.txt
  02_<PMCID>.pdf
  02_<PMCID>_metadata.txt
  ...
  manifest.json
```

`manifest.json` contains:
- `count`
- `folder`
- `papers`: list of objects with `pmcid`, `pmid`, `doi`, `title`, `authors`, `year`, `journal`, `pdf_filename`, `status`, `bytes`, `source_url`
