"""Shared parsers for the SEO pages: pay to LPA, experience band, city."""
import re

def lpa(pay):
    """Annual pay in lakh (INR) from free text, or None. Skips non-INR, hourly and stipend values."""
    p = (pay or '').lower().replace('â‚¹', '₹')
    if not re.search(r'\d', p) or re.search(r'\$|usd|sgd|aed|eur|gbp|/hour|per hour|hourly|stipend|equity only', p):
        return None
    p = p.replace(',', '')
    rng = r'(\d+(?:\.\d+)?)\s*(?:(?:-|–|—|to)\s*₹?\s*(\d+(?:\.\d+)?))?'
    def mid(m): 
        a = float(m.group(1)); b = float(m.group(2)) if m.group(2) else a
        return (a + b) / 2
    m = re.search(rng + r'\s*(?:lpa|lakhs?|l\b|lac)', p)
    if m:
        v = mid(m)
        if v >= 100000: v /= 100000
        if 'month' in p[m.end():m.end() + 20]: v *= 12
    elif re.search(r'month|/mo\b|\bpm\b|monthly', p):
        m = re.search(r'₹?\s*' + rng, p)
        v = mid(m) * 12 / 100000 if m else None
    elif re.search(r'\bcr\b|crore', p):
        m = re.search(rng, p); v = mid(m) * 100 if m else None
    else:
        m = re.search(r'₹?\s*' + rng, p)
        v = mid(m) / 100000 if m and float(m.group(1)) >= 100000 else None
    return round(v, 1) if v and 1.5 <= v <= 150 else None

def exp_band(exp):
    e = (exp or '').lower()
    if re.search(r'fresher|graduat|entry', e): return '0-1'
    m = re.search(r'(\d+(?:\.\d+)?)', e)
    if not m: return None
    n = float(m.group(1))
    if n > 30: return None  # a year like 2022
    return '0-1' if n < 1 else '1-3' if n < 3 else '3-6' if n < 6 else '6+'

CITIES = [('Bengaluru', r'bengaluru|bangalore'), ('Delhi NCR', r'gurugram|gurgaon|noida|delhi|ncr|faridabad|ghaziabad'),
          ('Mumbai', r'mumbai|navi mumbai|thane'), ('Hyderabad', r'hyderabad'), ('Pune', r'\bpune\b'),
          ('Chennai', r'chennai'), ('Remote', r'remote')]

def city(loc):
    l = (loc or '').lower()
    if not l.strip(): return None
    for name, pat in CITIES:
        if re.search(pat, l): return name
    return 'Other'

def short_loc(loc):
    """'Bengaluru, Karnataka, India (On-site)' -> 'Bengaluru'."""
    s = (loc or '').strip()
    if not s: return ''
    mode = re.search(r'\b(Remote|Hybrid)\b', s, re.I)
    bare = re.sub(r'\s*\(.*?\)\s*|,\s*(On-site|Hybrid|Remote)\s*$', '', s).strip()
    if re.search(r',\s*India\s*$', bare, re.I): bare = bare.split(',')[0].strip()
    if bare.lower() in ('india', ''): bare = 'India'
    if bare == 'India' and mode: return mode.group(1).title()
    if mode and mode.group(1).lower() not in bare.lower(): bare += ' (' + mode.group(1).title() + ')'
    return bare
