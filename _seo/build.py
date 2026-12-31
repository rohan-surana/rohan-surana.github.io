"""Builds the SEO role pages and guides as static HTML.

python _seo/build.py            uses _seo/live.csv as is
python _seo/build.py --fetch    first refreshes _seo/live.csv from config.live_csv (the published SEO tab)

Inputs:  _seo/config.json, _seo/data.json (monthly, from prep.py), _seo/live.csv (nightly)
Outputs: jobs/index.html, jobs/<slug>.html, guides/<slug>.html, and the /jobs + /guides entries in sitemap.xml.

Rules: company names only appear for rows on or before the cutoff. Live rows never carry a company or link.
"""
import csv, datetime, html, io, json, pathlib, re, statistics, sys, urllib.request
from collections import Counter

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from common import lpa, exp_band, city, short_loc

CFG = json.load(open(HERE / 'config.json', encoding='utf-8'))
DATA = json.load(open(HERE / 'data.json', encoding='utf-8'))
CUT = datetime.date.fromisoformat(DATA['cutoff'])
TODAY = datetime.date.today()
SITE = 'https://rohansurana.com'
TRACKER = '/services/startup-operator-roles-tracker'
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LEAK = re.compile(r'(https?://|www\.|linkedin\.com|lnkd\.in|[\w.+-]+@[\w-]+\.[a-z]{2,}|\b[\w-]+\.(com|in|io|co|ai|org|net|app)\b)', re.I)
e = html.escape
AGENCY = re.compile(r'consult|recruit|staffing|talent|jobgether|weekday|uplers|hirist|placement|manpower|hr services|community|joveo|\bllp\b|search partners|executive search|\bhired?\b|hire ?feed|friendlyhr|\bhr\b|globelance|flexiple|crewlia|joblet|remote ?team|\bjobs?\b', re.I)


def dm(d): return f'{d.day} {MON[d.month - 1]}'
def dmy(d): return f'{d.day} {MON[d.month - 1]} {d.year}'
def pct(a, b): return round(100 * a / b) if b else 0
def fmt(v): return f'{v:.1f}'.rstrip('0').rstrip('.')


# ---------------------------------------------------------------- live data (SEO tab)
def fetch_count():
    """30-day count of the whole sheet (teaser Public!B4), the same number the tracker page shows."""
    url = CFG.get('count_csv')
    if not url: return
    try:
        txt = urllib.request.urlopen(url, timeout=30).read().decode('utf-8')
        n = next(int(float(r[1])) for r in csv.reader(io.StringIO(txt)) if r and r[0] == 'count_30d')
        assert n > 0
        (HERE / 'count30.txt').write_text(str(n), encoding='utf-8')
        print('count30 refreshed', n)
    except Exception as ex:  # keep yesterday's number
        print('count fetch failed, keeping old number:', ex)


def all_count30(live):
    p = HERE / 'count30.txt'
    try: return int(p.read_text(encoding='utf-8').strip())
    except Exception: return sum(live.get(s, {}).get('month', 0) for s in ORDER)


def fetch_live():
    url = CFG.get('live_csv')
    if not url:
        print('live_csv not set, keeping _seo/live.csv'); return
    try:
        txt = urllib.request.urlopen(url, timeout=30).read().decode('utf-8')
        rows = list(csv.reader(io.StringIO(txt)))
        assert rows and rows[0][:2] == ['family', 'kind'] and len(rows) > 6
        (HERE / 'live.csv').write_text(txt, encoding='utf-8')
        print('live.csv refreshed', len(rows), 'rows')
        (HERE / 'fails_live.txt').write_text('0')
    except Exception as ex:  # keep yesterday's file; the stale check below hides old rows
        f = HERE / 'fails_live.txt'; n = int(f.read_text() or 0) + 1 if f.exists() else 1
        f.write_text(str(n)); print(f'live fetch failed ({n} night(s) running), keeping old file:', ex)


def load_live():
    out = {}
    p = HERE / 'live.csv'
    if not p.exists(): return out
    for r in list(csv.reader(open(p, encoding='utf-8')))[1:]:
        r += [''] * (8 - len(r))
        f = out.setdefault(r[0], {'week': 0, 'month': 0, 'rows': []})
        if r[1] == 'count7': f['week'] = int(float(r[2] or 0))
        elif r[1] == 'count30': f['month'] = int(float(r[2] or 0))
        elif r[1] == 'row':
            try: d = datetime.datetime.strptime(r[2].strip(), '%d-%m-%Y').date()
            except ValueError: continue
            r += [''] * (9 - len(r))
            shown = [r[3], r[4], r[5], r[6]]
            if any(LEAK.search(x or '') for x in shown): continue  # never let a link or email through
            f['rows'].append(dict(d=d, role=r[3].strip(), exp=r[4].strip(), pay=r[5].strip(), loc=r[6].strip(), src=r[7].strip(), brand=int(float(r[8] or 0))))
    for f in out.values():
        newest = max((x['d'] for x in f['rows']), default=None)
        f['newest'] = newest
        if not newest or (TODAY - newest).days > 3: f['rows'] = []  # stale feed: show counts only
    return out


# ---------------------------------------------------------------- stats
ARCH = [dict(r, d=datetime.date.fromisoformat(r['d']), brand=r.get('b', 0)) for r in DATA['rows']]
STAT = [r for r in ARCH if not r.get('intern')]  # interns: listed, but not in stats
RECENT = DATA['recent']  # [fam, city, band, src, lpa, yyyy-mm]


def fam_rows(slug):
    """(city, band, src, lpa) for every tracked row of a role type, archive + recent."""
    a = [(city(r['loc']), exp_band(r['exp']), r['src'], lpa(r['pay'])) for r in STAT if r['fam'] == slug]
    b = [tuple(x[1:5]) for x in RECENT if x[0] == slug]
    return a + b


def pay_stats(vals):
    v = sorted(x for x in vals if x)
    if len(v) < 8: return None
    q = statistics.quantiles(v, n=4)
    return dict(n=len(v), med=statistics.median(v), p25=q[0], p75=q[2])


def min_years(exp):
    m = re.search(r'(\d+(?:\.\d+)?)', exp or '')
    return float(m.group(1)) if m and float(m.group(1)) <= 30 else None


def stats(slug):
    rows = fam_rows(slug)
    n = len(rows)
    cities = Counter(c for c, *_ in rows if c)
    ncity = sum(cities.values())
    bands = Counter(b for _, b, *_ in rows if b)
    nband = sum(bands.values())
    src = Counter(s for _, _, s, _ in rows)
    paid = [p for *_, p in rows]
    named = Counter(r['co'] for r in STAT if r['fam'] == slug and r['co'] and r['co'] != 'Stealth startup' and not AGENCY.search(r['co']))
    yrs = [y for y in (min_years(r['exp']) for r in STAT if r['fam'] == slug) if y is not None]
    first = min((r['d'] for r in ARCH), default=CUT)
    return dict(n=n, cities=cities.most_common(6), ncity=ncity, bands=bands, nband=nband,
                post_pct=pct(src['post'], n), pay=pay_stats(paid), pay_fill=pct(sum(1 for p in paid if p), n),
                top_cos=[c for c, k in named.most_common(12) if k >= 2][:10],
                med_years=statistics.median(yrs) if yrs else None, first=first,
                archive=sum(1 for r in ARCH if r['fam'] == slug))


