/* Free Monday email signup on the tracker page (2026-12-09).
   Posts straight to the Kit form "Tracker page - weekly 5 roles" (id 10306346, single opt-in).
   GA: email_signup on success, email_signup_failed on error. */
(function(){
  var form=document.getElementById('weeklyForm'); if(!form) return;
  var input=form.querySelector('input[type=email]'), btn=form.querySelector('button'), note=form.querySelector('[data-weekly-note]');
  var KEY='weeklySignedUp';
  function done(msg){ form.classList.add('is-done'); note.textContent=msg; }
  try{ if(localStorage.getItem(KEY)) done("You're on the Monday list. Next email: Monday, 8 AM."); }catch(e){}
  function ga(name,extra){ if(typeof window.gtag==='function') gtag('event',name,extra||{}); }
  form.addEventListener('submit',function(e){
    e.preventDefault();
    var v=(input.value||'').trim();
    if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){ note.textContent='That email looks off. Check it and try again.'; input.focus(); return; }
    btn.disabled=true; btn.textContent='Adding…';
    fetch('https://app.kit.com/forms/10306346/subscriptions',{
      method:'POST', headers:{'Accept':'application/json'},
      body:new URLSearchParams({ email_address:v })
    }).then(function(r){ return r.json().catch(function(){ return {}; }).then(function(j){ return { ok:r.ok, j:j }; }); })
      .then(function(res){
        if(!res.ok || (res.j && res.j.status && res.j.status!=='success')) throw new Error('kit');
        try{ localStorage.setItem(KEY,'1'); }catch(e){}
        done('Done. Your first 5 roles land Monday at 8 AM. Check Promotions if you don’t see it.');
        ga('email_signup',{ form:'weekly_5_roles' });
      })
      .catch(function(){
        btn.disabled=false; btn.textContent='Send me 5 roles';
        note.textContent='That didn’t go through. Try again in a minute.';
        ga('email_signup_failed',{ form:'weekly_5_roles' });
      });
  });
})();
