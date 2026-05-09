"""
China postdoc scraper — targets accessible Chinese-language job platforms.

NOTE: Most major Chinese postdoc platforms (青塔, 科研人, 高校人才网) are
DNS-inaccessible from outside mainland China. This scraper targets:

  1. 中国博士后网 (chinapostdoctor.org.cn) — official Chinese postdoc registry
     Accessible internationally but JS-rendered → requires Playwright

  2. Top Chinese university career pages (Tsinghua, PKU, Fudan, SJTU, Zhejiang)
     Each has a dedicated postdoc section; static HTML parseable with requests

  3. 学术桥 (academicjob.cn) — if accessible
     Chinese academic job board with postdoc category

All records are filtered to postdoc / 博士后 titles.
Salary fields are typically not disclosed.

If run from within mainland China, add additional sources:
  - qingta.com       (青塔)
  - kesearch.cn      (科研人)
  - gaoxiaojob.com   (高校人才网)
"""
from __future__ import annotations

import asyncio
import re
import time
import random
from typing import Any

import pandas as pd
import requests
from bs4 import BeautifulSoup
from playwright.async_api import BrowserContext, Page

from scripts.scrapers.playwright.base_playwright import BasePlaywrightScraper

_POSTDOC_RE = re.compile(
    r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b|"
    r"\bpost-doctoral\b|\bpost\s+doctoral\b|"
    r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b|"
    r"博士后|博士後",
    re.IGNORECASE,
)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# University career pages that host postdoc listings (accessible internationally)
_UNIV_PAGES: list[dict] = [
    {
        "institution": "Tsinghua University",
        "country":     "China",
        "url":         "https://hr.tsinghua.edu.cn/postdoctor/index.htm",
        "list_sel":    "ul.list li, .news_list li, table.list tr",
        "title_sel":   "a",
        "link_attr":   "href",
        "base":        "https://hr.tsinghua.edu.cn",
    },
    {
        "institution": "Peking University",
        "country":     "China",
        "url":         "https://jobs.pku.edu.cn/postdoc.htm",
        "list_sel":    "ul.newslist li, .news_list li, .list li",
        "title_sel":   "a",
        "link_attr":   "href",
        "base":        "https://jobs.pku.edu.cn",
    },
    {
        "institution": "Fudan University",
        "country":     "China",
        "url":         "https://hr.fudan.edu.cn/zhx/zdbd.htm",
        "list_sel":    ".newslist li, ul.list li",
        "title_sel":   "a",
        "link_attr":   "href",
        "base":        "https://hr.fudan.edu.cn",
    },
    {
        "institution": "Shanghai Jiao Tong University",
        "country":     "China",
        "url":         "https://hr.sjtu.edu.cn/zhaopin/bshdcx/",
        "list_sel":    ".newslist li, .list-item",
        "title_sel":   "a",
        "link_attr":   "href",
        "base":        "https://hr.sjtu.edu.cn",
    },
    {
        "institution": "Zhejiang University",
        "country":     "China",
        "url":         "https://zjurc.zju.edu.cn/2019/0308/c32640a1492862/page.htm",
        "list_sel":    "ul li, .newslist li",
        "title_sel":   "a",
        "link_attr":   "href",
        "base":        "https://zjurc.zju.edu.cn",
    },
]


def _scrape_univ(entry: dict) -> list[dict]:
    """Scrape a single university postdoc page (static HTML)."""
    records: list[dict] = []
    try:
        r = requests.get(entry["url"], headers=_HEADERS, timeout=12)
        if r.status_code != 200:
            print(f"  [china_postdoc] {entry['institution']}: HTTP {r.status_code}")
            return records
        soup = BeautifulSoup(r.text, "lxml")
        items = soup.select(entry["list_sel"])
        for item in items:
            a = item.select_one(entry["title_sel"])
            if not a:
                continue
            title = a.get_text(strip=True)
            if not title or not _POSTDOC_RE.search(title):
                continue
            href = a.get(entry["link_attr"], "")
            if not href:
                continue
            if href.startswith("http"):
                url = href
            elif href.startswith("/"):
                url = entry["base"] + href
            else:
                url = entry["base"] + "/" + href

            records.append({
                "source":           "china_postdoc",
                "source_type":      "live_scrape",
                "scrape_date":      _today(),
                "posting_date":     None,
                "year":             None,
                "title":            title,
                "institution":      entry["institution"],
                "city":             None,
                "country":          entry["country"],
                "region":           "East Asia",
                "continent_region": "Asia",
                "url":              url,
                "full_text":        None,
                "salary_text":      None,
                "salary_raw":       None,
                "salary_min":       None,
                "salary_max":       None,
                "salary_currency":  None,
                "salary_period":    None,
                "salary_listed":    None,
                "contract_type":    None,
                "contract_length_months": None,
                "benefits_mentioned": None,
                "visa_support_mentioned": None,
            })
    except Exception as e:
        print(f"  [china_postdoc] {entry['institution']}: {e}")
    return records


