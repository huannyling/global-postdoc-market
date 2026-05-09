"""
HigherEdJobs Playwright scraper — BLOCKED.

Investigation findings (2026-04-30):
    HigherEdJobs protects all job-search and listing pages with Imperva Incapsula
    (https://www.imperva.com/products/bot-management/). Any automated browser
    — including Playwright Chromium in headless mode — receives a bot-challenge
    iframe that returns an empty page body instead of job listings.

    robots.txt only disallows /ClickThru and /js paths, so the site is in-scope
    in principle; the blocker is the Incapsula layer, not a robots.txt restriction.

Reproduction:
    Loading https://www.higheredjobs.com/faculty/search.cfm?Keyword=postdoc returns:
        HTTP 200 with HTML body:
            <html><head><meta name="ROBOTS" content="NOINDEX,NOFOLLOW">
            <script src="/way-All-which-sitie-word-trone-How-will-to-our-h" ...>
            </script></head>
            <body><iframe id="main-iframe"
              src="/_Incapsula_Resource?SWUDNSAI=31&incident_id=..."></body>

    The iframe contains a JavaScript challenge that headless browsers fail.

Per-project policy (see requirements):
    "Do not bypass login, paywalls, CAPTCHAs, or access restrictions."
    Imperva Incapsula challenge = access restriction → scraping is not attempted.

Alternatives considered:
    1. playwright-stealth / undetected-chromium: bypasses some bot-detectors but
       Incapsula's challenge fingerprinting is robust; not guaranteed to work and
       risks account-level blocks.
    2. Residential-proxy services: would bypass Incapsula but raise ethical/legal
       concerns and are outside project scope.
    3. Official data feed: HigherEdJobs offers employer APIs; a data-partnership
       request could be sent to data@higheredjobs.com for research access.
    4. Alternative sources: US postdoc coverage is partially addressed by LinkedIn
       (location=United+States), Science Careers (AAAS), and EURAXESS.

This module is a placeholder that raises a clear error if instantiated,
to make the limitation visible in the codebase rather than silently absent.
"""
from __future__ import annotations


class HigherEdJobsPlaywrightScraper:
    """
    Placeholder — scraping is blocked by Imperva Incapsula.
    See module docstring for full investigation notes.
    """
    source_name = "higheredjobs_playwright"
    blocked = True
    blocker = "Imperva Incapsula (bot-challenge iframe, NOINDEX response)"

    def run_pilot(self, **_) -> None:
        raise RuntimeError(
            "HigherEdJobs is protected by Imperva Incapsula. "
            "Automated scraping cannot proceed without bypassing access controls, "
            "which is outside project policy. See module docstring for alternatives."
        )

    def run_full(self, **_) -> None:
        raise RuntimeError(
            "HigherEdJobs is protected by Imperva Incapsula. "
            "Automated scraping cannot proceed without bypassing access controls, "
            "which is outside project policy. See module docstring for alternatives."
        )
