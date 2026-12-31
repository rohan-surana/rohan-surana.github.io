/* Free picks on /jobs and the 6 role pages (2026-12-30).
   Reads this site's hourly copy of the live feed (/data/live-roles.csv, the same file as the tracker page strip).
   Its free block carries a lane (role page slug, col 10) and a hub flag (col 11): /jobs shows the 3 hub picks,
   each role page its own lane's 1-2 (2 per lane when the last 3 days have them; never another lane's role),
   and the locked rows under them are cut to 3.
   The picks go on top of the page's first blurred table under a "3 free picks · 29 Dec" line (count + date, 31 Dec), and blurred rows that repeat
   a pick are removed. A tap opens the same email box as the tracker page (free-pick-box.js); both of its
   buttons open the role. Anything odd (no file, no picks, a bad link): nothing is added, the page stays as built.
   GA: free_picks_shown {page, n}, free_role_click {company, role, via, page}. */
(function(){
var tb=document.querySelector('.jobs-live .jobs-live-table tbody');
if(!tb||!window.fetch) return;
var m=location.pathname.match(/^\/jobs\/?([a-z-]*?)(\.html)?\/?$/);
if(!m) return;
var lane=m[1]==='index'?'':m[1];
var LANES=['founders-office','chief-of-staff','program-manager','strategy-bizops','growth-marketing','category-manager'];
if(lane&&LANES.indexOf(lane)<0) return;
var PAGE=lane||'hub', MAX=lane?2:3;
var LINK=/^https:\/\/(www\.)?linkedin\.com\/[^\s"<>]+$|^https:\/\/lnkd\.in\/[^\s"<>]+$/;
var LEAK=/(https?:\/\/|www\.|linkedin\.com|lnkd\.in|[\w.+-]+@[\w-]+\.[a-z]{2,})/i;
var MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
var TAP=window.matchMedia&&(window.matchMedia('(max-width: 600px)').matches||window.matchMedia('(hover: none)').matches)?'tap':'click';
function ga(n,p){ p=p||{}; p.page_path=location.pathname; if(typeof window.gtag==='function') gtag('event',n,p); }
function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }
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
function toDate(s){
  s=String(s||'').trim();
  var x=s.match(/^(\d{1,2})[-\/](\d{1,2})[-\/](\d{4})$/);
  if(x) return new Date(+x[3],+x[2]-1,+x[1]);
  if(/^\d{5}$/.test(s)){ var d=new Date(1899,11,30); d.setDate(d.getDate()+(+s)); return d; }
  return null;
}
/* free-pick titles sometimes carry a bracketed team tag with the company name ("Assistant Manager - Growth (noon OUT)"): drop that bracket (30 Dec) */
function cleanTitle(t,co){ t=String(t||''); co=String(co||'').trim(); if(!co) return t; var esc=co.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'); return t.replace(new RegExp('\\s*\\([^)]*\\b'+esc+'\\b[^)]*\\)','i'),'').trim()||t; }
function dm(d){ return d?d.getDate()+' '+MON[d.getMonth()]:''; }
function cleanLoc(s){
  s=String(s||'').split(';')[0];
  var city=s.replace(/\s*\(.*?\)\s*/g,'').replace(/,\s*[A-Za-z ]+,\s*India\s*$/i,'').replace(/,\s*India\s*$/i,'').trim();
  return /remote/i.test(s)&&!/remote/i.test(city)?(city&&city!=='India'?city+' (Remote)':'Remote'):city;
}

function row(d,count){
  var tr=el('tr','live-free');
  tr.appendChild(el('td','live-date',dm(d.date)));
  tr.appendChild(el('td','live-co',d.co));
  var role=el('td','live-role');
  role.appendChild(el('span','live-role-name',d.role));
  role.appendChild(el('span','live-src live-src-free','Free pick')); role.appendChild(el('span','live-src live-src-extra',d.src==='LinkedIn job'?'LinkedIn job':'Founder post'));
  var mm=el('span','live-meta-m'); mm.appendChild(el('span','live-src',d.src==='LinkedIn job'?'LinkedIn job':'Founder post'));
  mm.appendChild(el('span','live-when',dm(d.date))); role.appendChild(mm);
  var a=el('a','live-open',d.src==='LinkedIn job'?'View job \u2197':'View post \u2197');
  a.href=d.link; a.target='_blank'; a.rel='noopener nofollow';
  function opened(via){
    a.textContent='Opened \u2197';
    ga('free_role_click',{ company:d.co, role:d.role, via:via||'direct', page:PAGE });
  }
  a.addEventListener('click',function(e){
    if(window.freePickBox&&window.freePickBox.maybe(d,opened,count)){ e.preventDefault(); return; }
    opened('direct');
  });
  tr.addEventListener('click',function(e){ if(!e.target.closest('a')) a.click(); });
  tr.appendChild(role);
  var jl=el('td'); jl.appendChild(a); tr.appendChild(jl);
  tr.appendChild(el('td',null,'\u2013'));
  tr.appendChild(el('td',null,d.exp||'\u2013'));
  tr.appendChild(el('td',null,d.pay||'\u2013'));
  tr.appendChild(el('td',null,cleanLoc(d.loc)||'\u2013'));
  return tr;
}
function group(text){ var tr=el('tr','live-group'); var td=el('td',null,text); td.colSpan=8; tr.appendChild(td); return tr; }

