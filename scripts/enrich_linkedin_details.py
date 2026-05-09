"""
Retroactively fetch LinkedIn job detail pages for existing master-CSV records
and recover full_text, salary_raw, and contract_text.

The LinkedIn guest API endpoint /jobs-guest/jobs/api/jobPosting/{job_id} is
publicly accessible (no authentication) and returns the complete job description
HTML, including salary text that employers embed in the description body.

Usage:
    python -m scripts.enrich_linkedin_details             # full run (~3 h)
    python -m scripts.enrich_linkedin_details --limit 20  # smoke test

Outputs:
    data_processed/postdoc_jobs_master_real_v2_enriched.csv
    data_processed/linkedin_enrich_checkpoint.json         (resumable)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT       = Path(__file__).resolve().parents[1]
PROC_DIR   = ROOT / "data_processed"
MASTER_IN  = PROC_DIR / "postdoc_jobs_master_real_v2.csv"
MASTER_OUT = PROC_DIR / "postdoc_jobs_master_real_v2_enriched.csv"
CKPT_FILE  = PROC_DIR / "linkedin_enrich_checkpoint.json"

_DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)
_CKPT_SAVE_EVERY = 50   # save checkpoint every N records
_EMPTY_VALUES = {"", "none", "nan", "unknown", "n/a"}  # treat these as missing


# ── Job ID extraction ─────────────────────────────────────────────────────────

def extract_job_id(url: str) -> str | None:
    """Extract numeric LinkedIn job ID from any LinkedIn job URL format."""
    if not url or not isinstance(url, str):
        return None
    m = re.search(r"-(\d{7,})(?:\?|$|/)", url)
    if not m:
        m = re.search(r"/(\d{7,})(?:\?|$|/)", url)
    return m.group(1) if m else None


# ── Detail page parsing ───────────────────────────────────────────────────────

def parse_detail_html(html: str) -> dict:
    """
    Parse LinkedIn job detail page HTML.
    Returns dict with keys: full_text, salary_raw, contract_text, posting_date_detail.
    All values may be None.
    """
    soup = BeautifulSoup(html, "lxml")

    # ── Full text ─────────────────────────────────────────────────────────────
    # LinkedIn wraps the job description in one of these containers
    desc_div = (
        soup.select_one("div.description__text")
        or soup.select_one("div[class*='show-more-less-html']")
        or soup.select_one("section.description")
    )
    full_text: str | None = None
    if desc_div:
        full_text = desc_div.get_text(separator=" ", strip=True)
        full_text = re.sub(r"\s{2,}", " ", full_text).strip()
        if len(full_text) < 50:
            full_text = None

    # ── Salary raw snippet ────────────────────────────────────────────────────
    salary_raw: str | None = None
    if full_text:
        # Priority 1: "salary: $X" / "pay: $X" / "compensation: $X" labelled lines
        m = re.search(
            r"(?:salary|pay|compensation|stipend|remuneration)"
            r"[^.\n]{0,80}?"
            r"[\$€£¥][\d,. ]+(?:per\s+\w+|/\w+|annually|per\s+annum|p\.?a\.?|per\s+year|per\s+month)?",
            full_text, re.IGNORECASE,
        )
        if m:
            salary_raw = m.group(0).strip()[:200]

        if not salary_raw:
            # Priority 2: "The expected pay is $X"
            m = re.search(
                r"(?:expected\s+pay|annual\s+salary|total\s+compensation)[^.\n]{0,60}?"
                r"[\$€£¥][\d,. ]+[^\n.]{0,60}",
                full_text, re.IGNORECASE,
            )
            if m:
                salary_raw = m.group(0).strip()[:200]

        if not salary_raw:
            # Priority 3: bare currency amount with period qualifier
            m = re.search(
                r"[\$€£¥][\d,]+(?:\.\d{1,2})?\s*"
                r"(?:per\s+(?:year|annum|month)|/year|/month|annually|p\.?a\.?)",
                full_text, re.IGNORECASE,
            )
            if m:
                # grab a bit of context before the match for clarity
                start = max(0, m.start() - 20)
                salary_raw = full_text[start : m.end() + 40].strip()[:200]

    # ── Contract text ─────────────────────────────────────────────────────────
    contract_raw: str | None = None
    if full_text:
        m = re.search(
            r"(?:contract|appointment|duration|term)[^.\n]{0,120}?"
            r"(?:\d+\s*(?:year|month|week)|fixed[- ]term|permanent|temporary)",
            full_text, re.IGNORECASE,
        )
        if m:
            contract_raw = m.group(0).strip()[:300]

    # ── Posting date from detail page ─────────────────────────────────────────
    posting_date_detail: str | None = None
    date_el = soup.select_one("time[datetime]")
    if date_el:
        dt_attr = date_el.get("datetime", "")
        if re.match(r"\d{4}-\d{2}-\d{2}", dt_attr):
            posting_date_detail = dt_attr[:10]

    return {
        "full_text":           full_text,
        "salary_raw":          salary_raw,
        "contract_text":       contract_raw,
        "posting_date_detail": posting_date_detail,
    }


# ── HTTP fetch ────────────────────────────────────────────────────────────────

def fetch_detail(session: requests.Session, job_id: str, retries: int = 2) -> dict:
    """
    Fetch the detail page for a LinkedIn job ID.
    Returns dict with 'status' ('ok'/'404'/'error') plus parsed fields.
    """
    url = _DETAIL_URL.format(job_id=job_id)
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=20)
            if resp.status_code == 404:
                return {"status": "404", "full_text": None, "salary_raw": None,
                        "contract_text": None, "posting_date_detail": None}
            if resp.status_code == 429:
                wait = 60 if attempt == 0 else 300
                print(f"    [429] rate limited — sleeping {wait}s")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            parsed = parse_detail_html(resp.text)
            return {"status": "ok", **parsed}
        except requests.exceptions.RequestException as exc:
            if attempt < retries:
                wait = 30 * (attempt + 1)
                print(f"    [error] {exc} — sleeping {wait}s then retry")
                time.sleep(wait)
            else:
                return {"status": "error", "full_text": None, "salary_raw": None,
                        "contract_text": None, "posting_date_detail": None}
    return {"status": "error", "full_text": None, "salary_raw": None,
            "contract_text": None, "posting_date_detail": None}


# ── Rate limiting ─────────────────────────────────────────────────────────────

_last_request_t: float = 0.0

def rate_limit(min_s: float = 5.0, max_s: float = 8.0) -> None:
    global _last_request_t
    elapsed = time.time() - _last_request_t
    delay = random.uniform(min_s, max_s)
    if elapsed < delay:
        time.sleep(delay - elapsed)
    _last_request_t = time.time()


# ── Main ──────────────────────────────────────────────────────────────────────

def main(limit: int | None = None) -> None:
    print(f"[enrich] loading master CSV: {MASTER_IN.name}")
    df = pd.read_csv(MASTER_IN, low_memory=False)
    print(f"[enrich] total records: {len(df):,}")

    li_mask = df["source"] == "linkedin_jobs"
    li_idx  = df[li_mask].index.tolist()
    print(f"[enrich] LinkedIn records: {len(li_idx):,}")

    if limit:
        li_idx = li_idx[:limit]
        print(f"[enrich] --limit {limit}: processing first {limit} records only")

    # Load checkpoint
    checkpoint: dict = {}
    if CKPT_FILE.exists():
        checkpoint = json.loads(CKPT_FILE.read_text())
        print(f"[enrich] checkpoint loaded: {len(checkpoint):,} records already done")

    # Ensure required columns exist
    for col in ["full_text", "salary_raw", "contract_text"]:
        if col not in df.columns:
            df[col] = None

    session = requests.Session()
    session.headers.update({"User-Agent": _USER_AGENT})

    ok_count = skipped = not_found = error_count = 0
    salary_recovered = fulltext_recovered = 0

    for i, idx in enumerate(li_idx):
        url = df.at[idx, "url"]
        job_id = extract_job_id(str(url) if pd.notna(url) else "")

        if not job_id:
            skipped += 1
            continue

        if job_id in checkpoint:
            # Apply previously fetched data without re-fetching
            ckpt = checkpoint[job_id]
            if ckpt.get("status") == "ok":
                for field in ("full_text", "salary_raw", "contract_text"):
                    new_val = ckpt.get(field)
                    if new_val and len(str(new_val)) > 5:
                        cur = str(df.at[idx, field]) if pd.notna(df.at[idx, field]) else ""
                        if cur.strip().lower() in _EMPTY_VALUES or len(cur.strip()) < 5:
                            df.at[idx, field] = new_val
            skipped += 1
            continue

        rate_limit()
        result = fetch_detail(session, job_id)
        checkpoint[job_id] = result

        if result["status"] == "ok":
            ok_count += 1
            if result.get("full_text") and len(result["full_text"]) > 50:
                df.at[idx, "full_text"] = result["full_text"]
                fulltext_recovered += 1
            if result.get("salary_raw"):
                cur_sal = str(df.at[idx, "salary_raw"]) if pd.notna(df.at[idx, "salary_raw"]) else ""
                if cur_sal.strip().lower() in _EMPTY_VALUES or not cur_sal.strip():
                    df.at[idx, "salary_raw"] = result["salary_raw"]
                    salary_recovered += 1
            if result.get("contract_text"):
                df.at[idx, "contract_text"] = result["contract_text"]
        elif result["status"] == "404":
            not_found += 1
        else:
            error_count += 1

        # Progress
        if (i + 1) % 10 == 0 or (i + 1) == len(li_idx):
            pct = 100 * (i + 1) / len(li_idx)
            print(
                f"  [{i+1:,}/{len(li_idx):,} {pct:.0f}%] "
                f"ok={ok_count} salary={salary_recovered} fulltext={fulltext_recovered} "
                f"404={not_found} err={error_count}"
            )

        # Checkpoint save
        if (i + 1) % _CKPT_SAVE_EVERY == 0:
            CKPT_FILE.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2))
            print(f"  [checkpoint saved: {len(checkpoint):,} entries]")

    # Final checkpoint save
    CKPT_FILE.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2))

    print(f"\n[enrich] done")
    print(f"  fetched ok  : {ok_count:,}")
    print(f"  from cache  : {skipped:,}")
    print(f"  404 (expired): {not_found:,}")
    print(f"  errors      : {error_count:,}")
    print(f"  salary recovered : {salary_recovered:,}")
    print(f"  full text recovered: {fulltext_recovered:,}")

    print(f"\n[enrich] saving enriched master → {MASTER_OUT.name}")
    df.to_csv(MASTER_OUT, index=False)
    print(f"[enrich] saved ({len(df):,} records)")

    # Quick sanity check on LinkedIn salary recovery
    li_df = df[df["source"] == "linkedin_jobs"]

    def _has_real_value(series: pd.Series) -> pd.Series:
        return series.notna() & ~series.astype(str).str.strip().str.lower().isin(_EMPTY_VALUES)

    n_salary   = _has_real_value(li_df["salary_raw"]).sum()
    n_fulltext = (
        _has_real_value(li_df["full_text"])
        & li_df["full_text"].astype(str).str.len().gt(50)
    ).sum()
    print(f"\n[sanity] LinkedIn records in output: {len(li_df):,}")
    print(f"  salary_raw recovered : {n_salary:,} ({100*n_salary/len(li_df):.1f}%)")
    print(f"  full_text recovered  : {n_fulltext:,} ({100*n_fulltext/len(li_df):.1f}%)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enrich LinkedIn records with detail-page data")
    parser.add_argument("--limit", type=int, default=None,
                        help="Process at most N LinkedIn records (for testing)")
    args = parser.parse_args()
    main(limit=args.limit)
