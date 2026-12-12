"""Monthly: turn raw Access-sheet pulls (Sheets API JSON) into _seo/data.json.
Usage: python _seo/prep.py posts_AC.json posts_FH.json jobs_AC.json jobs_EG.json
posts_AC = Posts!A3:C (header row first), posts_FH = Posts!F4:H, jobs_AC = Jobs!A1:C, jobs_EG = Jobs!E4:G.
Company names are kept only for rows on or before the cutoff in config.json. Newer rows keep role,
experience band, city, source, parsed pay and month only, with no title or exact date (used for stats)."""
import json, re, sys, datetime, pathlib
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from common import lpa, exp_band, city
cfg = json.load(open(HERE / 'config.json', encoding='utf-8'))
cut = datetime.date.fromisoformat(cfg['cutoff'])
EXC = re.compile(cfg['exclude'], re.I) if cfg.get('exclude') else None
JUNK = re.compile(r'^not specified|not an open req|not a specific opening', re.I)
INTERN = re.compile(cfg['intern'], re.I)
FAMS = [(f['slug'], re.compile(f['pattern'], re.I)) for f in cfg['families']]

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
        roles = [x for x in (norm(x) for x in str(r[2]).split(';')) if x]
        for k, t in enumerate(roles):
            def part(v):
                bits = [norm(x) for x in str(v or '').split(';')]
                return bits[k] if len(bits) == len(roles) else (bits[0] if len(bits) == 1 else '')
            yield dict(d=d, co=norm(r[1]), role=t, exp=part(e[0]), pay=part(e[1]), loc=part(e[2]), src=src)

def main(pa, pf, ja, jg):
    out, recent = [], []
    for r in list(rows_from(load(pa), load(pf), 'post')) + list(rows_from(load(ja), load(jg), 'job')):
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
            if INTERN.search(t + ' ' + r['exp']):
                row['intern'] = 1  # listed on the page, kept out of pay/experience/report stats
            out.append(row)
        elif INTERN.search(t + ' ' + r['exp']):
            continue  # newer intern rows feed nothing (stats only)
        else:
            # after the cutoff: no title, company, link or date, only what the stats need
            recent.append([fam, city(r['loc']), exp_band(r['exp']), r['src'], lpa(r['pay']), r['d'].strftime('%Y-%m')])
    out.sort(key=lambda x: x['d'], reverse=True)
    json.dump({'cutoff': cfg['cutoff'], 'built': datetime.date.today().isoformat(), 'rows': out, 'recent': recent},
              open(HERE / 'data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print(len(out), 'archive rows;', len(recent), 'recent (stats only);', Counter(x['fam'] for x in out))

if __name__ == '__main__':
    main(*sys.argv[1:5])
