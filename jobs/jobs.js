/* SEO role pages (2026-12-11): menu, theme, past-roles filter + signup, locked-row tap box, GA events. */
(function(){
var hb=document.getElementById('hamburger'), mm=document.getElementById('mobileMenu');
if(hb&&mm){ hb.onclick=function(){ var on=mm.classList.toggle('active'); hb.textContent=on?'✕':'☰'; hb.setAttribute('aria-label',on?'Close menu':'Open menu'); }; }
var tt=document.getElementById('themeToggle');
if(tt){ tt.onclick=function(){ var n=(document.documentElement.getAttribute('data-theme')||'light')==='dark'?'light':'dark'; document.documentElement.setAttribute('data-theme',n); try{localStorage.setItem('theme',n);}catch(e){} }; }
function ga(n,p){ p=p||{}; p.page_path=location.pathname; if(typeof window.gtag==='function') gtag('event',n,p); }
var TRACKER='/services/startup-operator-roles-tracker';
document.addEventListener('click',function(ev){
  var t=ev.target; if(!t.closest) return;
  var a=t.closest('a[href="'+TRACKER+'"]'); if(a) ga('jobs_cta_click',{cta:a.getAttribute('data-cta')||'other'});
  var svc=t.closest('.jobs-cross a[href^="/services/"]'); if(svc) ga('service_click',{service:svc.getAttribute('href').split('/').pop()});
  var hire=t.closest('.hire-card a'); if(hire) ga('founder_post_click',{});
  var dl=t.closest('a[data-dl]'); if(dl) ga('file_download_click',{file:dl.getAttribute('data-dl')});
});
document.querySelectorAll('.faq details').forEach(function(d){ d.addEventListener('toggle',function(){ if(d.open) ga('faq_open',{question:d.querySelector('summary').textContent}); }); });

/* Tapping a blurred row opens a small box under it: see plans, or the free Monday email. */
var openPop=null;
function closePop(){ if(openPop){ openPop.parentNode.removeChild(openPop); openPop=null; } }
function toWeekly(){
  var f=document.getElementById('weeklyForm'); if(!f) return;
  f.scrollIntoView({behavior:'smooth',block:'center'});
  var i=f.querySelector('input[type=email]'); if(i) setTimeout(function(){ try{ i.focus({preventScroll:true}); }catch(e){ i.focus(); } },450);
}
document.querySelectorAll('tr.lock-row').forEach(function(row){
  function open(){
    var was=openPop&&openPop.previousSibling===row; closePop(); if(was) return;
    var tr=document.createElement('tr'); tr.className='lock-pop';
    var td=document.createElement('td'); td.colSpan=row.cells.length;
    td.innerHTML='<div class="lock-pop-in"><p>The company name and apply link are in the paid sheet.</p>'+
      '<a class="btn-main" href="'+TRACKER+'" data-cta="row_tap">See plans →</a>'+
      '<button type="button">Or get 5 free roles every Monday</button></div>';
    td.querySelector('button').onclick=function(){ ga('row_tap_email',{}); toWeekly(); };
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
