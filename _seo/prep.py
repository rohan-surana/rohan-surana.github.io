"""Nightly (since 2026-12-23): python _seo/prep.py --fetch reads the published "Archive" tab of the Website Teaser
(Public) sheet (config.archive_csv). That tab's formula only fills in the startup for rows 30+ days old (45 until 2026-12-30)
(config.archive_lag_days) and never carries links. Rows newer than the cutoff feed the stats only.
On a failed fetch the old data.json stays and _seo/fails_archive.txt counts the nights; the workflow
fails (GitHub emails the owner) after 2 in a row.

Old monthly path, still works: turn raw Access-sheet pulls (Sheets API JSON) into _seo/data.json.
Usage: python _seo/prep.py posts_AC.json posts_FH.json jobs_AC.json jobs_EG.json
posts_AC = Posts!A3:C (header row first), posts_FH = Posts!F4:H, jobs_AC = Jobs!A1:C, jobs_EG = Jobs!E4:G.
Company names are kept only for rows on or before the cutoff in config.json. Newer rows keep role,
experience band, city, source, parsed pay and month only, with no title or exact date (used for stats)."""
import csv, io, json, re, sys, time, datetime, pathlib, urllib.request
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from common import lpa, exp_band, city
cfg = json.load(open(HERE / 'config.json', encoding='utf-8'))
cut = datetime.date.fromisoformat(cfg['cutoff'])
EXC = re.compile(cfg['exclude'], re.I) if cfg.get('exclude') else None
JUNK = re.compile(r'^not specified|not an open req|not a specific opening', re.I)
INTERN = re.compile(cfg['intern'], re.I)
FAMS = [(f['slug'], re.compile(f['pattern'], re.I)) for f in cfg['families']]

# links and emails only: company names like "Branly.ai" are fine
LEAK = re.compile(r'(https?://|www\.|linkedin\.com|lnkd\.in|[\w.+-]+@[\w-]+\.[a-z]{2,})', re.I)

def load(p): return json.load(open(p, encoding='utf-8'))['values']
def norm(s): return (s or '').replace('\u2019', "'").replace('\u2018', "'").strip()

def rows_from(A, B, src):
    hi = next(i for i, r in enumerate(A) if 'Date Posted' in r)
    A = A[hi + 1:]
    for i, r in enumerate(A):
        if len(r) < 3 or not re.match(r'\d\d-\d\d-\d{4}$', r[0].strip()):
            continue
        e = (B[i] if i < len(B) else []) + ['', '', '']
        d = datetime.datetime.strptime(r[0].strip(), '%d-%m-%Y').date()
        # one post can list several roles: "Role A; Role B" with matching "; " parts in exp/pay/location
        yield from split(d, r[1], r[2], e[0], e[1], e[2], src)

def split(d, co, role, exp, pay, loc, src, brand=0):
    """One post can list several roles: "Role A; Role B" with matching "; " parts in exp/pay/location."""
    roles = [x for x in (norm(x) for x in str(role).split(';')) if x]
    for k, t in enumerate(roles):
        def part(v):
            bits = [norm(x) for x in str(v or '').split(';')]
            return bits[k] if len(bits) == len(roles) else (bits[0] if len(bits) == 1 else '')
        yield dict(d=d, co=norm(co), role=t, exp=part(exp), pay=part(pay), loc=part(loc), src=src, brand=brand)

def rows_from_csv(txt):
    rd = list(csv.reader(io.StringIO(txt)))
    assert rd and rd[0][:7] == ['date', 'startup', 'role', 'experience', 'pay', 'location', 'source'], rd[:1]
    for r in rd[1:]:
        r += [''] * (8 - len(r))
        if not re.match(r'\d\d-\d\d-\d{4}$', r[0].strip()):
            continue
        d = datetime.datetime.strptime(r[0].strip(), '%d-%m-%Y').date()
        try: b = int(float(r[7] or 0))
        except ValueError: b = 0
        yield from split(d, r[1], r[2], r[3], r[4], r[5], r[6].strip(), b)

