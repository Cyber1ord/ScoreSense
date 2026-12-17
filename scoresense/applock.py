"""The Settings card for the app lock. The lock itself lives in the Android app (a PIN with fingerprint); this card only shows its state and asks it to set up, change or remove the PIN.
Outside the Android app (a normal browser) the card says the lock is only on the phone app."""

CARD = """<div class='card' id='lockcard'><h3>🔒 App lock</h3>
<p class='mut'>Ask for a PIN (4 to 6 digits) or your fingerprint when ProofPick opens. The PIN stays on this phone, scrambled. You are shown a recovery code once when you set it: write it down.</p>
<div id='lockbody' class='mut'>The app lock works in the ProofPick phone app only.</div></div>
<script>
(function(){
var L=window.AndroidLock;if(!L)return;
var body=document.getElementById('lockbody');
function st(){try{return JSON.parse(L.state());}catch(e){return null;}}
function render(){
 var s=st();if(!s){return;}
 var h='';
 if(!s.on){h+='<p>Off. Anyone who opens the app can use it.</p><button class="go" id="lk_on">Turn on and set a PIN</button>';}
 else{
  h+='<p><b>On.</b></p>';
  h+='<label style="display:block;margin:8px 0"><input type="checkbox" id="lk_fp"'+(s.fp?' checked':'')+(s.bio?'':' disabled')+'> Use fingerprint'+(s.bio?'':' (not set up on this phone)')+'</label>';
  h+='<label style="display:block;margin:8px 0">Lock again <select id="lk_to"><option value="0">every time I leave the app</option><option value="60000">after 1 minute away</option><option value="300000">after 5 minutes away</option></select></label>';
  h+='<button id="lk_ch">Change PIN</button> <button id="lk_off">Turn off</button>';
 }
 body.className='';body.innerHTML=h;
 var a=document.getElementById('lk_on');if(a)a.onclick=function(){L.setup();};
 var b=document.getElementById('lk_ch');if(b)b.onclick=function(){L.change();};
 var c=document.getElementById('lk_off');if(c)c.onclick=function(){L.disable();};
 var f=document.getElementById('lk_fp');if(f)f.onchange=function(){L.setFingerprint(f.checked);};
 var t=document.getElementById('lk_to');if(t){t.value=String(s.timeout);if(t.value!==String(s.timeout)){t.value='60000';}t.onchange=function(){L.setTimeout(parseInt(t.value,10));};}
}
window.__lockChanged=render;
document.addEventListener('visibilitychange',render);
render();
})();
</script>"""


def card():
    return CARD
