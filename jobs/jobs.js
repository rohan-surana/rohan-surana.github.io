/* SEO role pages (2026-12-11): menu, theme, past-roles filter + signup, locked-row tap box, GA events. */
(function(){
var hb=document.getElementById('hamburger'), mm=document.getElementById('mobileMenu');
if(hb&&mm){ hb.onclick=function(){ var on=mm.classList.toggle('active'); hb.textContent=on?'✕':'☰'; hb.setAttribute('aria-label',on?'Close menu':'Open menu'); }; }
var tt=document.getElementById('themeToggle');
if(tt){ tt.onclick=function(){ var n=(document.documentElement.getAttribute('data-theme')||'light')==='dark'?'light':'dark'; document.documentElement.setAttribute('data-theme',n); try{localStorage.setItem('theme',n);}catch(e){} }; }
function ga(n,p){ p=p||{}; p.page_path=location.pathname; if(typeof window.gtag==='function') gtag('event',n,p); }
var TRACKER='/services/startup-operator-roles-tracker';
/* Role pages send their role to the tracker page, so its headline can name it (2026-12-23). */
var ROLES=['founders-office','chief-of-staff','program-manager','strategy-bizops','growth-marketing','category-manager'];
var PAGE_ROLE=(location.pathname.match(/^\/jobs\/([a-z-]+)/)||[])[1];
if(ROLES.indexOf(PAGE_ROLE)<0) PAGE_ROLE='';
function trackerFor(role){ return role?TRACKER+'?role='+role:TRACKER; }
if(PAGE_ROLE) document.querySelectorAll('a[href="'+TRACKER+'"]').forEach(function(a){ a.setAttribute('href',trackerFor(PAGE_ROLE)); });
document.addEventListener('click',function(ev){
  var t=ev.target; if(!t.closest) return;
  var a=t.closest('a[href^="'+TRACKER+'"]'); if(a) ga('jobs_cta_click',{cta:a.getAttribute('data-cta')||'other'});
  var svc=t.closest('.jobs-cross a[href^="/services/"]'); if(svc) ga('service_click',{service:svc.getAttribute('href').split('/').pop()});
  var hire=t.closest('.hire-card a'); if(hire) ga('founder_post_click',{});
  var dl=t.closest('a[data-dl]'); if(dl) ga('file_download_click',{file:dl.getAttribute('data-dl')});
});
document.querySelectorAll('.faq details').forEach(function(d){ d.addEventListener('toggle',function(){ if(d.open) ga('faq_open',{question:d.querySelector('summary').textContent}); }); });

/* "Unlock all roles" mid-page on guides and the report (30 Dec): scroll to the price cards on the same page and flash them */
document.querySelectorAll('a[href="#plans"]').forEach(function(a){
  a.addEventListener('click',function(e){
    var cards=document.querySelector('.hero-plans .plan-grid'); if(!cards) return;
    e.preventDefault(); cards.scrollIntoView({ behavior:'smooth', block:'center' });
    cards.classList.remove('plans-flash'); void cards.offsetWidth; cards.classList.add('plans-flash');
    ga('unlock_click',{ role:'', via:a.getAttribute('data-cta')||'button' });
  });
});

/* Tapping a blurred row opens a small box under it: one line + one button to the tracker page. */
var openPop=null;
function closePop(){ if(openPop){ openPop.parentNode.removeChild(openPop); openPop=null; } }
/* "Posted today/yesterday/N days ago. " for rows up to 3 days old; nothing for older rows. */
function posted(row){
  var d=row.getAttribute('data-date'); if(!d) return '';
  var p=d.split('-'), then=new Date(+p[0],+p[1]-1,+p[2]), now=new Date(); now.setHours(0,0,0,0);
  var n=Math.round((now-then)/864e5);
  if(n<0||n>3) return '';
  return 'Posted '+(n===0?'today':n===1?'yesterday':n+' days ago')+'. ';
}
document.querySelectorAll('tr.lock-row').forEach(function(row){
  function open(){
    /* /jobs and role pages carry the tracker's price cards (30 Dec): a locked row scrolls to them and
       flashes them once, as on the tracker page. Guides and the report keep the small box below. */
    var cards=document.querySelector('.hero-plans .plan-grid');
    if(cards){
      closePop(); cards.scrollIntoView({ behavior:'smooth', block:'center' });
      cards.classList.remove('plans-flash'); void cards.offsetWidth; cards.classList.add('plans-flash');
      ga('unlock_click',{ role:(row.querySelector('.live-role-name')||{}).textContent||'', via:'row' });
      return;
    }
    var was=openPop&&openPop.previousSibling===row; closePop(); if(was) return;
    var tr=document.createElement('tr'); tr.className='lock-pop';
    var td=document.createElement('td'); td.colSpan=row.cells.length;
    td.innerHTML='<div class="lock-pop-in"><p>🔒 '+posted(row)+'The company name and apply link are in the tracker.</p>'+
      '<a class="btn-main" href="'+trackerFor(row.getAttribute('data-fam')||PAGE_ROLE)+'" data-cta="row_tap">Unlock all roles →</a></div>';
    tr.appendChild(td); row.parentNode.insertBefore(tr,row.nextSibling); openPop=tr;
    ga('row_tap',{role:(row.querySelector('.live-role-name')||{}).textContent||''});
  }
  row.addEventListener('click',open);
  row.addEventListener('keydown',function(e){ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); open(); } });
});

/* Past-roles filter; the first search also reveals a Monday-email box above the table. */
var q=document.getElementById('archQ'), c=document.getElementById('archCity'), t=document.getElementById('archTable'), cnt=document.getElementById('archCount'), box=document.getElementById('archSignup');
if(!t) return;
var rows=[].slice.call(t.tBodies[0].rows), used=false;
function run(){
  var s=(q.value||'').trim().toLowerCase(), city=c.value, n=0;
  rows.forEach(function(r){ var ok=(!city||r.getAttribute('data-city')===city)&&(!s||r.textContent.toLowerCase().indexOf(s)>-1); r.hidden=!ok; if(ok) n++; });
  cnt.textContent=n.toLocaleString('en-IN')+(n===1?' role':' roles');
  if(!used){ used=true; ga('archive_filter',{}); if(box) box.hidden=false; }
}
q.addEventListener('input',run); c.addEventListener('change',run);
})();