# ---------------------------------------------------------------- page copy
FAM = {
    'founders-office': dict(
        scope="Founder's Office, Founder's Associate and EIR",
        name="Founder's Office", short="Founder's Office",
        h1="Founder's Office jobs in India",
        title="Founder's Office Jobs in India, Updated Daily",
        intro="Founder's Office, Founder's Associate, CEO's Office and EIR roles at Indian startups. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("Founder's Office or Chief of Staff: what's the difference?",
                 "Both work directly with the founder. Founder's Office roles usually ask for less experience (median minimum {fo_y} years in my data) and cover whatever the founder needs that quarter. Chief of Staff roles ask for more (median minimum {cos_y} years) and usually own the operating rhythm: goals, reviews, hiring plans. <a href=\"/jobs/chief-of-staff\">See Chief of Staff roles</a>.")),
    'chief-of-staff': dict(
        scope="Chief of Staff",
        name="Chief of Staff", short="Chief of Staff",
        h1="Chief of Staff jobs at Indian startups",
        title="Chief of Staff Jobs in India (Startups), Updated Daily",
        intro="Chief of Staff roles at Indian startups, most of them reporting to the founder or CEO. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("Chief of Staff or Founder's Office: what's the difference?",
                 "Chief of Staff roles ask for more experience (median minimum {cos_y} years in my data, against {fo_y} for Founder's Office) and usually own the operating rhythm: goals, reviews, hiring plans. Founder's Office roles are earlier-career and cover whatever the founder needs that quarter. <a href=\"/jobs/founders-office\">See Founder's Office roles</a>.")),
    'program-manager': dict(
        scope="Program Manager",
        name="Program Manager", short="Program Manager",
        h1="Program Manager jobs at Indian startups",
        title="Program Manager Jobs at Startups in India, Updated Daily",
        intro="Program Manager roles at Indian startups across operations, supply, growth and tech. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("Are these technical program manager roles?",
                 "Some are. Most are business program roles: running a launch, a city, a supply line or a cross-team project. Titles with 'Technical' or 'TPM' usually want an engineering background.")),
    'strategy-bizops': dict(
        scope="Strategy and BizOps",
        name="Strategy & BizOps", short="Strategy",
        h1="Strategy and BizOps jobs at Indian startups",
        title="Strategy & Business Operations Jobs in India, Updated Daily",
        intro="Strategy, Strategy & Operations and Business Operations roles at Indian startups. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("What's the difference between Strategy and BizOps roles?",
                 "Strategy roles decide what to do next: new markets, pricing, new products, fundraising material. BizOps roles run the numbers and processes that carry the plan out. Many startups combine both into one Strategy & Operations role.")),
    'growth-marketing': dict(
        scope="Growth, GTM and marketing",
        name="Growth & Marketing", short="Growth",
        h1="Growth and marketing jobs at Indian startups",
        title="Startup Growth & Marketing Jobs in India, Updated Daily",
        intro="Growth, growth marketing, GTM and marketing roles at Indian startups. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("Are GTM roles included?",
                 "Yes. Go-to-market (GTM) roles are on this page with growth and marketing roles. Up to {cut} I tracked {gtm} GTM roles.")),
    'category-manager': dict(
        scope="Category Manager",
        name="Category Manager", short="Category Manager",
        h1="Category Manager jobs at Indian startups",
        title="Category Manager Jobs at Startups in India, Updated Daily",
        intro="Category Manager and category lead roles at Indian startups, mostly quick commerce, e-commerce and D2C brands. I add new ones every day from founder posts on LinkedIn and from LinkedIn Jobs.",
        extra_q=("What does a Category Manager do at a startup?",
                 "They own one product category end to end: which brands and products to list, pricing, discounts, stock and margin. Most openings are at quick commerce, e-commerce and D2C companies.")),
}
ORDER = ['founders-office', 'chief-of-staff', 'program-manager', 'strategy-bizops', 'growth-marketing', 'category-manager']
GUIDES = [('founders-office-salary-india', "Founder's Office salary in India"),
          ('what-is-a-founders-office-role', "What is a Founder's Office role?")]
REPORT = '/reports/startup-operator-hiring-india'
PAYCSV = '/reports/startup-operator-pay-data-2026.csv'
BAND_LABEL = {'0-1': 'Under 1 year (freshers)', '1-3': '1 to 3 years', '3-6': '3 to 6 years', '6+': '6+ years'}


