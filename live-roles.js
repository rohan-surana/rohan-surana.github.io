/* Live strip of the newest tracker rows (2026-12-08; free picks + brand tags 2026-12-09).
   Reads the "Website Teaser (Public)" sheet's live feed. Since 2026-12-16 it first reads this site's own
   hourly copy (/data/live-roles.csv, written by .github/workflows/live-roles.yml), which loads in ~0.1 s.
   If that copy is missing, broken, or its newest role is more than ~2 days old, it falls back to Google's
   published CSV (which randomly stalls 5-9 s), sending a second request after 2.5 s and taking whichever
   answers first. GA live_roles_shown has source=site|google; live_roles_failed has the reason.
   The main rows hold only safe fields
   (no company names, no links) and are shown blurred. The "free_source" block holds 2 deliberate
   free picks from the batch before the newest one, with startup name and LinkedIn link.
   The strip shows placeholder rows while loading. If no feed loads within 15 s, both look broken,
   or the newest role is more than 3 days old, the strip is hidden (also hidden when JavaScript is off,
   via <noscript>). If only the free picks look wrong, they are dropped and the rest still shows. */
(function(){
var box=document.getElementById('liveRoles');
if(!box) return;
var src=box.getAttribute('data-src');
/* The strip shows placeholder rows from first paint. On any failure it is hidden. */
var done=false;
function showFallback(){ if(done) return; done=true; box.hidden=true; }
var SITE_SRC=box.getAttribute('data-site-src')||'/data/live-roles.csv';
function ga(name,extra){ if(typeof window.gtag==='function') gtag('event',name,extra||{}); }
function fail(reason){ clearTimeout(timer); if(done) return; ga('live_roles_failed',{ reason:reason }); showFallback(); }
if(!window.fetch){ showFallback(); return; }
var TIMEOUT_MS=15000, timer=setTimeout(function(){ fail('timeout'); },TIMEOUT_MS), loadedFrom='';
var MAX_AGE_DAYS=3, MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

function parseCSV(t){
  var rows=[],row=[],f='',q=false;
  for(var i=0;i<t.length;i++){
    var c=t[i];
    if(q){ if(c==='"'){ if(t[i+1]==='"'){ f+='"'; i++; } else q=false; } else f+=c; }
    else if(c==='"') q=true;
    else if(c===','){ row.push(f); f=''; }
    else if(c==='\n'||c==='\r'){ if(c==='\r'&&t[i+1]==='\n') i++; row.push(f); rows.push(row); row=[]; f=''; }
    else f+=c;
  }
  if(f!==''||row.length){ row.push(f); rows.push(row); }
  return rows;
}
/* sheet dates arrive as 08-12-2026 or 08/12/2026 (day first) */
function toDate(s){
  s=String(s||'').trim();
  var m=s.match(/^(\d{1,2})[-\/](\d{1,2})[-\/](\d{4})$/);
  if(m) return new Date(+m[3],+m[2]-1,+m[1]);
  /* a raw Sheets date serial (days since 30 Dec 1899) if the formatting is ever lost */
  if(/^\d{5}$/.test(s)){ var d=new Date(1899,11,30); d.setDate(d.getDate()+(+s)); return d; }
  return null;
}
/* Safety net: the paid sheet's links and contacts must never reach this public strip. If any shown
   field looks like a URL, domain or email (e.g. a column shifted in the source sheet), hide the strip. */
var LEAK=/(https?:\/\/|www\.|linkedin\.com|lnkd\.in|[\w.+-]+@[\w-]+\.[a-z]{2,}|\b[\w-]+\.(com|in|io|co|ai|org|net|app)\b)/i;
function fmtDate(d){ return d.getDate()+' '+MONTHS[d.getMonth()]; }
function cleanExp(s){ return String(s||'').replace(/\s*\bof( experience)?\s*$/i,'').replace(/\byears?\b/i,'yrs').trim(); }
function cleanLoc(s){
  s=String(s||'').trim(); if(!s) return '';
  var parts=s.split(';').map(function(x){ return x.trim(); }).filter(Boolean);
  var seen={}; parts=parts.filter(function(x){ var k=x.toLowerCase(); if(seen[k]) return false; return seen[k]=true; });
  return parts.map(function(p){
    var mode=(p.match(/\((On-site|Hybrid|Remote)\)/i)||[])[1];
    var bare=p.replace(/\s*\(.*?\)\s*/g,'');
    /* 'Bengaluru, Karnataka, India' -> 'Bengaluru'; a list of cities ('Ahmedabad, Delhi NCR') stays whole */
    var city=/,\s*India\s*$/i.test(bare)?bare.split(',')[0].trim():bare.trim();
    return mode ? city+' ('+mode+')' : city;
  }).join(', ');
}
function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }
function blur(text){ var s=el('span','live-blur',text); s.setAttribute('aria-hidden','true'); return s; }

var FAKE_CO=['Startupname Labs','Company Pvt Ltd','Brandname','Somestartup','Venture Co'];
var FAKE_LINK='linkedin.com/feed/...';
var FREE_LINK=/^https:\/\/(www\.)?linkedin\.com\/[^\s"<>]+$|^https:\/\/lnkd\.in\/[^\s"<>]+$/;
function pill(cls,text){ return el('span','live-src '+cls,text); }
function fmtN(n){ return n.toLocaleString('en-IN'); }
/* Locked rows (and their blurred lock link) scroll to the hero price cards and flash them once */
function goPlans(d,how){
  var cards=document.querySelector('.hero-plans .plan-grid')||document.getElementById('heroBuy');
  if(!cards) return false;
  cards.scrollIntoView({ behavior:'smooth', block:'center' });
  cards.classList.remove('plans-flash'); void cards.offsetWidth; cards.classList.add('plans-flash');
  if(typeof window.gtag==='function') gtag('event','unlock_click',{ role:d.role, brand:d.brand>=2?'yes':'no', via:how });
  return true;
}
function lockLink(d){
  var a=el('a','live-lock','🔒 '); a.href='#heroBuy';
  a.setAttribute('aria-label','Unlock names and links');
  a.appendChild(blur('lnkd.in/xxxx'));   /* short: as wide as the old Unlock button */
  a.addEventListener('click',function(e){ if(goPlans(d,'lock')) e.preventDefault(); });
  return a;
}
/* a click anywhere on a row works like its link, except on a link itself */
function rowClick(tr,fn){ tr.addEventListener('click',function(e){ if(!e.target.closest('a')) fn(); }); }
/* Phones hide the pills and show one grey line under the role: "type · when" (the date column is hidden there) */
var PHONE=window.matchMedia?window.matchMedia('(max-width: 600px)'):{ matches:false };
var TAP=PHONE.matches||(window.matchMedia&&window.matchMedia('(hover: none)').matches)?'tap':'click';
function when(d){
  if(!d) return null;
  var t=new Date(); t.setHours(0,0,0,0);
  var x=new Date(d.getTime()); x.setHours(0,0,0,0);
  var n=Math.round((t-x)/864e5);
  return fmtDate(d); /* plain dates everywhere (his call, 30 Dec): matches labels, email and the sheet */
}
/* free-pick titles sometimes carry a bracketed team tag with the company name ("Assistant Manager - Growth (noon OUT)"): drop that bracket (30 Dec) */
function cleanTitle(t,co){ t=String(t||''); co=String(co||'').trim(); if(!co) return t; var esc=co.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'); return t.replace(new RegExp('\\s*\\([^)]*\\b'+esc+'\\b[^)]*\\)','i'),'').trim()||t; }
function metaM(type,date){
  var m=el('span','live-meta-m'), w=when(date);
  m.appendChild(pill(type.charAt(0)==='★'?'live-src-brand':'',type));
  if(w) m.appendChild(el(w==='today'||w==='yesterday'?'strong':'span','live-when',w));
  return m;
}