function draw(text){
  var meta={}, free=[], mode='meta';
  parseCSV(text).forEach(function(r){
    if(r[0]==='source'){ mode='rows'; return; }
    if(r[0]==='free_source'){ mode='free'; return; }
    if(mode==='meta'){ if(r[0]) meta[r[0]]=r[1]; return; }
    if(mode!=='free'||!(r[0]&&r[2])) return;
    free.push({ src:r[0], date:toDate(r[1]), role:r[2], exp:String(r[3]||'').trim(), pay:String(r[4]||'').trim(), loc:r[5],
      brand:parseInt(r[6],10)||0, co:String(r[7]||'').split(/\s+[-\u2013\u2014|]\s+/)[0].trim(), link:String(r[8]||'').trim(),
      lane:String(r[9]||'').trim(), hub:String(r[10]||'').trim() });
    var f=free[free.length-1]; f.role=cleanTitle(f.role,f.co);
  });
  var picks=free.filter(function(d){
    return d.co&&LINK.test(d.link)&&!LEAK.test([d.co,d.role,d.exp,d.pay,d.loc].join(' '));
  });
  /* hub: the 3 hub picks. Role page: only its own lane's picks (up to 2 per lane from the sheet since
     30 Dec; off-lane top-ups were dropped the same day, his call: picks must match the page). */
  picks=picks.filter(function(d){ return lane?d.lane===lane:d.hub==='1'; }).slice(0,MAX);
  if(!picks.length) return;
  picks.forEach(function(d){ if(d.co.length>40) d.co=d.co.slice(0,39).replace(/[\s,.&(-]+$/,'')+'\u2026'; });
  var titles={}; picks.forEach(function(d){ titles[d.role.toLowerCase().trim()]=1; });
  /* with free picks on top, keep 3 locked rows (same as the tracker page: 3 free + 3 locked), so the
     Unlock button stays close on phones; repeats of a pick go first */
  var kept=0;
  [].forEach.call(tb.querySelectorAll('tr.lock-row'),function(tr){
    var n=tr.querySelector('.live-role-name');
    if((n&&titles[n.textContent.toLowerCase().trim()])||kept>=3) tr.parentNode.removeChild(tr); else kept++;
  });
  var count=parseInt(meta.count_7d,10)||0, frag=document.createDocumentFragment();
  /* labels (31 Dec, his call): "2 free picks · 29 Dec · tap to open" (date only when all picks share it), then
     "30 Dec · members only · tap to join" (date only when the locked rows are newer than the picks) */
  var fd=picks[0].date, same=picks.every(function(d){ return d.date&&fd&&d.date.getTime()===fd.getTime(); });
  frag.appendChild(group(picks.length+' free pick'+(picks.length>1?'s':'')+(same?' \u00b7 '+dm(fd):'')+' \u00b7 '+TAP+' to open'));
  picks.forEach(function(d){ frag.appendChild(row(d,count)); });
  var pd=picks.reduce(function(m,d){ return d.date&&(!m||d.date>m)?d.date:m; },null), ld='';
  [].forEach.call(tb.querySelectorAll('tr.lock-row'),function(tr){ var x=tr.getAttribute('data-date')||''; if(x>ld) ld=x; });
  var pdi=pd?pd.getFullYear()+'-'+('0'+(pd.getMonth()+1)).slice(-2)+'-'+('0'+pd.getDate()).slice(-2):'';
  var ldd=ld?new Date(+ld.slice(0,4),+ld.slice(5,7)-1,+ld.slice(8,10)):null;
  frag.appendChild(group((ldd&&(!pdi||ld>pdi)?dm(ldd)+' \u00b7 members only':'Members only')+' \u00b7 '+TAP+' to join'));
  tb.insertBefore(frag,tb.firstChild);
  ga('free_picks_shown',{ page:PAGE, n:picks.length });
}
fetch('/data/live-roles.csv',{ cache:'no-cache' }).then(function(r){ if(!r.ok) throw 0; return r.text(); }).then(draw).catch(function(){});
})();