# ---------------------------------------------------------------- shared markup
def head(title, desc, path, extra_ld=''):
    url = SITE + path
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<script>(function(){{try{{var t=localStorage.getItem('theme');if(!t){{t=window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';}}document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
<meta charset="utf-8"/>
<meta content="width=device-width, initial-scale=1.0" name="viewport"/>
<title>{e(title)}</title>
<meta content="{e(desc)}" name="description"/>
<link href="{url}" rel="canonical"/>
<link href="/favicon.png" rel="icon" type="image/png"/>
<link href="/apple-touch-icon.png" rel="apple-touch-icon"/>
<meta content="{e(title)}" property="og:title"/>
<meta content="{e(desc)}" property="og:description"/>
<meta content="website" property="og:type"/>
<meta content="{url}" property="og:url"/>
<meta content="{SITE}/og/startup-operator-roles-tracker.jpg" property="og:image"/>
<meta content="summary_large_image" name="twitter:card"/>
<link href="https://fonts.googleapis.com" rel="preconnect"/>
<link crossorigin="" href="https://fonts.gstatic.com" rel="preconnect"/>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&amp;family=Fraunces:opsz,wght,SOFT@9..144,400..700,35&amp;display=swap" rel="stylesheet"/>
<link href="/style.css?v=23" rel="stylesheet"/>
<link href="/jobs/jobs.css?v=10" rel="stylesheet"/>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-7K3B4VB7D1"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-7K3B4VB7D1');</script>
{extra_ld}</head>
<body>
<nav>
<div class="nav-left"><a class="nav-name" href="/">Rohan Surana</a></div>
<ul class="nav-links"><li><a href="/jobs/">Jobs by role</a></li><li><a href="{TRACKER}">Roles Tracker</a></li><li><a href="/services/">Services</a></li><li><a href="/#contact">Contact</a></li></ul>
<div class="nav-right"><button aria-label="Toggle dark mode" class="theme-toggle" id="themeToggle" title="Toggle dark mode"><svg class="icon-sun" fill="none" height="18" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24" width="18"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"></path></svg><svg class="icon-moon" fill="none" height="18" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24" width="18"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg></button><a class="nav-cta" href="mailto:rohansurana.work@gmail.com">Email Me</a><button aria-label="Open menu" class="hamburger" id="hamburger">☰</button></div>
</nav><div class="mobile-menu" id="mobileMenu"><a href="/jobs/">Jobs by role</a><a href="{TRACKER}">Roles Tracker</a><a href="/services/">Services</a><a href="/#contact">Contact</a></div>
'''


def crumbs(items):
    """items: [(name, path or None)]"""
    parts = []
    for name, path in items:
        parts.append(f'<a href="{path}">{e(name)}</a>' if path else f'<span aria-current="page">{e(name)}</span>')
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, **({'item': SITE + p} if p else {})} for i, (n, p) in enumerate(items)]}
    return '<div class="crumbs" role="navigation" aria-label="Breadcrumb">' + ' <span aria-hidden="true">›</span> '.join(parts) + '</div>', ld


def ld_script(*objs):
    return ''.join(f'<script type="application/ld+json">{json.dumps(o, ensure_ascii=False)}</script>\n' for o in objs)


def cta_block(label='Unlock all roles', cta='hero', href=None):
    return f'''<div class="detail-cta jobs-cta">
<a class="btn-main" href="{href or TRACKER}" data-cta="{cta}">{e(label)} →</a>
<ul class="trust-row" aria-label="Payment terms"><li>Company names + apply links</li><li>No auto-debit</li><li>UPI or card</li></ul>
</div>
'''


# Pay boxes, testimonials and pay bar copied from the tracker page (2026-12-30, his call: pay on /jobs pages,
# no extra hop). The tracker page HTML is the source; rebuild after changing its plans or quotes.
def plans_block(cta='hero'):
    return f'''<div class="detail-cta hero-plans" id="plans">
<div class="hero-proof">
<div class="hero-stat detail-proof"><span class="hero-stat-label hero-stat-pre">Join</span><span class="hero-stat-num">330+</span><span class="hero-stat-label">paid buyers</span></div>
<p class="hero-quote">"I got 8 interviews using this. Naukri premium gave me 1."<span>Vansh, Founder's Office &middot; MSc, London Business School</span></p>
</div>
<div class="plan-grid plan-grid-mini">
<div class="plan-card plan-best plan-mini">
<p class="plan-badge">1 MONTH FREE</p>
<p class="plan-name">3 months</p>
<p class="plan-price">₹999 <s>₹1,497</s></p>
<p class="plan-per">₹333/month</p>
<p class="plan-per">Buy 2, get 1 free</p>
<div class="plan-actions"><button class="buy-btn" id="heroBuy" type="button" data-buy="quarterly">Get 3 months</button></div>
</div>
<div class="plan-card plan-mini">
<p class="plan-name">1 month</p>
<p class="plan-price">₹499</p>
<p class="plan-per">₹499/month</p>
<div class="plan-actions"><button class="buy-btn buy-btn-line" type="button" data-buy="monthly">Get 1 month</button></div>
</div>
</div>
<p class="buy-status" role="status" aria-live="polite"></p>
<ul class="trust-row" aria-label="Payment terms">
<li>No auto-debit</li>
<li>Access in 2 mins</li>
<li>UPI or card</li>
</ul>
<p class="jobs-more-link"><a href="{TRACKER}" data-cta="{cta}_details">What's in the tracker? See a sample →</a></p>
</div>
'''


PROOF_ROW = '''<div class="detail-section proof-section" style="border-top:none;padding-top:0;">
<div class="proof-row" tabindex="0" aria-label="What buyers say, scroll sideways">
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"… <strong>I also ended up getting an offer</strong> from one of these interviews. … I cannot thank Rohan enough and would honestly be willing to pay <strong>₹2,000/month</strong> for this sheet."</p>
<span>Vansh, Founder's Office | MSc, London Business School</span>
</div>
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"I got <strong>a lot of callbacks</strong> because I applied to the companies in the list as well as the reposts."</p>
<span>Shreya, Founder's Office</span>
</div>
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"The tracker helped me have all openings at one place and saved time in making applications. And <strong>also made me aware of openings that I didn't know of.</strong>"</p>
<span>Consultant, BCG | CA, MBA (IIM Ahmedabad)</span>
</div>
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"… It also helped me <strong>discover roles that I might not have found otherwise</strong> and apply to them faster."</p>
<span>Rachana | BTech, IIT Kharagpur</span>
</div>
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"I referred these to people I know and <strong>around 7-9 of them got placed</strong>. Cheers to the good work."</p>
<span>Lakshay, MBA</span>
</div>
<div class="proof-card">
<div class="proof-stars" aria-label="5 out of 5 stars">★★★★★</div>
<p class="proof-text">"This is the kind of resource that actually helps. The fact that it's <strong>built by someone who was job hunting himself</strong> makes it even more valuable."</p>
<span>Utkarsh, Finance &amp; Strategy</span>
</div>
</div>
</div>
'''

PAY_BAR = '''<div class="buy-bar two-plans" id="buyBar" data-show-early aria-hidden="true" inert>
<p class="buy-status" role="status" aria-live="polite"></p>
<div class="buy-bar-info">
<p class="buy-bar-price">₹333<span>/month with 3 months</span></p>
<p class="buy-bar-note">🔒 <span data-bar-count>2,000+</span> roles in 30 days &middot; UPI or card</p>
</div>
<button class="buy-btn" type="button" data-buy="quarterly"><span class="lbl-long">3 months &middot; ₹999</span><span class="lbl-short"><span>3 months</span><span class="lbl-sep"> &middot; </span><span>₹999</span></span></button>
<button class="buy-btn buy-btn-line" type="button" data-buy="monthly"><span class="lbl-long">1 month &middot; ₹499</span><span class="lbl-short"><span>1 month</span><span class="lbl-sep"> &middot; </span><span>₹499</span></span></button>
</div>
'''


QUOTES = {
    'vansh': ("I got 8 interviews using this. Naukri premium gave me 1.", "Vansh, Founder's Office | MSc, London Business School"),
    'shreya': ("I got a lot of callbacks because I applied to the companies in the list as well as the reposts.", "Shreya, Founder's Office"),
    'bcg': ("The tracker helped me have all openings at one place and saved time in making applications.", "Consultant, BCG | CA, MBA (IIM Ahmedabad)"),
    'rachana': ("… It also helped me discover roles that I might not have found otherwise and apply to them faster.", "Rachana | BTech, IIT Kharagpur"),
    'lakshay': ("I referred these to people I know and around 7-9 of them got placed.", "Lakshay, MBA"),
}
QUOTE_FOR = {'founders-office': 'vansh', 'chief-of-staff': 'lakshay', 'program-manager': 'bcg', 'strategy-bizops': 'bcg',
             'growth-marketing': 'shreya', 'category-manager': 'vansh'}


def proof(key='vansh'):
    q, who = QUOTES[key]
    return (f'<p class="jobs-proof"><span class="proof-stars" aria-label="5 out of 5 stars">★★★★★</span> "{e(q)}" '
            f'<span class="jobs-proof-who">{e(who)} &middot; one of 330+ buyers</span></p>\n')


SERVICES = {
    'audit': ("45-min live call &middot; ₹1,499", "Applying but not getting interviews?",
              "<strong>Why You're Not Getting Interview Calls</strong> I audit your resume, targeting and outreach. You leave with 3-4 fixes.",
              "/services/why-you-are-not-getting-interview-calls"),
    'resume': ("60-min live call &middot; ₹1,999", "Applying for Founder's Office roles?",
               "<strong>Founder's Office Resume Review</strong>: I rewrite your resume bullet by bullet, live. You leave with the finished resume.",
               "/services/founders-office-resume-review"),
}
SERVICE_FOR = {'founders-office': 'resume', 'chief-of-staff': 'audit', 'program-manager': 'audit', 'strategy-bizops': 'audit',
               'growth-marketing': 'audit', 'category-manager': 'audit'}


def service_card(key):
    eyebrow, title, text, href = SERVICES[key]
    return f'''<div class="detail-cross jobs-cross"><p class="cross-eyebrow">{eyebrow}</p><p class="cross-title">{title}</p><p class="cross-text">{text}</p>
<div class="svc-actions"><a class="btn-line" href="{href}">Full details →</a></div></div>
'''


def hire_card(name):
    return f'''<div class="detail-cross hire-card jobs-cross"><p class="cross-eyebrow">For founders &middot; free</p><p class="cross-title">Hiring for a {e(name)} role?</p>
<p class="cross-text">Post your role free. It goes to 330+ startup operators.</p>
<div class="svc-actions"><a class="btn-line" href="https://forms.gle/2dQi9kU3ARfjGweB8" target="_blank" rel="noopener">Post your role free ↗</a></div></div>
'''

def weekly(role='', title='<strong>Not ready to buy?</strong> Get 3 new roles free every morning.', fid='weeklyForm', name='weekly_5_roles', extra_cls=''):
    after = CFG.get('last_email_url') or ''
    return f'''<form class="weekly-form{extra_cls}" id="{fid}" data-form="{name}"{f' data-role="{role}"' if role else ''}{f' data-after-url="{e(after)}"' if after else ''} novalidate>
<p class="weekly-title">{title}</p>
<div class="weekly-row">
<label class="weekly-label" for="{fid}Email">Your email</label>
<input id="{fid}Email" name="email_address" type="email" inputmode="email" autocomplete="email" placeholder="you@gmail.com" required/>
<button class="weekly-btn" type="submit">Send me 3 roles</button>
</div>
<p class="weekly-note" data-weekly-note role="status" aria-live="polite">8 AM, direct links, one-click unsubscribe.</p>
</form>
'''


WEEKLY = weekly()


def foot(live, pay=False):
    n30 = all_count30(live)
    links = ''.join(f'<li><a href="/jobs/{s}">{e(FAM[s]["name"])} jobs</a></li>' for s in ORDER)
    glinks = ''.join(f'<li><a href="/guides/{s}">{e(n)}</a></li>' for s, n in GUIDES) + f'<li><a href="{REPORT}">Monthly hiring report</a></li>'
    return f'''<footer class="jobs-footer">
<div class="jobs-footer-cols">
<div><p class="jobs-footer-h">Browse roles</p><ul>{links}</ul></div>
<div><p class="jobs-footer-h">Guides</p><ul>{glinks}</ul></div>
</div>
<p>© {TODAY.year} Rohan Surana</p><ul class="footer-links"><li><a href="/terms">Terms</a></li><li><a href="/privacy">Privacy</a></li><li><a href="/refunds">Refunds</a></li><li><a href="/shipping">Shipping</a></li><li><a href="/contact">Contact</a></li></ul></footer>
{PAY_BAR.replace("2,000+", f"{n30:,}") + '<script src="/buy.js?v=3"></script>' if pay else f'<div class="buy-bar" id="buyBar" aria-hidden="true" inert><div class="buy-bar-info"><p class="buy-bar-price">{n30:,}<span> roles/month</span></p></div><a class="btn-main" href="{TRACKER}" data-cta="sticky_bar">Unlock all roles →</a></div>'}
<script src="/buy-bar.js?v=2"></script>
<script src="/weekly-signup.js?v=8"></script>
<script src="/jobs/jobs.js?v=9"></script>
<script src="/free-pick-box.js?v=9"></script>
<script src="/jobs/free-picks.js?v=9"></script>
</body></html>
'''


def faq_html(qs):
    items = ''.join(f'<details><summary>{e(q)}</summary><p>{a}</p></details>\n' for q, a in qs)
    ld = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': re.sub(r'<[^>]+>', '', a)}} for q, a in qs]}
    return f'<div class="detail-section" id="faq"><h2>Questions</h2><div class="faq">\n{items}</div></div>\n', ld


def bars(pairs, total):
    out = []
    for label, k in pairs:
        p = pct(k, total)
        out.append(f'<li><span class="bar-label">{e(label)}</span><span class="bar-track"><i style="width:{p}%"></i></span><span class="bar-val">{p}%</span></li>')
    return '<ul class="bar-list">' + ''.join(out) + '</ul>'


# ---------------------------------------------------------------- blurred rows (role pages, hub, guides)
def meta_m(r, tag='src'):
    """Phones hide the date column, so one line under the role carries the tag (brand wins over source) and the
    date, as on the tracker page strip (2026-12-30)."""
    pill = ('<span class="live-src live-src-brand">★ Well-known brand</span>' if r.get('brand', 0) >= 2
            else f'<span class="live-src">{e(r["src"])}</span>')
    return f'<span class="live-meta-m">{pill}<span class="live-when">{dm(r["d"])}</span></span>'


# same blurred placeholders as the tracker page strip (live-roles.js FAKE_CO), so every page looks alike (31 Dec)
FAKE_CO = ['Startupname Labs', 'Company Pvt Ltd', 'Brandname', 'Somestartup', 'Venture Co']


def lock_rows(rows, tag='src'):
    out = ''
    for i, r in enumerate(rows):
        brand = '<span class="live-src live-src-brand">★ Well-known brand</span>' if r.get('brand', 0) >= 2 else ''
        out += (f'<tr class="lock-row" data-date="{r["d"].isoformat()}"{f' data-fam="{r["fam"]}"' if r.get("fam") else ''} tabindex="0" aria-label="{e(r["role"])}: company name is in the paid sheet"><td class="live-date">{dm(r["d"])}</td>'
                f'<td class="live-co"><span class="live-blur" aria-hidden="true">{FAKE_CO[i % len(FAKE_CO)]}</span><span class="sr-only">Company name is in the paid sheet</span></td>'
                f'<td class="live-role"><span class="live-role-name">{e(r["role"])}</span>{brand}<span class="live-src{' live-pay' if tag == 'pay' else (' live-src-extra' if r.get('brand', 0) >= 2 else '')}">{e(r["pay"] + " LPA" if tag == "pay" and r["pay"] and "lpa" not in r["pay"].lower() else (r["pay"] if tag == "pay" else r["src"]))}</span>{meta_m(r, tag)}</td>'
                f'<td><span class="live-lock">🔒 <span class="live-blur" aria-hidden="true">lnkd.in/xxxx</span></span></td>'
                f'<td>{"" if r["src"] == "LinkedIn job" else '<span class="live-blur" aria-hidden="true">lnkd.in/xxxx</span>'}</td>'
                f'<td>{e(r["exp"]) or "–"}</td><td>{e(r["pay"]) or "–"}</td><td>{e(short_loc(r["loc"])) or "–"}</td></tr>')
    return out


def live_table(rows, tag='src'):
    rows_html = lock_rows(rows, tag)
    return (f'''<div class="live-scroll"><table class="live-table jobs-live-table">
<thead><tr><th class="live-date">Date posted</th><th class="live-co">Startup</th><th>Role</th><th>Job link</th><th>Apply link</th><th>Experience</th><th>Pay range</th><th>Location</th></tr></thead>
<tbody>{rows_html}</tbody></table></div><p class="swipe-note">Swipe to see all columns →</p>''' if rows_html else '')


def mini_live(rows, label, line, tag='src'):
    """Small 'newest roles' box for the hub and guides. Empty when the feed is stale."""
    table = live_table(rows, tag)
    if not table: return ''
    return f'''<section class="live-roles jobs-live jobs-live-mini" aria-label="{e(label)}">
<div class="live-head"><div>
<div class="live-tag"><i class="live-dot"></i>{e(label)}</div>
<div class="live-week">{line}</div>
</div><div class="live-upd">Updated {dmy(TODAY)}</div></div>
{table}
</section>
'''


METRO = re.compile(r'bengaluru|bangalore|mumbai|delhi|gurugram|gurgaon|noida|ncr|hyderabad|pune|chennai|remote', re.I)
SENIOR = re.compile(r'\b(director|vp|vice president|head)\b|chief (?!of staff)\w* ?officer', re.I)


def showcase_score(r, newest):
    """Same idea as the tracker page's shopfront ranking: brand, early-career, pay listed, metro, short title, fresh."""
    m = re.search(r'\d+', r['exp'] or '')
    yrs = int(m.group()) if m else None
    loc = (r['loc'] or '').strip()
    sc = 2 * r.get('brand', 0)
    sc += 2 if r['pay'] else 0
    sc += 2 if yrs is not None and yrs <= 4 else (-3 if yrs is not None and yrs >= 6 else 0)
    sc -= 3 if SENIOR.search(r['role']) else 0
    sc += 2 if METRO.search(loc) else (-2 if loc and loc not in ('-', '–') else 0)
    sc -= 3 if len(r['role']) > 60 else 0
    sc += 3 if r['d'] == newest else 0
    return sc


def newest_mix(live, n=5):
    """Best recent row from each role type (newest 2 dates), best first: the hub's shop window."""
    picks = []
    for f in ORDER:
        rows = live.get(f, {}).get('rows', [])
        if not rows: continue
        dates = sorted({r['d'] for r in rows}, reverse=True)[:2]
        pool = [r for r in rows if r['d'] in dates]
        best = max(pool, key=lambda r: (showcase_score(r, dates[0]), r['d']))
        picks.append((showcase_score(best, dates[0]), dict(best, fam=f)))
    return [r for _, r in sorted(picks, key=lambda x: (x[0], x[1]['d']), reverse=True)[:n]]


def newest_with_pay(live, n=3):
    rows = [r for f in ORDER for r in live.get(f, {}).get('rows', []) if r['pay']]
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r['d'], reverse=True):
        if r['role'] in seen: continue
        seen.add(r['role']); out.append(r)
    return out[:n]


# ---------------------------------------------------------------- role page
def role_page(slug, live, allstats):
    c = FAM[slug]
    s = allstats[slug]
    lv = live.get(slug, {'week': 0, 'month': 0, 'rows': [], 'newest': None})
    path = f'/jobs/{slug}'
    week, month = lv['week'], lv['month']
    desc = (f"{month:,} {c['name']} roles at Indian startups in the last 30 days. Live counts, pay data and "
            f"{s['archive']:,} past roles with company names, updated daily.")
    crumb_html, crumb_ld = crumbs([('Home', '/'), ('Jobs by role', '/jobs/'), (c['name'], None)])

    about = (f"Collected daily from founder posts and LinkedIn Jobs by <a href=\"/\">Rohan</a>. "
             f"330+ paid buyers.")

    # live block
    # one count everywhere: last 30 days (30 Dec); the second line only says how fresh it is
    newest = f'Newest posted {dm(lv["newest"])}' if lv.get('newest') and lv['rows'] else ''
    table = live_table(lv['rows'])
    live_html = f'''<section class="live-roles jobs-live" aria-label="Newest {e(c['name'])} roles from the paid sheet">
<div class="live-head"><div>
<div class="live-tag"><i class="live-dot"></i>Newest roles</div>
<div class="live-num">{month:,}<small>roles in the last 30 days</small></div>

</div><div class="live-upd">Updated {dmy(TODAY)}</div></div>
{table}
</section>
'''

    # data block
    p = s['pay']
    pay_html = (f'<p class="stat-big">{fmt(p["med"])} LPA</p><p class="stat-note">Median listed pay. Middle half: {fmt(p["p25"])} to {fmt(p["p75"])} LPA. From {p["n"]} roles that listed pay ({s["pay_fill"]}% of all).</p>'
                if p else f'<p class="stat-note">Too few roles listed pay to give a fair number ({s["pay_fill"]}% did).</p>')
    city_pairs = [(n, k) for n, k in s['cities'] if n != 'Other'][:5]
    band_pairs = [(BAND_LABEL[b], s['bands'][b]) for b in ['0-1', '1-3', '3-6', '6+'] if s['bands'][b]]
    cos = ', '.join(e(x) for x in s['top_cos'])
    data_html = f'''<div class="detail-section"><h2>What the data says</h2>
<p>Based on {s['n']:,} {e(c['name'])} roles I tracked between {dmy(s['first'])} and {dmy(TODAY)}.</p>
<div class="stat-grid">
<div class="stat-card"><p class="stat-h">Pay</p>{pay_html}</div>
<div class="stat-card"><p class="stat-h">Cities</p>{bars(city_pairs, s['ncity'])}<p class="stat-note">Share of roles that named a location.</p></div>
<div class="stat-card"><p class="stat-h">Experience asked</p>{bars(band_pairs, s['nband'])}<p class="stat-note">By the minimum years in the post. {pct(s['nband'], s['n'])}% of roles stated it.</p></div>
<div class="stat-card"><p class="stat-h">Where they're posted</p><p class="stat-big">{s['post_pct']}%</p><p class="stat-note">came from founder and recruiter posts on LinkedIn. The rest were on LinkedIn Jobs.</p></div>
</div>
{f'<p class="stat-cos"><strong>Companies that hired most often (up to {dm(CUT)}):</strong> {cos}.</p>' if cos else ''}
</div>
'''

    # sub-role section
    sub_html = ''
    if slug == 'founders-office':
        eir = [r for r in ARCH if r['fam'] == slug and re.search(CFG['sub'][slug]['eir'], r['role'], re.I)]
        ey = [y for y in (min_years(r['exp']) for r in eir) if y is not None]
        ep = pay_stats([lpa(r['pay']) for r in eir])
        facts = []
        if len(ey) >= 8:
            em, fm = statistics.median(ey), s['med_years']
            facts.append(f"they ask for the same experience as Founder's Office roles (median minimum {fmt(em)} years)" if abs(em - fm) < 0.5
                         else f"they ask for a median minimum of {fmt(em)} years, against {fmt(fm)} years for Founder's Office")
        if ep and p: facts.append(f"median listed pay is {fmt(ep['med'])} LPA, against {fmt(p['med'])} LPA for Founder's Office (only {ep['n']} EIR roles listed pay)")
        sub_html = f'''<div class="detail-section" id="eir"><h2>Entrepreneur in Residence (EIR) roles</h2>
<p>EIR roles are on this page too. An EIR usually builds or runs a new business line inside the startup. Up to {dmy(CUT)} I tracked {len(eir)} of them{(": " + "; ".join(facts)) if facts else ""}. They're in the table below.</p></div>
'''
    if slug == 'growth-marketing':
        gtm = [r for r in ARCH if r['fam'] == slug and re.search(CFG['sub'][slug]['gtm'], r['role'], re.I)]
        sub_html = f'''<div class="detail-section" id="gtm"><h2>GTM roles</h2>
<p>Go-to-market roles are on this page too: GTM leads, GTM strategy and GTM operations. Up to {dmy(CUT)} I tracked {len(gtm)} of them; they're in the table below.</p></div>
'''

    # archive
    arch = [r for r in ARCH if r['fam'] == slug][:CFG.get('archive_rows_per_page') or None]
    cities_in = Counter(city(r['loc']) for r in arch if city(r['loc']) and city(r['loc']) != 'Other')
    opts = ''.join(f'<option value="{e(n)}">{e(n)}</option>' for n, _ in cities_in.most_common(7))
    oldest = dmy(arch[-1]['d']) if arch else ''
    # best of the newest month in the archive, ranked like the hub and tracker page (2026-12-23)
    pool = [r for r in arch if not r.get('intern') and r['d'] > CUT - datetime.timedelta(days=30)
            and r['co'] and r['co'] != 'Stealth startup' and not AGENCY.search(r['co'])
            and not re.match(r'(multiple|various|several|confidential|undisclosed)\b|.*\bvia\b', r['co'], re.I)]
    best, seen = [], set()
    for r in sorted(pool, key=lambda r: (showcase_score(r, None), r['d']), reverse=True):
        k = re.sub(r'\s*\(.*', '', r['co']).strip().lower()  # one row per company
        if k in seen: continue
        seen.add(k); best.append(r)
        if len(best) == 10: break
    def arow(r):
        star = '<span class="live-src live-src-brand">★ Well-known brand</span>' if r.get('brand', 0) >= 2 else ''
        return (f'<tr data-city="{e(city(r["loc"]) or "")}"><td class="live-date">{dm(r["d"])}</td><td class="arch-co">{e(r["co"])}</td>'
                f'<td class="live-role"><span class="live-role-name">{e(r["role"])}</span><span class="live-src">{"Founder post" if r["src"] == "post" else "LinkedIn job"}</span>{star}</td>'
                f'<td>{e(r["exp"]) or "–"}</td><td>{e(r["pay"]) or "–"}</td><td>{e(short_loc(r["loc"])) or "–"}</td></tr>')
    arows = ''.join(arow(r) for r in arch)
    best_html = (f'''<h3 class="arch-best-h">Best {len(best)} from {dm(CUT - datetime.timedelta(days=29))} to {dm(CUT)}</h3>
<p class="arch-best-note">Ranked by well-known brand, listed pay, up to 4 years' experience and metro city.</p>
<div class="live-scroll"><table class="live-table arch-table arch-best">
<thead><tr><th class="live-date">Posted</th><th>Company</th><th>Role</th><th>Experience</th><th>Pay</th><th>Location</th></tr></thead>
<tbody>{''.join(arow(r) for r in best)}</tbody></table></div>
<h3 class="arch-best-h">All past roles</h3>
''' if len(best) >= 5 else '')
    arch_html = f'''<div class="detail-section" id="past-roles"><h2>Past {e(c['name'])} roles: who hired and what they asked for</h2>
<p>All {len(arch):,} roles from {oldest} to {dmy(CUT)}, with company names. Scroll the table or search it. They're at least 30 days old, so most are closed or deep in applicants. Use them to see who hires for this role, what they ask for and what they pay. New roles go into the <a href="{TRACKER}" data-cta="archive_intro">tracker</a> the day they're posted.</p>
{best_html}<div class="arch-filter" role="search">
<label class="sr-only" for="archQ">Search past roles</label><input id="archQ" type="search" placeholder="Search company or role" autocomplete="off"/>
<label class="sr-only" for="archCity">City</label><select id="archCity"><option value="">All cities</option>{opts}</select>
<span class="arch-count" id="archCount" aria-live="polite">{len(arch):,} roles</span>
</div>
<div class="arch-signup" id="archSignup" hidden>{weekly(slug, f"<strong>These are 30+ days old.</strong> Get 3 new roles free every morning.", 'archForm', 'archive_search')}</div>
<div class="live-scroll arch-wrap"><table class="live-table arch-table" id="archTable">
<thead><tr><th class="live-date">Posted</th><th>Company</th><th>Role</th><th>Experience</th><th>Pay</th><th>Location</th></tr></thead>
<tbody>{arows}</tbody></table></div>
<p class="swipe-note">Swipe to see all columns →</p>
</div>
'''

    # faq
    fo_y = allstats['founders-office']['med_years']; cos_y = allstats['chief-of-staff']['med_years']
    gtm_n = sum(1 for r in ARCH if r['fam'] == 'growth-marketing' and re.search(CFG['sub']['growth-marketing']['gtm'], r['role'], re.I))
    top2 = [n for n, _ in city_pairs[:2]]
    b13 = pct(s['bands']['1-3'], s['nband']); b36 = pct(s['bands']['3-6'], s['nband']); b01 = pct(s['bands']['0-1'], s['nband'])
    qs = [
        ("What do I get if I pay?",
         f"One Google Sheet with every new {c['name']} role, plus 50+ roles a day across all 6 role types. Each row has the company, job link, apply link, experience, pay and location, added by 9 PM every day. ₹499 for 1 month or ₹999 for 3 months, paid once, with no auto-debit. <a href=\"{TRACKER}\" data-cta=\"faq\">Unlock all roles →</a>"),
        (f"How many {c['name']} jobs are posted in India each week?",
         f"In the last 7 days I tracked {week} new {c['name']} roles, and {month} in the last 30 days." + ((f" Most are remote or in {[x for x in top2 if x != 'Remote'][0]}." if 'Remote' in top2 else f" Most are in {top2[0]} and {top2[1]}.") if len(top2) == 2 else '')),
        (f"How much experience do {c['name']} roles ask for?",
         f"Of the roles that state experience, {b13}% ask for 1 to 3 years and {b36}% for 3 to 6 years. {b01}% are open to freshers."),
        (f"What do {c['name']} roles pay in India?",
         (f"Median listed pay is {fmt(p['med'])} LPA, from {p['n']} roles that listed pay. The middle half sits between {fmt(p['p25'])} and {fmt(p['p75'])} LPA. Only {s['pay_fill']}% of posts list pay at all, so treat it as a range."
          if p else f"Only {s['pay_fill']}% of these posts list pay, too few for a fair median.")
         + (' <a href="/guides/founders-office-salary-india">Full salary breakdown</a>.' if slug in ('founders-office', 'chief-of-staff') else '')),
        ("Where do these roles come from?",
         f"{s['post_pct']}% come from founder and recruiter posts on LinkedIn, and the rest from LinkedIn Jobs. Many founder posts never reach a job board."),
        (c['extra_q'][0], c['extra_q'][1].format(fo_y=fmt(fo_y or 0), cos_y=fmt(cos_y or 0), cut=dmy(CUT), gtm=gtm_n)),
        ("Is this legit?",
         "330+ people have bought the sheet. Every row links to the original founder post or job page, and you apply directly, with no middleman. This page updates every night, including the past roles with company names."),
    ]
    faq, faq_ld = faq_html(qs)

    related = ''.join(f'<li><a href="/jobs/{o}">{e(FAM[o]["name"])} jobs</a> <span>{live.get(o, {}).get("month", 0):,} in the last 30 days</span></li>' for o in ORDER if o != slug)
    rel_html = f'''<div class="detail-section"><h2>Other roles</h2><ul class="role-links">{related}</ul>
<p style="margin-top:1rem;">Guides: <a href="/guides/founders-office-salary-india">Founder's Office salary in India</a> · <a href="/guides/what-is-a-founders-office-role">What is a Founder's Office role?</a></p></div>
'''

    page = (head(f"{c['title']} | Rohan Surana", desc, path, ld_script(crumb_ld, faq_ld))
            + f'<div class="detail-wrap jobs-page">\n{crumb_html}\n'
            + f'<p class="detail-tag">Updated daily &middot; {dmy(TODAY)}</p>\n<h1 class="detail-h1">{e(c["h1"])}</h1>\n'
            + f'<p class="jobs-about">{about}</p>\n'
            + live_html + plans_block('role_page') + PROOF_ROW + weekly(slug, f"<strong>Not ready to buy?</strong> Get 3 new roles free every morning.", 'weeklyForm', 'role_page')
            + data_html + sub_html + arch_html + faq + service_card(SERVICE_FOR[slug]) + hire_card(c['name']) + rel_html
            + '</div>\n' + foot(live, pay=True))
    return path, page


# ---------------------------------------------------------------- hub
def hub_page(live, allstats):
    path = '/jobs/'
    crumb_html, crumb_ld = crumbs([('Home', '/'), ('Jobs by role', None)])
    n30 = all_count30(live)  # same 30-day count as the tracker page and the sticky bar
    cards = ''.join(f'''<a class="role-card" href="/jobs/{s}"><p class="role-card-h">{e(FAM[s]['name'])}</p>
<p class="role-card-n">{live.get(s, {}).get('month', 0):,} <span>in the last 30 days</span></p>
<p class="role-card-meta">{allstats[s]['archive']:,} past roles to browse{f" · median pay {fmt(allstats[s]['pay']['med'])} LPA" if allstats[s]['pay'] else ''}</p></a>''' for s in ORDER)
    desc = f"{n30:,} Founder's Office, Chief of Staff, Strategy, Growth, Program and Category roles at Indian startups in the last 30 days. Browse by role, updated daily."
    page = (head("Startup Operator Jobs in India by Role | Rohan Surana", desc, path, ld_script(crumb_ld))
            + f'''<div class="detail-wrap jobs-page">
{crumb_html}
<p class="detail-tag">Updated daily &middot; {n30:,} roles in the last 30 days</p>
<h1 class="detail-h1">Startup operator jobs in India, by role</h1>
<p class="detail-sub">Founder's Office, Chief of Staff, Growth and Strategy roles at Indian startups, from founder posts that never reach a job board, and from LinkedIn Jobs. Added daily.</p>
{mini_live(newest_mix(live), 'Newest roles', 'A top pick from each role type')}{plans_block('hub')}{PROOF_ROW}
<div class="role-grid">{cards}</div>
<p class="jobs-about">I'm <a href="/">Rohan</a>. Every day I collect these roles from founder posts and LinkedIn Jobs into one Google Sheet that 330+ people have paid for.</p>
{WEEKLY}
<div class="detail-section"><h2>Guides &amp; reports</h2><ul class="role-links">{''.join(f'<li><a href="/guides/{s}">{e(n)}</a></li>' for s, n in GUIDES)}<li><a href="{REPORT}">Startup operator hiring in India: monthly report</a></li></ul></div>
</div>
''' + foot(live, pay=True))
    return path, page


# ---------------------------------------------------------------- guides
def pay_table(groups, first_col):
    body = ''
    for label, vals in groups:
        ps = pay_stats(vals)
        if not ps: continue
        body += f'<tr><td>{e(label)}</td><td><strong>{fmt(ps["med"])} LPA</strong></td><td>{fmt(ps["p25"])} to {fmt(ps["p75"])} LPA</td><td>{ps["n"]}</td></tr>'
    return f'''<div class="live-scroll"><table class="live-table guide-table"><thead><tr><th>{e(first_col)}</th><th>Median</th><th>Middle half</th><th>Roles</th></tr></thead><tbody>{body}</tbody></table></div>'''


def salary_guide(live, allstats):
    slug = 'founders-office-salary-india'; path = f'/guides/{slug}'
    fo = fam_rows('founders-office')
    s = allstats['founders-office']; p = s['pay']
    by_band = [(BAND_LABEL[b], [x[3] for x in fo if x[1] == b]) for b in ['0-1', '1-3', '3-6', '6+']]
    by_city = [(n, [x[3] for x in fo if x[0] == n]) for n in ['Bengaluru', 'Delhi NCR', 'Mumbai', 'Remote', 'Hyderabad', 'Pune']]
    by_role = [(FAM[o]['name'], [x[3] for x in fam_rows(o)]) for o in ORDER]
    crumb_html, crumb_ld = crumbs([('Home', '/'), ('Guides', None), ("Founder's Office salary", None)])
    title = f"Founder's Office Salary in India: Pay From {p['n']} Real Openings"
    desc = f"Median listed pay for Founder's Office roles in India is {fmt(p['med'])} LPA, from {p['n']} startup openings that listed pay. Split by experience, city and role."
    art = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'datePublished': '2026-12-11', 'dateModified': TODAY.isoformat(),
           'author': {'@type': 'Person', 'name': 'Rohan Surana', 'url': SITE}, 'mainEntityOfPage': SITE + path}
    page = (head(f"{title} | Rohan Surana", desc, path, ld_script(crumb_ld, art))
            + f'''<div class="detail-wrap jobs-page guide-page">
{crumb_html}
<p class="detail-tag">Data guide &middot; updated {dmy(TODAY)}</p>
<h1 class="detail-h1">Founder's Office salary in India</h1>
<p class="jobs-about">By <a href="/">Rohan Surana</a>, Founder\'s Office operator. I track these roles every day for the <a href="{TRACKER}">Startup Operator Roles Tracker</a>.</p>
<p class="detail-sub">Median listed pay for Founder's Office roles is <strong>{fmt(p['med'])} LPA</strong>. The middle half of roles pay {fmt(p['p25'])} to {fmt(p['p75'])} LPA. That's from {p['n']} Founder's Office openings at Indian startups that listed pay, out of {s['n']:,} I tracked between {dmy(s['first'])} and {dmy(TODAY)}.</p>
<div class="detail-section"><h2>By experience</h2>
<p>Grouped by the minimum years the post asked for.</p>
{pay_table(by_band, 'Experience asked')}</div>
{mini_live(newest_with_pay(live), 'Newest roles that list pay', 'The tracker shows pay on every role that lists it', 'pay')}{cta_block(cta='guide_mid', href='#plans')}
<div class="detail-section"><h2>By city</h2>
{pay_table(by_city, 'City')}</div>
<div class="detail-section"><h2>Founder's Office vs similar roles</h2>
<p>Same method, for the other startup operator roles I track.</p>
{pay_table(by_role, 'Role')}</div>
<div class="detail-section"><h2>How to read these numbers</h2><ul>
<li>Only {s['pay_fill']}% of Founder's Office posts list pay. Roles that hide pay could pay more or less, so read these as a range.</li>
<li>For a range like 8 to 12 LPA I use the midpoint, 10. Monthly pay is multiplied by 12. Stipends, internships and pay in other currencies are left out.</li>
<li>LPA is lakh per annum, as posted. Most posts don't split fixed and variable pay.</li>
<li>Roles from {dmy(s['first'])} to {dmy(TODAY)}, from founder posts on LinkedIn and from LinkedIn Jobs.</li>
</ul>
<p style="margin-top:1rem;"><a href="{PAYCSV}" download data-dl="pay_csv">Download the pay data (CSV)</a>: every role that listed pay, by role type, month, city and experience. No company names. Free to use with a link back to this page.</p></div>
{plans_block('salary_guide')}{PROOF_ROW}{weekly('founders-office', "<strong>Not ready to buy?</strong> Get 3 new roles free every morning.", 'weeklyForm', 'salary_guide')}{service_card('resume')}
<div class="detail-section"><h2>Browse the roles</h2><ul class="role-links">{''.join(f'<li><a href="/jobs/{o}">{e(FAM[o]["name"])} jobs</a> <span>{live.get(o, {}).get("month", 0):,} in the last 30 days</span></li>' for o in ORDER)}</ul>
<p style="margin-top:1rem;">Next: <a href="/guides/what-is-a-founders-office-role">What is a Founder's Office role?</a></p></div>
</div>
''' + foot(live, pay=True))
    return path, page


def what_is_guide(live, allstats):
    slug = 'what-is-a-founders-office-role'; path = f'/guides/{slug}'
    s = allstats['founders-office']
    fo = [r for r in STAT if r['fam'] == 'founders-office']
    kw = [('Growth', r'growth'), ('Strategy', r'strateg'), ('Operations', r'operations|\bops\b'), ('Business development / sales', r'business development|\bbd\b|sales'),
          ('Product', r'product'), ('Finance', r'finance|fp&a'), ('Marketing', r'marketing'), ('Partnerships', r'partnership')]
    tagged = [(n, sum(1 for r in fo if re.search(p, r['role'], re.I))) for n, p in kw]
    tagged = sorted([t for t in tagged if t[1]], key=lambda t: -t[1])
    n_tag = sum(1 for r in fo if any(re.search(p, r['role'], re.I) for _, p in kw))
    cmp_rows = ''
    for o, label in [('founders-office', "Founder's Office"), ('chief-of-staff', 'Chief of Staff')]:
        st = allstats[o]
        cmp_rows += f'<tr><td>{label}</td><td>{fmt(st["med_years"])} years</td><td>{fmt(st["pay"]["med"]) + " LPA" if st["pay"] else "–"}</td><td>{live.get(o, {}).get("month", 0):,}</td></tr>'
    eir = [r for r in fo if re.search(CFG['sub']['founders-office']['eir'], r['role'], re.I)]
    ey = [y for y in (min_years(r['exp']) for r in eir) if y is not None]
    eir_pay = pay_stats([lpa(r['pay']) for r in eir])
    cmp_rows += f'<tr><td>Entrepreneur in Residence</td><td>{fmt(statistics.median(ey)) + " years" if len(ey) >= 8 else "–"}</td><td>{fmt(eir_pay["med"]) + " LPA" if eir_pay else "–"}</td><td>in Founder&#39;s Office</td></tr>'
    city_pairs = [(n, k) for n, k in s['cities'] if n != 'Other'][:5]
    band_pairs = [(BAND_LABEL[b], s['bands'][b]) for b in ['0-1', '1-3', '3-6', '6+'] if s['bands'][b]]
    crumb_html, crumb_ld = crumbs([('Home', '/'), ('Guides', None), ("What is a Founder's Office role?", None)])
    title = "What Is a Founder's Office Role? Work, Pay and How to Get One"
    desc = f"What Founder's Office roles at Indian startups involve, what they ask for and pay, and how people get them. Based on {s['n']:,} roles tracked in 2026."
    art = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'datePublished': '2026-12-11', 'dateModified': TODAY.isoformat(),
           'author': {'@type': 'Person', 'name': 'Rohan Surana', 'url': SITE}, 'mainEntityOfPage': SITE + path}
    tag_list = ''.join(f'<li><strong>{e(n)}</strong>: {k} roles</li>' for n, k in tagged[:6])
    page = (head(f"{title} | Rohan Surana", desc, path, ld_script(crumb_ld, art))
            + f'''<div class="detail-wrap jobs-page guide-page">
{crumb_html}
<p class="detail-tag">Guide &middot; updated {dmy(TODAY)}</p>
<h1 class="detail-h1">What is a Founder's Office role?</h1>
<p class="jobs-about">By <a href="/">Rohan Surana</a>, Founder\'s Office operator. I track these roles every day for the <a href="{TRACKER}">Startup Operator Roles Tracker</a>.</p>
<p class="detail-sub">A Founder's Office role means working directly with a startup's founder on whatever matters most right now: launching a city, fixing a broken process, a pricing change, an investor update, a hiring push. The work changes as the company's problems change. This guide uses {s['n']:,} Founder's Office roles I tracked at Indian startups in 2026.</p>
<div class="detail-section"><h2>What the work looks like</h2>
<p>Most titles are just "Founder's Office" or "Founder's Office Associate". About {pct(n_tag, len(fo))}% name a focus area. The most common, up to {dmy(CUT)}:</p>
<ul>{tag_list}</ul>
<p style="margin-top:1rem;">So the role leans commercial. Expect growth, strategy and operations work far more often than product or finance.</p></div>
{mini_live(live.get('founders-office', {}).get('rows', [])[:3], "Hiring right now", f"{live.get('founders-office', {}).get('month', 0):,} Founder's Office roles in the last 30 days")}{cta_block(cta='guide_mid', href='#plans')}
<div class="detail-section"><h2>Who gets hired</h2>
<div class="stat-grid">
<div class="stat-card"><p class="stat-h">Experience asked</p>{bars(band_pairs, s['nband'])}<p class="stat-note">By the minimum years in the post.</p></div>
<div class="stat-card"><p class="stat-h">Cities</p>{bars(city_pairs, s['ncity'])}<p class="stat-note">Share of roles that named a location.</p></div>
</div></div>
<div class="detail-section"><h2>Founder's Office vs Chief of Staff vs EIR</h2>
<div class="live-scroll"><table class="live-table guide-table"><thead><tr><th>Role</th><th>Median minimum experience</th><th>Median listed pay</th><th>Roles, last 30 days</th></tr></thead><tbody>{cmp_rows}</tbody></table></div>
<ul style="margin-top:1rem;">
<li><strong>Founder's Office</strong>: earlier career, broad, works on the founder's top problems of the quarter.</li>
<li><strong>Chief of Staff</strong>: more senior, owns the operating rhythm (goals, reviews, hiring plans) and often manages people.</li>
<li><strong>Entrepreneur in Residence</strong>: builds or runs a new business line, close to a founder role inside the company.</li>
</ul></div>
<div class="detail-section"><h2>How to get one</h2><ol>
<li><strong>Watch founder posts, not only job boards.</strong> {s['post_pct']}% of these roles came from founder and recruiter posts on LinkedIn. Many never reach a job board.</li>
<li><strong>Apply in the first day or two.</strong> A role that's been up a week often has 500+ applicants. Founders read the early ones.</li>
<li><strong>Show what you'd work on.</strong> A short note on one problem you'd take on in your first month gets read more than a cover letter.</li>
<li><strong>Write your resume as outcomes.</strong> Numbers you moved, projects you owned end to end. My <a href="/services/founders-office-resume-review">Founder's Office resume review</a> does this bullet by bullet.</li>
</ol></div>
{plans_block('what_is_guide')}{PROOF_ROW}{weekly('founders-office', "<strong>Not ready to buy?</strong> Get 3 new roles free every morning.", 'weeklyForm', 'what_is_guide')}{service_card('resume')}
<div class="detail-section"><h2>Keep reading</h2><ul class="role-links">
<li><a href="/jobs/founders-office">Founder's Office jobs</a> <span>{live.get('founders-office', {}).get('month', 0):,} in the last 30 days</span></li>
<li><a href="/jobs/chief-of-staff">Chief of Staff jobs</a> <span>{live.get('chief-of-staff', {}).get('month', 0):,} in the last 30 days</span></li>
<li><a href="/guides/founders-office-salary-india">Founder's Office salary in India</a></li></ul></div>
</div>
''' + foot(live, pay=True))
    return path, page


# ---------------------------------------------------------------- monthly report + pay CSV
def month_rows():
    """(fam, yyyy-mm, city, band, src, lpa) for every tracked row."""
    a = [(r['fam'], r['d'].strftime('%Y-%m'), city(r['loc']), exp_band(r['exp']), r['src'], lpa(r['pay'])) for r in STAT]
    b = [(x[0], x[5], x[1], x[2], x[3], x[4]) for x in RECENT]
    return a + b


def mlabel(ym):
    y, m = ym.split('-'); return f"{['January','February','March','April','May','June','July','August','September','October','November','December'][int(m)-1]} {y}"


def prev_month(ym):
    y, m = map(int, ym.split('-')); y, m = (y - 1, 12) if m == 1 else (y, m - 1); return f'{y}-{m:02d}'


def pay_csv():
    rows = sorted((r for r in month_rows() if r[5]), key=lambda r: (r[1], r[0]))
    out = io.StringIO(); w = csv.writer(out, lineterminator='\n')
    w.writerow(['role_type', 'month', 'city', 'experience_band', 'source', 'pay_lpa'])
    for f, ym, c, b, src, v in rows:
        w.writerow([FAM[f]['name'], ym, c or '', b or '', 'founder post' if src == 'post' else 'linkedin job', v])
    return out.getvalue()


def report_page(live, allstats):
    path = REPORT
    rows = month_rows()
    cur = prev_month(TODAY.strftime('%Y-%m'))          # latest full month
    last = prev_month(cur)
    comp = CUT.strftime('%Y-%m') if (CUT + datetime.timedelta(days=1)).day == 1 else prev_month(CUT.strftime('%Y-%m'))  # newest month fully public
    by = Counter((f, ym) for f, ym, *_ in rows)
    tot = Counter(ym for _, ym, *_ in rows)
    months = sorted(m for m in tot if m >= CFG.get('report_from', '2026-08') and m <= cur)
    n_cur, n_last = tot[cur], tot[last]
    chg = lambda a, b: (f"+{pct(a - b, b)}%" if a >= b else f"−{pct(b - a, b)}%") if b else '–'
    trail = {cur, last, prev_month(last)}
    role_rows = ''.join(
        f'<tr><td><a href="/jobs/{f}">{e(FAM[f]["name"])}</a></td><td><strong>{by[(f, cur)]:,}</strong></td><td>{by[(f, last)]:,}</td><td>{chg(by[(f, cur)], by[(f, last)])}</td>'
        f'<td>{(fmt(ps["med"]) + " LPA") if (ps := pay_stats([v for ff, ym, *_, v in rows if ff == f and ym in trail])) else "–"}</td></tr>'
        for f in sorted(ORDER, key=lambda f: -by[(f, cur)]))
    peak = max(tot[m] for m in months)
    mbars = ''.join(f'<li><span class="bar-label">{mlabel(m)[:3]} {m[2:4]}</span><span class="bar-track"><i style="width:{round(100 * tot[m] / peak)}%"></i></span><span class="bar-val">{tot[m]:,}</span></li>' for m in months)
    cc = Counter(c for _, ym, c, *_ in rows if ym == cur and c and c != 'Other')
    city_pairs = cc.most_common(6)
    src_cur = Counter(src for _, ym, _, _, src, _ in rows if ym == cur)
    bands = Counter(b for _, ym, _, b, *_ in rows if ym == cur and b)
    band_pairs = [(BAND_LABEL[b], bands[b]) for b in ['0-1', '1-3', '3-6', '6+'] if bands[b]]
    named = Counter(r['co'] for r in STAT if r['d'].strftime('%Y-%m') == comp and r['co'] and r['co'] != 'Stealth startup' and not AGENCY.search(r['co']))
    top = [(c, k) for c, k in named.most_common(15) if k >= 2][:12]
    top_rows = ''.join(f'<tr><td>{i + 1}</td><td>{e(c)}</td><td>{k}</td></tr>' for i, (c, k) in enumerate(top))
    biggest = max(ORDER, key=lambda f: by[(f, cur)])
    title = f"Startup Operator Hiring in India: {mlabel(cur)} Report"
    desc = (f"{n_cur:,} Founder's Office, Chief of Staff, Strategy, Growth, Program and Category roles were posted at Indian startups in {mlabel(cur)} "
            f"({chg(n_cur, n_last)} on {mlabel(last).split()[0]}). Roles, cities, experience and pay, updated monthly.")
    crumb_html, crumb_ld = crumbs([('Home', '/'), ('Reports', None), ('Startup operator hiring in India', None)])
    art = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'datePublished': '2026-12-11', 'dateModified': TODAY.isoformat(),
           'author': {'@type': 'Person', 'name': 'Rohan Surana', 'url': SITE}, 'mainEntityOfPage': SITE + path}
    page = (head(f"{title} | Rohan Surana", desc, path, ld_script(crumb_ld, art))
            + f'''<div class="detail-wrap jobs-page guide-page">
{crumb_html}
<p class="detail-tag">Monthly report &middot; {mlabel(cur)}</p>
<h1 class="detail-h1">Startup operator hiring in India: {mlabel(cur)}</h1>
<p class="jobs-about">By <a href="/">Rohan Surana</a>. I track Founder's Office, Chief of Staff, Strategy, Growth, Program and Category roles every day for the <a href="{TRACKER}">Startup Operator Roles Tracker</a>. This page updates on the 1st of each month.</p>
<p class="detail-sub"><strong>{n_cur:,} roles</strong> were posted in {mlabel(cur)}, {chg(n_cur, n_last)} on {mlabel(last)} ({n_last:,}). {e(FAM[biggest]['name'])} had the most openings ({by[(biggest, cur)]:,}). {pct(src_cur['post'], n_cur)}% came from founder and recruiter posts on LinkedIn rather than job boards.</p>
<div class="detail-section"><h2>By role</h2>
<div class="live-scroll"><table class="live-table guide-table"><thead><tr><th>Role</th><th>{mlabel(cur)}</th><th>{mlabel(last)}</th><th>Change</th><th>Median listed pay (3 months)</th></tr></thead><tbody>{role_rows}</tbody></table></div>
<p class="stat-note">Pay uses the 3 months to {mlabel(cur)}, because few posts list pay.</p></div>
<p class="jobs-mid-line">Every one of these {n_cur:,} roles is in the tracker, with the company name and apply link.</p>{cta_block(cta='report_mid', href='#plans')}
<div class="detail-section"><h2>Roles per month</h2>{bars_raw(mbars)}
<p class="stat-note" style="margin-top:0.75rem;">From {mlabel(months[0])}. Earlier months had fewer sources, so they aren't comparable. On 20 Nov 2026 LinkedIn changed how its job search matches titles, which added some Strategy and Growth roles, so read month-on-month changes as rough.</p></div>
<div class="detail-section"><h2>Where and who, in {mlabel(cur)}</h2>
<div class="stat-grid">
<div class="stat-card"><p class="stat-h">Cities</p>{bars(city_pairs, sum(cc.values()))}<p class="stat-note">Share of roles that named a location.</p></div>
<div class="stat-card"><p class="stat-h">Experience asked</p>{bars(band_pairs, sum(bands.values()))}<p class="stat-note">By the minimum years in the post.</p></div>
</div></div>
<div class="detail-section"><h2>Most active hirers (company names shown one month behind)</h2>
<p>{mlabel(comp)}: the companies with the most operator openings (recruiting agencies left out). Company names go public once roles are a month old, so this list runs a month behind the rest of the report.</p>
<div class="live-scroll"><table class="live-table guide-table"><thead><tr><th>#</th><th>Company</th><th>Openings</th></tr></thead><tbody>{top_rows}</tbody></table></div></div>
<div class="detail-section"><h2>Use this data</h2><ul>
<li><a href="{PAYCSV}" download data-dl="pay_csv">Download the pay data (CSV)</a>: every role that listed pay since {mlabel(min(r[1] for r in rows if r[5]))}, by role type, month, city and experience. No company names.</li>
<li>Free to quote or share with a link to this page. Placement cells and communities are welcome to share the <a href="/jobs/">role pages</a> with students.</li>
<li>Counts cover roles at Indian startups and fast-growing companies. A post that lists several roles counts once per role. Internships are left out.</li>
</ul></div>
{weekly('report', "<strong>Get next month's report</strong> plus 3 new roles free every morning.", 'weeklyForm', 'report')}
{plans_block('report')}{PROOF_ROW}
<div class="detail-section"><h2>Browse the roles</h2><ul class="role-links">{''.join(f'<li><a href="/jobs/{o}">{e(FAM[o]["name"])} jobs</a> <span>{live.get(o, {}).get("month", 0):,} in the last 30 days</span></li>' for o in ORDER)}</ul></div>
</div>
''' + foot(live, pay=True))
    return path, page


def bars_raw(items):
    return '<ul class="bar-list bar-list-wide">' + items + '</ul>'


# ---------------------------------------------------------------- write
def write(path, page):
    out = ROOT / (path.strip('/') + ('/index.html' if path.endswith('/') else '.html'))
    out.parent.mkdir(parents=True, exist_ok=True)
    old = out.read_text(encoding='utf-8') if out.exists() else None
    if old != page:
        out.write_text(page, encoding='utf-8')
        print('wrote', out.relative_to(ROOT))


def sitemap(paths):
    sm = ROOT / 'sitemap.xml'
    txt = sm.read_text(encoding='utf-8')
    txt = re.sub(r'\s*<!-- seo:start -->.*?<!-- seo:end -->', '', txt, flags=re.S)
    block = '\n  <!-- seo:start -->' + ''.join(
        f'\n  <url>\n    <loc>{SITE}{p}</loc>\n    <lastmod>{TODAY.isoformat()}</lastmod>\n  </url>' for p in paths) + '\n  <!-- seo:end -->'
    txt = txt.replace('\n</urlset>', block + '\n</urlset>')
    sm.write_text(txt, encoding='utf-8')


def main():
    if '--fetch' in sys.argv: fetch_live(); fetch_count()
    live = load_live()
    allstats = {s: stats(s) for s in ORDER}
    pages = ([hub_page(live, allstats)] + [role_page(s, live, allstats) for s in ORDER]
             + [salary_guide(live, allstats), what_is_guide(live, allstats), report_page(live, allstats)])
    csvp = ROOT / PAYCSV.lstrip('/'); csvp.parent.mkdir(parents=True, exist_ok=True)
    new_csv = pay_csv()
    if not csvp.exists() or csvp.read_text(encoding='utf-8') != new_csv: csvp.write_text(new_csv, encoding='utf-8', newline='\n')
    for path, page in pages:
        write(path, page)
    # Role counts for the tracker page headline (?role=slug from the /jobs pages), 2026-12-23
    rc = {s: {'name': FAM[s]['name'], 'month': live.get(s, {}).get('month', 0)} for s in ORDER if live.get(s, {}).get('month', 0) > 0}
    rcp = ROOT / 'data' / 'role-counts.json'; rcp.parent.mkdir(parents=True, exist_ok=True)
    new_rc = json.dumps(rc, ensure_ascii=False, indent=1) + '\n'
    if not rcp.exists() or rcp.read_text(encoding='utf-8') != new_rc: rcp.write_text(new_rc, encoding='utf-8', newline='\n')
    sitemap([p for p, _ in pages])


if __name__ == '__main__':
    main()
