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
EXC = re.compile(cfg['exclude'], re.I)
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
        yield dict(d=datetime.datetime.strptime(r[0].strip(), '%d-%m-%Y').date(), co=norm(r[1]), role=norm(r[2]),
                   exp=norm(e[0]), pay=norm(e[1]), loc=norm(e[2]), src=src)

def main(pa, pf, ja, jg):
    out, recent = [], []
    for r in list(rows_from(load(pa), load(pf), 'post')) + list(rows_from(load(ja), load(jg), 'job')):
        t = r['role']
        if not t or ';' in t or ';' in r['exp'] or len(t) > 70 or EXC.search(t + ' ' + r['exp']):
            continue
        fam = next((s for s, p in FAMS if p.search(t)), None)
        if not fam:
            continue
        keep = r['d'] <= cut
        if keep and re.search(r'^(not specified|undisclosed|stealth|confidential)', r['co'], re.I):
            r['co'] = 'Stealth startup'
        if keep:
            out.append(dict(d=r['d'].isoformat(), co=r['co'], role=t, exp=r['exp'], pay=r['pay'],
                            loc=r['loc'], src=r['src'], fam=fam))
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