def fetch_csv(url):
    last = None
    for k in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'rohansurana.com seo archive'})
            return urllib.request.urlopen(req, timeout=90).read().decode('utf-8')
        except Exception as ex:
            last = ex; time.sleep(15 * (k + 1))
    raise RuntimeError(f'fetch failed after 3 tries: {last}')

def nightly():
    fails = HERE / 'fails_archive.txt'
    cut_n = datetime.date.today() - datetime.timedelta(days=int(cfg.get('archive_lag_days', 45)))
    try:
        rows = list(rows_from_csv(fetch_csv(cfg['archive_csv'])))
        assert len(rows) > 3000, f'only {len(rows)} rows'
        # a company name on a row newer than the cutoff means the sheet formula changed: never publish it
        early = [r for r in rows if r['co'] and r['d'] > cut_n + datetime.timedelta(days=1)]
        assert not early, f'{len(early)} rows newer than the cutoff carry a company'
    except Exception as ex:
        n = int(fails.read_text() or 0) + 1 if fails.exists() else 1
        fails.write_text(str(n)); print(f'archive fetch failed ({n} night(s) running), keeping data.json:', ex)
        return
    fails.write_text('0')
    # The sheet doesn't go back as far as the old Excel-built archive (Jobs starts mid-Aug 2026), so rows older
    # than the sheet's oldest date per source are carried over from the current data.json, for good.
    try:
        prev = json.load(open(HERE / 'data.json', encoding='utf-8'))['rows']
    except Exception:
        prev = []
    for src in ('post', 'job'):
        first = min((r['d'] for r in rows if r['src'] == src), default=None)
        if first:
            rows += [dict(d=datetime.date.fromisoformat(r['d']), co=r['co'], role=r['role'], exp=r['exp'], pay=r['pay'],
                          loc=r['loc'], src=src, brand=r.get('b', 0)) for r in prev
                     if r['src'] == src and datetime.date.fromisoformat(r['d']) < first]
    process(rows, min(cut_n, max(r['d'] for r in rows if r['co']) if any(r['co'] for r in rows) else cut_n))

def main(pa, pf, ja, jg):
    process(list(rows_from(load(pa), load(pf), 'post')) + list(rows_from(load(ja), load(jg), 'job')), cut)

def process(rows, cut):
    out, recent = [], []
    for r in rows:
        if any(LEAK.search(r[k] or '') for k in ('co', 'role', 'exp', 'pay', 'loc')):
            continue  # never let a link or email through
        t = r['role']
        if not t or len(t) > 120 or (EXC and EXC.search(t + ' ' + r['exp'])) or JUNK.search(t):
            continue
        fam = next((s for s, p in FAMS if p.search(t)), None)
        if not fam:
            continue
        keep = r['d'] <= cut
        if keep and re.search(r'^(not specified|undisclosed|stealth|confidential)', r['co'], re.I):
            r['co'] = 'Stealth startup'
        if keep:
            row = dict(d=r['d'].isoformat(), co=r['co'], role=t, exp=r['exp'], pay=r['pay'],
                       loc=r['loc'], src=r['src'], fam=fam)
            if r.get('brand'): row['b'] = r['brand']
            if INTERN.search(t + ' ' + r['exp']):
                row['intern'] = 1  # listed on the page, kept out of pay/experience/report stats
            out.append(row)
        elif INTERN.search(t + ' ' + r['exp']):
            continue  # newer intern rows feed nothing (stats only)
        else:
            # after the cutoff: no title, company, link or date, only what the stats need
            recent.append([fam, city(r['loc']), exp_band(r['exp']), r['src'], lpa(r['pay']), r['d'].strftime('%Y-%m')])
    out.sort(key=lambda x: x['d'], reverse=True)
    json.dump({'cutoff': cut.isoformat(), 'built': datetime.date.today().isoformat(), 'rows': out, 'recent': recent},
              open(HERE / 'data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print(len(out), 'archive rows;', len(recent), 'recent (stats only);', Counter(x['fam'] for x in out))

if __name__ == '__main__':
    nightly() if '--fetch' in sys.argv else main(*sys.argv[1:5])
