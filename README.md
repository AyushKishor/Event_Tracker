# Partner Event Tracker

Monthly tracker of channel/partner events involving Microsoft, AWS, Google, Salesforce, ServiceNow and Oracle,
limited to New York, Seattle, India, Bay Area, Texas (plus virtual). Output is `tracker.xlsx` with one sheet per year (**2026**, **2027**) plus `tracker_2026.csv` / `tracker_2027.csv` for Power Query. Nothing dated before `earliest_date` (2026-08-01) is kept.

## How it works
`python refresh.py` scrapes the pages in `sources.yaml` (the finite watchlist), optionally runs web-search
**Discovery** for new pages (needs `BRAVE_API_KEY`), tags companies and regions using `config.yaml`, and appends
only new events. Existing rows are never modified.

GitHub Actions (`.github/workflows/monthly-refresh.yml`) runs this on the 1st and 15th of each month and commits the
updated workbook. Trigger it manually from the Actions tab (workflow_dispatch). Optional repo secrets: `BRAVE_API_KEY` (Discovery) and
`FIRECRAWL_API_KEY` (pages that block normal scrapers, e.g. ServiceNow). Scheduled workflows only run from the
default branch, so merge this branch first. 

## Local use
```
pip install -r requirements.txt
python -m playwright install chromium   # for JS-rendered pages
python refresh.py [--no-discovery]
python -m pytest
```

## Web search (Discovery)
Needs the `TAVILY_API_KEY` repo secret: Tavily's free plan is 1,000 searches a month, no card (a run uses ~150).
`BRAVE_API_KEY` also works if you have one. Every run searches
- the six core companies: "{company} partner summit / channel partner event / partner ecosystem conference {year}"
- the main event cities (the five regions plus Las Vegas, Chicago, Atlanta): "partner summit / channel partner event /
  alliances ecosystem conference {city} {year}"
- each named flagship whose page shows no date (blocked sites like ServiceNow, SAP, Dell, or next edition not on the
  page yet): "{event} {year} dates location", read from the search result snippets
- from July on, next year as well.

## Events with no date yet
A tracked flagship whose next date is not published yet stays in the sheet with Date / Year = **TBD** (sheet
"Date TBD", file `tracker_tbd.csv`, and in `tracker_all.csv`). When a later monthly run finds the date, the dated
row replaces the TBD one.

## Schedule
The refresh runs **twice a month, on the 1st and the 15th** (13:00 UTC; GitHub often starts it a few hours late).
As soon as a scheduled refresh finishes, the email workflow sends the events in the **next 4 weeks**, so the email
always uses fresh data (typically the same day, occasionally the next). Manual refreshes never trigger an email.

## Email (free)
`.github/workflows/digest.yml` emails dated events in the next 28 days (including events already under way). Recipients
are in **Bcc**, so nobody sees the others' addresses. Repo secrets (Settings > Secrets and variables > Actions):
`EMAIL_TO` (comma-separated addresses), `EMAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`.
Free options: **Brevo** (300 emails/day; host `smtp-relay.brevo.com`, port `587`, login + SMTP key from Brevo's
SMTP & API page) or **Gmail** (host `smtp.gmail.com`, port `587`, your address + an app password).
Until all are set, nothing is sent. Test from the Actions tab: "Run workflow" builds a preview (downloadable
`digest-preview` artifact) and only emails if you tick **send**. Locally: `python scripts/send_digest.py`.

## Keeping junk out
Search results must look like an event (a tracked company or channel/partner word in the title, an event word, no
articles / calendars / "register now" pages / meetups / webinars / date-in-title pages), carry their year, and must not
duplicate a flagship that has its own page. Flagship dates found by search are only trusted from the company's own site;
otherwise the row stays "Date TBD". `python scripts/prune_junk.py [--dry-run]` re-applies these rules to existing rows.

## What gets kept
Mirrors the manually kept 2026 tracker (`scripts/coverage_check.py <xlsx>` replays any such sheet through the filters):
- Events naming a tracked account (the six core partners plus the other target accounts in `config.yaml`), anywhere in the world; Region is `Other` outside the five priority regions.
- Channel / partnership-industry events (Channel Partners, MSP Summit, PartnerTechX, Catalyst, ...) and named general-tech events (CES, TechCrunch Disrupt, ...).
- Not kept: community meetups, user groups, mixers and co-branded sponsor meetups (`skip_words` in `config.yaml`).
- `python scripts/import_legacy.py <old.xlsx>` loads the old sheet into `tracker.xlsx` (already done for the 2026 sheet).

## Source options (`sources.yaml`)
`host` default organiser · `require_company` / `require_keyword` filters · `name` + `single` for one-event flagship
pages (reads the date written next to the name) · `name_pattern` regex for pages listing several named editions
(e.g. NVIDIA GTC) · `name_with_heading` for city listings (Microsoft AI Tour).
Each page is tried as: JSON-LD / embedded app JSON -> HTML cards -> headless browser -> Firecrawl markdown.

## Limits
- Extraction uses schema.org Event data first, then a card/date heuristic. Pages that show neither need a
  custom parser or a better URL; sources returning nothing are listed at the end of each run.
- Company attendance and speakers are only detected where the page names them.
- channelsalesassociation.com has no public events page; use vendor/third-party sources and Discovery.
- Pages that return nothing (listed at the end of every run) usually need `FIRECRAWL_API_KEY`, a `name`/`single` entry, or a more specific URL.
