"""Hourly copy of the live-roles feed onto rohansurana.com (2026-12-16).

Why: Google's published-CSV endpoint randomly stalls for 5-9 s, and the tracker page's strip gives up
after a while, so some visitors saw no strip and no free picks. Visitors now read /data/live-roles.csv
from this site (~0.1 s); only this script waits on Google.

What it does:
  1. Reads the feed URL from the tracker page (data-src on #liveRoles), so there is one source of truth.
  2. Fetches it (3 tries, generous timeouts).
  3. Checks it the same way live-roles.js does: counts, newest date, at least 3 rows, no links/emails/
     domains in the locked rows, free picks only with a LinkedIn link. Anything odd -> keep the old file.
  4. Drops the 'checked' (NOW) row, which changes every hour and isn't used by the page, so the file
     only changes when roles or counts change (about twice a day).
  5. Writes data/live-roles.csv only if it changed. Exit 0 = fine (changed or not), 1 = fetch/check failed
     (GitHub then emails the repo owner; the page falls back to Google by itself).
Stdlib only. Run: python _live/snapshot.py
"""
import csv, io, re, sys, time, urllib.request, datetime, html, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / 'services' / 'startup-operator-roles-tracker.html'
OUT = ROOT / 'data' / 'live-roles.csv'

LEAK = re.compile(r'(https?://|www\.|linkedin\.com|lnkd\.in|[\w.+-]+@[\w-]+\.[a-z]{2,}|\b[\w-]+\.(com|in|io|co|ai|org|net|app)\b)', re.I)
FREE_LINK = re.compile(r'^https://(www\.)?linkedin\.com/[^\s"<>]+$|^https://lnkd\.in/[^\s"<>]+$')


def feed_url():
    m = re.search(r'id="liveRoles"[^>]*data-src="([^"]+)"', PAGE.read_text(encoding='utf-8'))
    if not m:
        sys.exit('No data-src on #liveRoles in ' + str(PAGE))
    return html.unescape(m.group(1))


def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'rohansurana.com live-roles snapshot'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode('utf-8')
        except Exception as e:  # network blip or Google stall: wait and retry
            last = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f'fetch failed after 3 tries: {last}')


def to_date(s):
    s = (s or '').strip()
    m = re.match(r'^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$', s)
    if m:
        return datetime.date(int(m[3]), int(m[2]), int(m[1]))
    if re.match(r'^\d{5}$', s):
        return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(s))
    return None


def check(rows):
    """Raise ValueError if the feed looks wrong. Mirrors live-roles.js."""
    meta, data, free, mode = {}, [], [], 'meta'
    for r in rows:
        r = r + [''] * (9 - len(r))
        if r[0] == 'source':
            mode = 'rows'; continue
        if r[0] == 'free_source':
            mode = 'free'; continue
        if mode == 'meta':
            if r[0]:
                meta[r[0]] = r[1]
            continue
        if not (r[0] and r[2]):
            continue
        (data if mode == 'rows' else free).append(r)
    if mode == 'meta':
        raise ValueError('no "source" header row')
    try:
        c7 = int(meta.get('count_7d', ''))
    except ValueError:
        raise ValueError('count_7d missing')
    if c7 <= 0:
        raise ValueError('count_7d is 0')
    latest = to_date(meta.get('latest'))
    if not latest:
        raise ValueError('latest date missing')
    age = (datetime.date.today() - latest).days
    if age > 4:
        raise ValueError(f'newest role is {age} days old')
    if len(data) < 3:
        raise ValueError(f'only {len(data)} rows')
    for r in data:
        if LEAK.search(' '.join(r[2:6])):
            raise ValueError('a link/email/domain in a locked row')
    for r in free:
        if r[8].strip() and not FREE_LINK.match(r[8].strip()):
            raise ValueError('free pick link is not LinkedIn')
    return c7, latest, len(data), len(free)


def main():
    text = fetch(feed_url())
    rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if not (r and r[0] == 'checked')]   # hourly timestamp, unused by the page
    c7, latest, n, nf = check(rows)
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\n').writerows(rows)
    new = buf.getvalue()
    old = OUT.read_text(encoding='utf-8') if OUT.exists() else ''
    print(f'feed ok: count_7d={c7} latest={latest} rows={n} free={nf}')
    if new == old:
        print('no change')
        return
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(new, encoding='utf-8', newline='\n')
    print('updated', OUT.relative_to(ROOT))


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print('KEPT OLD FILE:', e, file=sys.stderr)
        sys.exit(1)
