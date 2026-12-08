/* Live strip of the newest tracker rows (2026-12-08).
   Reads a published CSV of the "Website Teaser (Public)" sheet, which holds only safe fields
   (no company names, no links). The strip shows placeholder rows while loading. If the CSV can't load
   within 8 s, looks broken, or the newest role is more than 3 days old, the strip is hidden
   (also hidden when JavaScript is off, via <noscript>). */
(function(){
var box=document.getElementById('liveRoles');
if(!box) return;
var src=box.getAttribute('data-src');
/* The strip shows placeholder rows from first paint. On any failure it is hidden. */
var done=false;
function showFallback(){ if(done) return; done=true; box.hidden=true; }
if(!src||!window.fetch){ showFallback(); return; }
var TIMEOUT_MS=8000, timer=setTimeout(showFallback,TIMEOUT_MS);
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
    var city=p.replace(/\s*\(.*?\)\s*/g,'').split(',')[0].trim();
    return mode ? city+' ('+mode+')' : city;
  }).join(', ');
}
function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }
function blur(text){ var s=el('span','live-blur',text); s.setAttribute('aria-hidden','true'); return s; }

var FAKE_CO=['Startupname Labs','Company Pvt Ltd','Brandname','Somestartup','Venture Co'];
var FAKE_LINK='linkedin.com/feed/...';

fetch(src+(src.indexOf('?')>-1?'&':'?')+'t='+Date.now(),{cache:'no-store'})
.then(function(r){ if(!r.ok) throw 0; return r.text(); })
.then(function(text){
  var rows=parseCSV(text), meta={}, data=[], inRows=false;
  rows.forEach(function(r){
    if(r[0]==='source'){ inRows=true; return; }
    if(!inRows){ if(r[0]) meta[r[0]]=r[1]; return; }
    if(r[0]&&r[2]) data.push({ src:r[0], date:toDate(r[1]), role:r[2], exp:cleanExp(r[3]), pay:String(r[4]||'').trim(), loc:cleanLoc(r[5]) });
  });
  /* up to 3 founder posts + 2 LinkedIn jobs, skipping repeated titles and intern/fresher roles (the page says it isn't for freshers) */
  var seen={}, want={ 'Founder post':3, 'LinkedIn job':2 };
  data=data.filter(function(d){
    var k=d.role.toLowerCase().replace(/\s+/g,' ').trim();
    if(seen[k]||!(want[d.src]>0)||/intern|fresher|student/i.test(d.role+' '+d.exp)) return false;
    seen[k]=true; want[d.src]--; return true;
  });
  if(data.some(function(d){ return LEAK.test([d.role,d.exp,d.pay,d.loc].join(' ')); })) throw 0;
  var count=parseInt(meta.count_7d,10), latest=toDate(meta.latest);
  if(!latest||!(count>0)||data.length<3) throw 0;
  var age=(Date.now()-latest.getTime())/864e5;
  if(age>MAX_AGE_DAYS+1) throw 0;

  if(done) return;
  box.querySelector('[data-live="count"]').textContent=count.toLocaleString('en-IN');
  box.querySelector('[data-live="latest"]').textContent=fmtDate(latest);
  var tb=box.querySelector('tbody'); tb.innerHTML='';
  data.forEach(function(d,i){
    var tr=document.createElement('tr');
    tr.appendChild(el('td','live-date',d.date?fmtDate(d.date):''));
    var co=el('td','live-co'); co.appendChild(blur(FAKE_CO[i%FAKE_CO.length])); tr.appendChild(co);
    var role=el('td','live-role'); role.appendChild(el('span','live-role-name',d.role)); role.appendChild(el('span','live-src',d.src==='LinkedIn job'?'LinkedIn job':'Founder post')); tr.appendChild(role);
    var jl=el('td'); jl.appendChild(blur(FAKE_LINK)); tr.appendChild(jl);
    var al=el('td'); al.appendChild(blur(d.src==='LinkedIn job'?'':'lnkd.in/xxxx')); tr.appendChild(al);
    tr.appendChild(el('td',null,d.exp||'–'));
    tr.appendChild(el('td',null,d.pay||'–'));
    tr.appendChild(el('td',null,d.loc||'–'));
    tb.appendChild(tr);
  });
  done=true; clearTimeout(timer);
  box.classList.remove('is-loading'); box.removeAttribute('aria-busy');
  if(typeof window.gtag==='function') gtag('event','live_roles_shown',{ count_7d:count });
})
.catch(function(){ clearTimeout(timer); showFallback(); });
})();