/* Parses, checks and draws the strip. Throws (before touching the page) if the feed looks wrong:
   'stale' when the newest role is older than maxAge days (+1 for the time of day), 0 otherwise. */
function build(text,maxAge){
  var rows=parseCSV(text), meta={}, data=[], free=[], mode='meta';
  rows.forEach(function(r){
    if(r[0]==='source'){ mode='rows'; return; }
    if(r[0]==='free_source'){ mode='free'; return; }
    if(mode==='meta'){ if(r[0]) meta[r[0]]=r[1]; return; }
    if(!(r[0]&&r[2])) return;
    var d={ src:r[0], date:toDate(r[1]), role:r[2], exp:cleanExp(r[3]), pay:String(r[4]||'').trim(), loc:cleanLoc(r[5]), brand:parseInt(r[6],10)||0 };
    if(mode==='rows') data.push(d);
    /* company names sometimes carry a tagline ("Ridhira Group - Building World's largest ..."): keep the part before " - ", " – ", " — " or " | " */
    else { d.co=String(r[7]||'').split(/\s+[-\u2013\u2014|]\s+/)[0].trim(); d.link=String(r[8]||'').trim(); d.hub=String(r[10]||'').trim(); d.role=cleanTitle(d.role,d.co); free.push(d); }
  });
  /* up to 3 founder posts + 2 LinkedIn jobs, skipping repeated titles and intern/fresher roles (the page says it isn't for freshers) */
  /* free picks: real name + a LinkedIn link only; anything odd drops the free rows, not the strip */
  free=free.filter(function(d){
    return d.co && FREE_LINK.test(d.link) && !LEAK.test([d.co,d.role,d.exp,d.pay,d.loc].join(' '))
      && !/intern|fresher|student/i.test(d.role+' '+d.exp);
  });
  /* since 2026-12-30 the free block also holds per-lane picks for /jobs (col 11 hub=1 marks the day's 3 shared picks):
     show those 3; an older feed without the flag keeps the first 2 as before */
  var hubbed=free.filter(function(d){ return d.hub==='1'; });
  free=hubbed.length?hubbed.slice(0,3):free.slice(0,2);
  /* long names are shortened with "…" (was: over 60 chars dropped the pick, 2026-12-19) */
  free.forEach(function(d){ if(d.co.length>40) d.co=d.co.slice(0,39).replace(/[\s,.&(-]+$/,'')+'\u2026'; });
  /* with free picks on top, 3 blurred rows (2 founder posts + 1 LinkedIn job) keep the price cards close */
  var seen={}, want=free.length?{ 'Founder post':2, 'LinkedIn job':1 }:{ 'Founder post':3, 'LinkedIn job':2 };
  data=data.filter(function(d){
    var k=d.role.toLowerCase().replace(/\s+/g,' ').trim();
    if(seen[k]||!(want[d.src]>0)||/intern|fresher|student/i.test(d.role+' '+d.exp)) return false;
    seen[k]=true; want[d.src]--; return true;
  });
  if(data.some(function(d){ return LEAK.test([d.role,d.exp,d.pay,d.loc].join(' ')); })) throw 0;
  var count=parseInt(meta.count_7d,10), count30=parseInt(meta.count_30d,10), latest=toDate(meta.latest);
  if(!latest||!(count>0)||data.length<3) throw 0;
  var age=(Date.now()-latest.getTime())/864e5;
  if(age>maxAge+1) throw 'stale';

  if(done) return;
  var big=count30>count?count30:count;
  box.querySelector('[data-live="count"]').textContent=fmtN(big);
  box.querySelector('[data-live="label"]').textContent=big===count30?'roles in the last 30 days':'roles in the last 7 days';
  var wk=box.querySelector('[data-live="week"]');
  /* one line only (his call, 30 Dec): the 30-day total; rows show plain dates */
  if(wk) wk.hidden=true;
  box.querySelector('[data-live="latest"]').textContent=fmtDate(latest);
  /* sticky buy bar line ('2,000+ roles in 30 days' until the sheet answers) */
  if(count30>0) [].forEach.call(document.querySelectorAll('[data-bar-count]'),function(x){ x.textContent=fmtN(count30); });
  var tb=box.querySelector('tbody'); tb.innerHTML='';
  function group(text){
    var tr=el('tr','live-group'); var td=el('td',null,text); td.colSpan=8; tr.appendChild(td); tb.appendChild(tr);
  }
  if(free.length){
    group('Free today \u00b7 '+TAP+' to open');
    free.forEach(function(d){
      var tr=el('tr','live-free');
      tr.appendChild(el('td','live-date',d.date?fmtDate(d.date):''));
      tr.appendChild(el('td','live-co',d.co));
      var role=el('td','live-role'); role.appendChild(el('span','live-role-name',d.role));
      role.appendChild(pill('live-src-free','Free pick')); role.appendChild(pill('live-src-extra',d.src==='LinkedIn job'?'LinkedIn job':'Founder post'));
      role.appendChild(metaM(d.src==='LinkedIn job'?'LinkedIn job':'Founder post',d.date)); tr.appendChild(role);
      var label=d.src==='LinkedIn job'?'View job ↗':'View post ↗';
      function mk(cls,text){
        var a=el('a',cls,text||label); a.href=d.link; a.target='_blank'; a.rel='noopener nofollow';
        function opened(via){
          [].forEach.call(tr.querySelectorAll('a.live-open'),function(x){ x.textContent='Opened ↗'; });
          var note=box.querySelector('[data-live="foot"]');
          if(note) note.textContent=(via==='signup'?'✓ You’re on the daily list. ':'')+'That’s 1 of '+fmtN(count30>0?count30:count)+(count30>0?' roles in the last 30 days.':' roles this week.')+' The rest, with names and links, are in the paid sheet.';
          box.classList.add('live-nudged');
          if(typeof window.gtag==='function') gtag('event','free_role_click',{ company:d.co, role:d.role, via:via||'direct' });
        }
        a.addEventListener('click',function(e){
          /* first free-pick tap: the Monday-email box opens first, and its buttons open the role (free-pick-box.js) */
          if(window.freePickBox&&window.freePickBox.maybe(d,opened,count)){ e.preventDefault(); return; }
          opened('direct');
        });
        return a;
      }
      var jl=el('td'); var a=mk('live-open');
      jl.appendChild(a); tr.appendChild(jl);
      rowClick(tr,function(){ a.click(); });
      tr.appendChild(el('td',null,'\u2013'));
      tr.appendChild(el('td',null,d.exp||'\u2013'));
      tr.appendChild(el('td',null,d.pay||'\u2013'));
      tr.appendChild(el('td',null,d.loc||'\u2013'));
      tb.appendChild(tr);
    });
  }
  /* same date as the free picks (today's roles not in yet): "More from 29 Dec", else "Newer roles" */
  var fmax=free.reduce(function(m,d){ return d.date&&(!m||d.date>m)?d.date:m; },null);
  var lmax=data.reduce(function(m,d){ return d.date&&(!m||d.date>m)?d.date:m; },null);
  group((free.length&&fmax&&lmax&&lmax<=fmax?'More from '+fmtDate(fmax):(free.length?'Newer roles':'Newest roles'))+' \u00b7 '+TAP+' to unlock names and links');
  data.forEach(function(d,i){
    var tr=document.createElement('tr');
    tr.appendChild(el('td','live-date',d.date?fmtDate(d.date):''));
    var co=el('td','live-co'); co.appendChild(blur(FAKE_CO[i%FAKE_CO.length])); tr.appendChild(co);
    var role=el('td','live-role'); role.appendChild(el('span','live-role-name',d.role));
    if(d.brand>=2) role.appendChild(pill('live-src-brand','\u2605 Well-known brand'));
    /* phones show one pill per row: the brand tag wins over the source tag */
    role.appendChild(pill(d.brand>=2?'live-src-extra':'',d.src==='LinkedIn job'?'LinkedIn job':'Founder post'));
    role.appendChild(metaM(d.brand>=2?'★ Well-known brand':(d.src==='LinkedIn job'?'LinkedIn job':'Founder post'),d.date)); tr.appendChild(role);
    /* the whole locked row (phone and desktop) scrolls to the prices; the Job link cell shows a blurred lock link */
    tr.className='live-locked';
    rowClick(tr,function(){ goPlans(d,'row'); });
    var jl=el('td'); jl.appendChild(lockLink(d)); tr.appendChild(jl);
    var al=el('td'); al.appendChild(blur(d.src==='LinkedIn job'?'':'lnkd.in/xxxx')); tr.appendChild(al);
    tr.appendChild(el('td',null,d.exp||'\u2013'));
    tr.appendChild(el('td',null,d.pay||'\u2013'));
    tr.appendChild(el('td',null,d.loc||'\u2013'));
    tb.appendChild(tr);
  });
  if(free.length){ var ft=box.querySelector('[data-live="foot"]'); if(ft) ft.textContent='Free picks are a day behind. The newest roles, with names and links, are in the paid sheet.'; }
  done=true; clearTimeout(timer);
  box.classList.remove('is-loading'); box.removeAttribute('aria-busy');
  ga('live_roles_shown',{ count_7d:count, count_30d:count30||0, free_picks:free.length, source:loadedFrom });
}

function getText(url,opts){ return fetch(url,opts).then(function(r){ if(!r.ok) throw 'http'; return r.text(); }); }
/* Fallback: Google's published CSV. The t= value changes every 5 minutes (not every request), so Google
   can serve its cached copy. A second request goes out after 2.5 s; whichever answers first wins. */
function fromGoogle(){
  if(!src){ fail('no_src'); return; }
  var url=src+(src.indexOf('?')>-1?'&':'?')+'t='+Math.floor(Date.now()/3e5), settled=false, errs=0, last='';
  function attempt(){
    return getText(url,{ cache:'no-store' }).then(function(t){
      if(settled||done) return;
      loadedFrom='google'; build(t,MAX_AGE_DAYS); settled=true;
    }).catch(function(e){
      if(settled||done) return;
      last=e==='stale'?'stale':'google_error';
      if(++errs>=2){ settled=true; fail(last); }
    });
  }
  attempt();
  setTimeout(function(){ if(!settled&&!done) attempt(); },2500);
}
/* 1) this site's hourly copy; fresh enough when the newest role is from yesterday or today */
getText(SITE_SRC,{ cache:'no-cache' })
  .then(function(t){ if(done) return; loadedFrom='site'; build(t,1); })
  .catch(function(){ if(!done) fromGoogle(); });
})();
