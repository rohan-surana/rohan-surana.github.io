/* Tracker buy buttons (any element with data-buy).
   data-buy="quarterly" goes to the 3-month Razorpay Payment Button page, data-buy="monthly" (or an empty
   data-buy) to the 1-month one. Same tab, so in-app browsers (LinkedIn) don't block a new window.
   2026-12-30: replaced the on-page Razorpay pop-up. Brave Shields, ad blockers, Tor and some in-app browsers
   blocked checkout.razorpay.com or the pop-up, and buyers got "Checkout couldn't load" or nothing at all.
   The hosted page is the same Payment Button (same fields, amount, redirect to /thanks, Make webhook). */
(function(){
var IDS={ monthly:'pl_TcM0KU9bvbuici', quarterly:'pl_U01ytptPSJ23tW' };
var PRICE={ monthly:499, quarterly:999 }, VARIANT={ monthly:'1 month', quarterly:'3 months' };
var btns=document.querySelectorAll('[data-buy]');
if(!btns.length) return;
function planOf(btn){ return IDS[btn.getAttribute('data-buy')] ? btn.getAttribute('data-buy') : 'monthly'; }
function urlOf(plan){ return 'https://pages.razorpay.com/'+IDS[plan]+'/view'; }
function where(btn){ return btn.closest('.buy-bar') ? 'sticky_bar' : (btn.closest('.detail-foot-card') ? 'bottom' : 'top'); }
function busy(btn,on){ btn.classList.toggle('is-loading',on); btn.setAttribute('aria-busy',on?'true':'false'); }
var going=false;
btns.forEach(function(btn){
  btn.addEventListener('click',function(){
    if(going) return;
    going=true; busy(btn,true);
    var plan=planOf(btn), url=urlOf(plan), done=false;
    function go(){ if(done) return; done=true; location.href=url; }
    /* GA: begin_checkout, sent as a beacon so it survives leaving the page. Never wait more than 600 ms. */
    if(typeof window.gtag==='function'){
      gtag('event','begin_checkout',{ currency:'INR', value:PRICE[plan], items:[{ item_name:'Startup Operator Roles Tracker', item_variant:VARIANT[plan] }],
        link_position:where(btn), transport_type:'beacon', event_callback:go });
      setTimeout(go,600);
    } else go();
  });
});
/* Coming back with the Back button can restore this page from cache: clear the loading state. */
window.addEventListener('pageshow',function(){ going=false; btns.forEach(function(b){ busy(b,false); }); });
})();
