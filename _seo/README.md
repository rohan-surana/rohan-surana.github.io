# SEO role pages

Builds `/jobs/` (hub), `/jobs/<role>` (6 pages) and `/guides/<slug>` (2 guides) as static HTML.
This folder starts with `_`, so GitHub Pages (Jekyll) does not serve it.

## Files
- `config.json`: cutoff date, role patterns, `archive_rows_per_page` (0 = every role up to the cutoff), `intern` pattern (intern rows are listed on the pages but kept out of pay, experience and report stats), `live_csv` (published SEO tab URL)
- `prep.py`: monthly. Turns Access-sheet pulls into `data.json`. Splits multi-role posts ("A; B") into one row per role. Company names only for rows on or before the cutoff; newer rows keep only city, experience band, source and pay (no title, no date).
- `data.json`: output of prep.py
- `live.csv`: newest counts + blurred rows from the teaser sheet's SEO tab (refreshed nightly by the Action)
- `build.py`: writes the pages and the `seo:start/seo:end` block in sitemap.xml
- `common.py`: pay, experience and city parsers

## Nightly (automatic)
`.github/workflows/seo-pages.yml` runs `python _seo/build.py --fetch` at 21:30 IST and commits if anything changed.
If the CSV fetch fails, yesterday's live.csv is kept; rows older than 3 days are hidden and only counts show.

## Monthly (1st of the month, with the Notion cutoff move)
1. Set `cutoff` in config.json to the last day of the month before last (1 Jan -> 2026-11-30).
2. Pull Posts!A3:C, Posts!F4:H, Jobs!A1:C, Jobs!E4:G from the Access sheet as Sheets API JSON.
3. `python _seo/prep.py posts_AC.json posts_FH.json jobs_AC.json jobs_EG.json`
4. `python _seo/build.py`, check page source (no startup names dated after the cutoff), push.

## SEO tab (teaser sheet)
Tab "SEO" in "Startup Operator Roles Tracker - Website Teaser (Public)". One formula in A1. Columns:
family, kind (count7 | count30 | row), date, role, experience, pay, location, source. Up to 6 rows per role type
from the last 30 days, newest first, then by a score (pay listed, founder post, under 7 years, not director/VP/head).
Role patterns in the formula must match config.json. LET names must not look like cell refs (n7 broke it).
