/* Free-pick email box (2026-12-16).
   When a visitor taps a free pick in the live strip, a small box asks for the Monday email BEFORE the
   LinkedIn link opens, because on phones the LinkedIn app takes over and most people never come back.
   Rules that keep it from feeling like a gate:
   - Shown only after the visitor's own tap, never on load, scroll, timer or exit.
   - Both choices open the role. Skipping is a clearly visible text link, never hidden or delayed.
   - Shown once per visit (sessionStorage): after a skip or close, the rest of that visit opens picks straight away;
     the next visit asks again. Never shown again after a signup (localStorage).
   - Never shown to people already on the Monday list (localStorage weeklySignedUp, set by weekly-signup.js).
   - No autofocus on the email field, so the phone keyboard doesn't jump up over the box.
   Both buttons are real <a target=_blank> links, so the tap itself opens the role: no popup blocker,
   and the LinkedIn app handoff on phones works. The signup is sent in the background (keepalive).
   GA: free_pick_box_shown, free_pick_box_choice {choice: signup | skip | close}, and email_signup
   with position free_pick (same event as the page's other email boxes).
   Usage from live-roles.js: if (window.freePickBox && window.freePickBox.maybe(d, onOpened, count_7d)) e.preventDefault(); */
(function(){
  var SEEN='freePickBoxSeen', SIGNED='weeklySignedUp';
  var KIT='https://app.kit.com/forms/10306346/subscriptions';
  var EMAIL=/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  /* Kit subscriber count, rounded DOWN so it stays true (825 on 16 Dec 2026). Update by hand now and then. */
  var SUBS='800+';
  function get(k){ try{ return localStorage.getItem(k); }catch(e){ return null; } }
  function set(k){ try{ localStorage.setItem(k,'1'); }catch(e){} }
  /* skip/close memory lasts only this visit */
  function seen(){ try{ return sessionStorage.getItem(SEEN); }catch(e){ return null; } }
  function markSeen(){ try{ sessionStorage.setItem(SEEN,'1'); }catch(e){} }
  function ga(name,extra){ if(typeof window.gtag==='function') gtag('event',name,extra||{}); }
  function el(tag,cls,text){ var e=document.createElement(tag); if(cls) e.className=cls; if(text!=null) e.textContent=text; return e; }

  var wrap, lastFocus;
  function close(){
    if(!wrap) return;
    wrap.remove(); wrap=null;
    document.documentElement.classList.remove('fpb-lock');
    document.removeEventListener('keydown',onKey);
    if(lastFocus&&lastFocus.focus) try{ lastFocus.focus({ preventScroll:true }); }catch(e){}
  }
  function onKey(e){
    if(e.key==='Escape'){ ga('free_pick_box_choice',{ choice:'close' }); close(); }
    if(e.key==='Tab'&&wrap){ /* keep focus inside the box */
      var f=wrap.querySelectorAll('a,button,input'), first=f[0], last=f[f.length-1];
      if(e.shiftKey&&document.activeElement===first){ e.preventDefault(); last.focus(); }
      else if(!e.shiftKey&&document.activeElement===last){ e.preventDefault(); first.focus(); }
    }
  }

  /* 452 -> '450+', 1,234 -> '1,200+', 87 -> '80+'; under 20 (or missing) -> '' */
  function roundDown(n){ n=parseInt(n,10); if(!(n>=20)) return ''; var step=n>=1000?100:n>=100?50:10; return (Math.floor(n/step)*step).toLocaleString('en-IN')+'+'; }

  function show(d,onOpened,week){
    lastFocus=document.activeElement;
    var isJob=d.src==='LinkedIn job';
    wrap=el('div','fpb-wrap');
    var box=el('div','fpb'); box.setAttribute('role','dialog'); box.setAttribute('aria-modal','true'); box.setAttribute('aria-labelledby','fpbTitle');
    var x=el('button','fpb-x','×'); x.type='button'; x.setAttribute('aria-label','Close');
    var kicker=el('p','fpb-kicker',isJob?'Your job opens on LinkedIn next':'Your post opens on LinkedIn next');
    var role=el('p','fpb-role'); role.appendChild(el('strong',null,d.role)); role.appendChild(document.createTextNode(' · '+d.co));
    var h=el('h2','fpb-title','Want the 5 best new startup roles every Monday?'); h.id='fpbTitle'; h.tabIndex=-1;
    /* "Picked from 450+ roles posted each week. Free. 800+ people already get it." (only the numbers in bold).
       The weekly count comes from the live strip (count_7d), rounded down; without it the first sentence is left out. */
    var sub=el('p','fpb-sub'), wk=roundDown(week);
    function txt(t){ sub.appendChild(document.createTextNode(t)); }
    if(wk){ txt('Picked from '); sub.appendChild(el('strong',null,wk)); txt(' roles posted each week. '); }
    txt('Free. '); sub.appendChild(el('strong',null,SUBS)); txt(' people already get it.');
    var lab=el('label','fpb-label','Your email'); lab.htmlFor='fpbEmail';
    var input=el('input','fpb-input'); input.id='fpbEmail'; input.type='email'; input.inputMode='email'; input.autocomplete='email'; input.placeholder='you@gmail.com';
    var err=el('p','fpb-err'); err.setAttribute('role','alert');
    function link(cls,text){ var a=el('a',cls,text); a.href=d.link; a.target='_blank'; a.rel='noopener nofollow'; return a; }
    var yes=link('fpb-yes','Sign me up & open the role ↗');
    var no=link('fpb-no','No thanks, just open the role');
    var note=el('p','fpb-note','Every Monday at 8 AM. Unsubscribe anytime in one click.');

    yes.addEventListener('click',function(e){
      var v=(input.value||'').trim();
      if(!EMAIL.test(v)){
        e.preventDefault();
        err.textContent=v?'That email looks wrong. Check it, or tap “No thanks” below.':'Add your email, or tap “No thanks” below.';
        input.focus(); return;
      }
      /* the tap opens the link; the signup goes in the background and survives the tab switch */
      var body=new URLSearchParams({ email_address:v });
      try{ fetch(KIT,{ method:'POST', headers:{ 'Accept':'application/json' }, body:body, keepalive:true })
        .then(function(r){ if(!r.ok) throw 0; ga('email_signup',{ form:'weekly_5_roles', role:'', position:'free_pick', page_path:location.pathname }); })
        .catch(function(){ ga('email_signup_failed',{ form:'weekly_5_roles', role:'', position:'free_pick', page_path:location.pathname }); }); }catch(_){}
      set(SIGNED); markSeen();
      ga('free_pick_box_choice',{ choice:'signup', company:d.co, role:d.role });
      document.dispatchEvent(new CustomEvent('weekly:signedup'));
      close(); onOpened('signup');
    });
    no.addEventListener('click',function(){
      markSeen();
      ga('free_pick_box_choice',{ choice:'skip', company:d.co, role:d.role });
      close(); onOpened('skip');
    });
    /* Enter in the email field = the main button (still a real tap-driven link click) */
    input.addEventListener('keydown',function(e){ if(e.key==='Enter'){ e.preventDefault(); yes.click(); } });
    input.addEventListener('input',function(){ err.textContent=''; });
    function dismiss(){ markSeen(); ga('free_pick_box_choice',{ choice:'close', company:d.co, role:d.role }); close(); }
    x.addEventListener('click',dismiss);
    wrap.addEventListener('click',function(e){ if(e.target===wrap) dismiss(); });

    box.appendChild(x); box.appendChild(kicker); box.appendChild(role); box.appendChild(h); box.appendChild(sub);
    box.appendChild(lab); box.appendChild(input); box.appendChild(err); box.appendChild(yes); box.appendChild(no); box.appendChild(note);
    wrap.appendChild(box); document.body.appendChild(wrap);
    document.documentElement.classList.add('fpb-lock');
    document.addEventListener('keydown',onKey);
    try{ h.focus({ preventScroll:true }); }catch(e){}   /* focus the heading, not the field: no keyboard pop-up */
    ga('free_pick_box_shown',{ company:d.co, role:d.role });
  }

  window.freePickBox={
    /* returns true when the box took over the tap (the caller then cancels the normal link open) */
    maybe:function(d,onOpened,week){
      if(wrap||get(SIGNED)||seen()||!d||!d.link) return false;
      show(d,onOpened||function(){},week); return true;
    }
  };
})();
