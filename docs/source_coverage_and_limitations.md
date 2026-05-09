# Source Coverage and Limitations

## Study Window

- Target period: 2020-01-01 to 2025-12-31
- Raw records collected: 7,700
- Deduplicated records retained: 7,468
- Years covered after cleaning: 2024-2026

## Source Strategy

### euraxess
- Source type: mixed
- Collection method: paginated_search
- Archive support: no
- Notes: Live EURAXESS job search. All ~10,090 researcher listings (page=N pagination). Predominantly EU postdoc/fellowship opportunities.

### jobs_ac_uk
- Source type: mixed
- Collection method: job_board
- Archive support: no
- Notes: Live jobs.ac.uk search. Primary: Research & Fellowships category (~2400 jobs). Supplementary: extra keyword searches for postdoc listings outside that category.

### the_unijobs
- Source type: mixed
- Collection method: job_board
- Archive support: no
- Notes: Live Times Higher Education Unijobs Research listings. ~1300 global academic research/postdoc positions. No posting dates available.

### linkedin_jobs
- Source type: mixed
- Collection method: paginated_search
- Archive support: no
- Notes: Live LinkedIn job search via guest API. Postdoctoral/research positions worldwide. Up to ~1,000 results per keyword (LinkedIn cap), multiple keywords used.

### science_careers
- Source type: mixed
- Collection method: paginated_search
- Archive support: no
- Notes: Live AAAS/Science Careers research job board. ~260 global research/postdoc listings (primarily US, Canada, Europe). Madgex platform — same structure as THE Unijobs.

### euro_science_jobs
- Source type: mixed
- Collection method: single_page_listing
- Archive support: no
- Notes: Live EuroScienceJobs postdoc listings. ~100 European research/postdoc positions per scrape. Primarily Northern/Western Europe.

## Coverage Caveats

- Historical backfill may be incomplete where job boards do not expose deep pagination, sitemaps, or public archives.
- Archived pages, RSS retention, and institution-level collections should be prioritized in future live runs to improve 2020-2022 completeness.
- Salary reporting remains source-dependent; missing salary fields do not imply zero salary.
- Duplicate resolution is deterministic and conservative, based on title, institution, city, country, and posting date fingerprints.

## Raw Source Counts

| source            | raw_records | min_posting_date | max_posting_date | source_type |
| ----------------- | ----------- | ---------------- | ---------------- | ----------- |
| linkedin_jobs     | 3501        | 2024-01-11       | 2026-05-01       | live_scrape |
| jobs_ac_uk        | 2254        | 2025-12-03       | 2026-04-30       | live_scrape |
| the_unijobs       | 1230        |                  |                  | live_scrape |
| euraxess          | 375         | 2026-04-29       | 2026-04-30       | live_scrape |
| science_careers   | 259         |                  |                  | live_scrape |
| euro_science_jobs | 81          |                  |                  | live_scrape |

## Source-Year Coverage

| source            | year   | postings | countries |
| ----------------- | ------ | -------- | --------- |
| euraxess          | 2026.0 | 375      | 29        |
| euro_science_jobs |        | 81       | 14        |
| jobs_ac_uk        | 2025.0 | 1        | 1         |
| jobs_ac_uk        | 2026.0 | 2253     | 1         |
| linkedin_jobs     | 2024.0 | 41       | 5         |
| linkedin_jobs     | 2025.0 | 436      | 20        |
| linkedin_jobs     | 2026.0 | 3024     | 34        |
| science_careers   |        | 259      | 17        |
| the_unijobs       |        | 1230     | 22        |

## Map Coverage Notes

- Countries represented in the cleaned dataset: 53
- Countries matched to the Natural Earth map layer: 49
- Countries below the count threshold for the count map: 32
- Countries below the sample threshold for the transparency map: 34
- Source imbalance can leave some countries absent or weakly represented even when they are present in the world map baselayer.
- Countries not available as polygons in the map layer: Unknown, Singapore, Hong Kong, European Union
- Countries rendered as point markers because the polygon layer omits them: Singapore
- Low-count countries marked separately on the map: Denmark, Spain, Portugal, Greece, South Korea, Vietnam, Norway, New Zealand, Belgium, Poland, Luxembourg, Uzbekistan ...
