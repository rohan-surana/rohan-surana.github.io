/* Free daily email signup (Monday-only until 30 Dec 2026) (2026-12-09; several boxes per page + role tag 2026-12-11).
   Posts straight to the Kit form "Tracker page - weekly 5 roles" (id 10306346, single opt-in).
   Any <form class="weekly-form"> works. Optional data-role="founders-office" is sent as Kit custom field "role"
   (ignored by Kit until that field exists). Optional data-after-url adds a "read last Monday's email" link on success.
   Optional data-position (top/bottom) is sent with email_signup.
   GA: email_signup on success, email_signup_failed on error (form, role, page_path). */
(function(){
  var forms=document.querySelectorAll('form.weekly-form'); if(!forms.length) return;
  var KEY='weeklySignedUp';
  function ga(name,extra){ if(typeof window.gtag==='function') gtag('event',name,extra||{}); }
  function done(form,msg){
    form.classList.add('is-done');
    var note=form.querySelector('[data-weekly-note]'); note.textContent=msg;
    var url=form.getAttribute('data-after-url');
    if(url){ var a=document.createElement('a'); a.href=url; a.target='_blank'; a.rel='noopener'; a.className='weekly-after'; a.textContent='Can’t wait? Read a recent email →'; note.appendChild(document.createElement('br')); note.appendChild(a); }
  }
  var already=false; try{ already=!!localStorage.getItem(KEY); }catch(e){}
  /* signed up through the free-pick box (free-pick-box.js): the page's other boxes stop asking */
  document.addEventListener('weekly:signedup',function(){
    [].forEach.call(forms,function(f){ if(!f.classList.contains('is-done')) done(f,"You're on the list. 3 new roles every morning at 8 AM, Monday to Saturday."); });
  });
  [].forEach.call(forms,function(form){
    var input=form.querySelector('input[type=email]'), btn=form.querySelector('button'), note=form.querySelector('[data-weekly-note]');
    var role=form.getAttribute('data-role')||'', label=btn.textContent;
    if(already){ done(form,"You're on the list. 3 new roles every morning at 8 AM, Monday to Saturday."); return; }
    form.addEventListener('submit',function(e){
      e.preventDefault();
      var v=(input.value||'').trim();
      if(!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)){ note.textContent='That email looks off. Check it and try again.'; input.focus(); return; }
      btn.disabled=true; btn.textContent='Adding…';
      var body=new URLSearchParams({ email_address:v }); if(role) body.append('fields[role]',role);
      fetch('https://app.kit.com/forms/10306346/subscriptions',{ method:'POST', headers:{'Accept':'application/json'}, body:body })
        .then(function(r){ return r.json().catch(function(){ return {}; }).then(function(j){ return { ok:r.ok, j:j }; }); })
        .then(function(res){
          if(!res.ok || (res.j && res.j.status && res.j.status!=='success')) throw new Error('kit');
          try{ localStorage.setItem(KEY,'1'); }catch(e){}
          [].forEach.call(forms,function(f){ done(f, f===form ? 'Done. Check your inbox now for a welcome email. Your first 3 roles land at 8 AM, Monday to Saturday.' : "You're on the list. 3 new roles every morning at 8 AM, Monday to Saturday."); });
          ga('email_signup',{ form:form.getAttribute('data-form')||'weekly_5_roles', role:role, position:form.getAttribute('data-position')||'', page_path:location.pathname });
        })
        .catch(function(){
          btn.disabled=false; btn.textContent=label;
          note.textContent='That didn’t go through. Try again in a minute.';
          ga('email_signup_failed',{ form:form.getAttribute('data-form')||'weekly_5_roles', role:role, page_path:location.pathname });
        });
    });
  });
})();