def _today() -> str:
    from datetime import datetime
    return datetime.utcnow().strftime("%Y-%m-%d")


def scrape_chinese_universities() -> pd.DataFrame:
    """Scrape Chinese university postdoc pages (static HTML, accessible internationally)."""
    all_records: list[dict] = []
    for entry in _UNIV_PAGES:
        print(f"[china_postdoc] scraping {entry['institution']} …")
        recs = _scrape_univ(entry)
        print(f"  → {len(recs)} postdoc records")
        all_records.extend(recs)
        time.sleep(random.uniform(2.0, 4.0))
    print(f"[china_postdoc] done — {len(all_records)} records from Chinese universities")
    return pd.DataFrame(all_records) if all_records else pd.DataFrame()


# ── Playwright scraper for 中国博士后网 ────────────────────────────────────────

class ChinaPostdocNetScraper(BasePlaywrightScraper):
    """
    Playwright scraper for 中国博士后网 (chinapostdoctor.org.cn).
    The site is JS-rendered and requires a browser.
    NOTE: May require a China-accessible network for full coverage.
    """
    source_name = "china_postdoc_net"
    base_url    = "http://www.chinapostdoctor.org.cn"
    min_delay_s = 3.0
    max_delay_s = 6.0

    async def _scrape(self, ctx: BrowserContext, **kwargs) -> list[dict]:
        records: list[dict] = []
        page = await ctx.new_page()
        scrape_date = self.scrape_date()

        try:
            await page.goto(self.base_url, wait_until="networkidle", timeout=30_000)
            await page.wait_for_timeout(3000)

            # Try to find postdoc recruitment listings
            for selector in [
                'a[href*="postdoctor"], a[href*="recruit"], a[href*="job"]',
                'a:text-matches("博士后")',
                '.menu a',
            ]:
                links = await page.query_selector_all(selector)
                for link in links[:5]:
                    txt  = (await link.inner_text()).strip()
                    href = (await link.get_attribute("href")) or ""
                    if "博士后" in txt or "招聘" in txt or "postdoc" in txt.lower():
                        full_url = href if href.startswith("http") else self.base_url + href
                        print(f"  [china_postdoc_net] found section: {txt} → {full_url}")
                        # Navigate to listing page
                        await page.goto(full_url, wait_until="domcontentloaded", timeout=20_000)
                        await page.wait_for_timeout(2000)
                        items = await page.query_selector_all("li a, .list-item a, table tr a")
                        for item in items:
                            title = (await item.inner_text()).strip()
                            if not title or not _POSTDOC_RE.search(title):
                                continue
                            url   = (await item.get_attribute("href")) or ""
                            if not url.startswith("http"):
                                url = self.base_url + url
                            records.append({
                                "source": "china_postdoc_net",
                                "source_type": "live_scrape",
                                "scrape_date": scrape_date,
                                "posting_date": None, "year": None,
                                "title": title,
                                "institution": None,
                                "city": None, "country": "China",
                                "region": "East Asia", "continent_region": "Asia",
                                "url": url,
                                "full_text": None, "salary_text": None,
                                "salary_raw": None, "salary_min": None,
                                "salary_max": None, "salary_currency": None,
                                "salary_period": None, "salary_listed": None,
                                "contract_type": None, "contract_length_months": None,
                                "benefits_mentioned": None, "visa_support_mentioned": None,
                            })
        except Exception as e:
            print(f"  [china_postdoc_net] error: {e}")
        finally:
            await page.close()

        return records

    def scrape_sync(self) -> pd.DataFrame:
        records = asyncio.run(self.run())
        return pd.DataFrame(records) if records else pd.DataFrame()
