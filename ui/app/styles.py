"""Yörünge çerçeve, iş ağacı ve ekran stilleri.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c, design/screens/orbit.css + suite.css. Değerler kullanıcı
onaylı B2 hareket dilidir; elle değiştirme. Açık tema ``html[data-theme="light"]``.
"""

ORBIT_CSS = r'''
*{box-sizing:border-box}
[hidden],.narrow{display:none!important}
body{margin:0;background:var(--color-night);color:var(--color-ink);font:var(--font-body)/1.4 var(--font-ui);color-scheme:dark}
button,input,select,textarea{font:inherit;color:inherit;border:0;background:none;min-width:0}
button,select{cursor:pointer}
button{padding:10px;border-radius:var(--radius-button);display:inline-flex;align-items:center;justify-content:center;gap:8px}
button:where(:not(.seat,#leader)):hover{background:var(--color-raised)}
button:disabled,input:disabled{cursor:default;opacity:.66}
:focus-visible{outline:3px solid var(--color-focus);outline-offset:2px}
h1,h2,p{margin:0}
header,.brand,.project,.window,.heading,.bar,#hint,#guide,.row,.row>span{display:flex;align-items:center}
header{position:sticky;top:0;z-index:var(--layer-stop);height:60px;padding:0 24px;gap:8px;border-bottom:1px solid #233d35;background:var(--color-night)}
.brand{font-weight:700;font-size:23px;letter-spacing:-1px;gap:9px}
.project{margin-left:15px;gap:9px;border-left:1px solid var(--color-edge);padding-left:20px}
.pywebview-drag-region{flex:1;height:100%}
.window{gap:28px;margin-left:26px;color:var(--color-muted)}
#help{font-weight:bold;font-size:16px;width:36px}
#stop,.risk{background:var(--color-danger);color:var(--color-rose);font-weight:650;padding:9px 16px}
#stop i{width:10px;height:10px;background:currentColor;border-radius:2px}
#stop:hover,.risk:hover{background:#692e2e}
main{width:min(90%,1480px);margin:auto;min-height:calc(100dvh - 60px);display:flex;flex-direction:column;padding:clamp(18px,3.2vh,46px) 0}
.heading,.bar,.row{justify-content:space-between;gap:10px}
.eyebrow,.number,#count,.scope{font:13px/1.4 var(--font-code);letter-spacing:.04em}
.eyebrow{color:var(--color-mint);letter-spacing:.12em}.eyebrow i{margin:0 5px;color:var(--color-muted)}
h1{font-size:var(--font-title);letter-spacing:-.048em;line-height:1.17;margin-top:6px;font-weight:550}
h2{font-size:18px;letter-spacing:-.02em}
.example{display:grid;gap:5px}
label,.sub,.project,#hint,#count,.state,.row .proof,.row .person,small{color:var(--color-muted);font-size:var(--font-small)}
select,textarea{border:1px solid var(--color-edge);border-radius:10px;background:var(--color-sheet);padding:9px 12px}
select{font-size:14px}
#space{flex:1;position:relative;isolation:isolate;min-height:310px;margin-top:6px;background:radial-gradient(circle at center,#13533c27,transparent 50%),radial-gradient(#afddca21 1px,transparent 1px) center / 22px 22px;user-select:none}
#wire{position:absolute;inset:0;pointer-events:none;width:100%;height:100%;z-index:0}
#leader{position:absolute;left:50%;top:35%;transform:translate(-50%,-50%);width:clamp(var(--size-hubMin),var(--size-hubPreferred),var(--size-hubMax));aspect-ratio:1;flex-direction:column;gap:1px;border-radius:50%;padding:0;z-index:1;background:none}
#leader svg{width:100%;position:absolute;pointer-events:none}
#leader img{position:relative;width:27%}
#role{position:relative;font-size:13px;color:var(--color-ink);font-weight:650}
#leader.vacant,#leader.target{outline:2px dashed var(--color-honey);outline-offset:3px}
#leader.over{outline:3px solid var(--color-mint);box-shadow:0 0 32px #6bf5c752}
.seat{position:absolute;left:0;top:0;z-index:2;display:flex;flex-direction:column;align-items:stretch;gap:3px;text-align:left;cursor:grab;touch-action:none;user-select:none;--tone:var(--provider-fides);--base:#1c2928;--rim:#859b98;
 width:clamp(var(--size-cardMin),var(--size-cardPreferred),var(--size-cardMax));height:var(--size-cardHeight);padding:9px 13px;border-radius:14px;color:var(--tone);
 background:linear-gradient(115deg,color-mix(in srgb,var(--tone) 7%,var(--base)),var(--base) 80%);border:1px solid var(--rim);box-shadow:0 8px 24px #03141036,0 0 26px color-mix(in srgb,var(--tone) 8%,transparent)}
.seat[data-index="1"]{--tone:var(--provider-eos);--base:#0b2334;--rim:#467ba0}
.seat[data-index="2"]{--tone:var(--provider-fatum);--base:#311f1b;--rim:#9d6651}
.seat .bar{gap:2px;line-height:1.1}
.who{display:flex;align-items:center;gap:5px;font-size:16px;font-weight:650;letter-spacing:-.02em}
.chief{font-size:10px;text-transform:uppercase;letter-spacing:.04em;border:1px solid var(--rim);border-radius:4px;padding:2px 3px}
.seat .state{font-size:11.5px;color:var(--tone);text-align:right}
.provider{font-size:12px;font-weight:500;letter-spacing:.02em}
.seat .line{font-size:13px;display:flex;align-items:center;justify-content:space-between;color:var(--color-ink);border-top:1px solid color-mix(in srgb,var(--tone) 23%,transparent);padding-top:5px;margin-top:2px}
.seat .line:after{content:"↗";color:var(--tone)}
.seat:hover,.seat.active,.seat.held{border-color:var(--tone);box-shadow:0 0 32px color-mix(in srgb,var(--tone) 17%,transparent)}
.seat.free{border-style:dashed}
.seat.free .state,.warn{color:var(--color-honey)}
.seat.held{cursor:grabbing;z-index:3;will-change:transform}
.seat.tight{border-color:var(--color-honey)}
.seat.broken{border-color:var(--color-rose)}
#notice,#hint{min-height:29px;text-align:center;justify-content:center;gap:7px;font-size:13px}
#notice{color:var(--color-honey)}
#notice:empty,#notice:not(:empty)+#hint{display:none}
.ledger{margin:12px 0 20px}
.ledger>.bar{padding-bottom:10px}
#tasks{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.row{border:1px solid var(--color-edge);border-radius:14px;min-height:82px;flex-wrap:wrap;padding:12px 16px;gap:4px 8px;text-align:left;display:grid;grid-template-columns:1fr auto;align-content:center}
.row b{font-weight:600;font-size:16px;grid-column:1}
.row .person{grid-column:2;justify-self:end}
.row .proof{grid-column:1/-1;gap:7px}
.row .proof.yes{color:var(--color-mint)}.row .proof.warn{color:var(--color-honey)}
.no,.row .proof.no{color:var(--color-rose)}
#guide{width:min(720px,100%);margin:0 auto;gap:8px;padding:8px 10px;border:1px solid var(--color-edge);border-radius:18px;background:var(--color-sheet)}
#mode{font-size:14px;color:var(--color-mint)}
#guide input{flex:1;padding:8px}input::placeholder,textarea::placeholder{color:var(--color-muted)}
.accent{background:var(--color-mint);color:#082219;font-weight:650}
.accent:hover{background:#aeffe5}
#panel{position:fixed;top:74px;right:16px;bottom:16px;max-height:max-content;width:min(400px,calc(100vw - 32px));overflow:auto;border:1px solid #49695e;background:var(--color-sheet);border-radius:var(--radius-panel);padding:16px 20px 20px;box-shadow:var(--shadow-panel);z-index:6;overflow-wrap:anywhere}
#panel>.bar{margin-bottom:8px}
#content p{padding:11px 0;border-top:1px solid var(--color-edge)}
#content b{display:block;font-size:13px;color:var(--color-muted);margin-bottom:4px}
#content button{border:1px solid var(--color-edge);margin:6px 5px 0 0;font-size:14px}
#content label{display:grid;gap:6px;margin:10px 0}
#content textarea{resize:vertical;min-height:88px;font-size:15px;background:var(--color-night)}
#content select{color:var(--color-ink)}
#content .message{background:var(--color-raised);padding:12px;border-radius:12px;margin-bottom:8px}
@media(max-width:960px){main{width:94%}.row{padding:10px}.row b{font-size:14px}
 #tasks{gap:7px}.seat .state{font-size:12px}
}
@media(max-width:760px){
 header{height:52px;padding:0 10px;gap:3px}.window,.project,.wide{display:none}.narrow{display:inline!important}
 .brand{font-size:18px;gap:4px}.brand img{width:29px;height:29px}
 header button{padding:8px}#stop{font-size:14px;padding:9px}
 main{padding:14px 0;min-height:calc(100dvh - 52px)}
 h1{font-size:23px}.eyebrow{font-size:11px}.example{gap:3px}.example label{font-size:12px}
 .example select{max-width:125px;font-size:12px;padding:7px 3px}
 #space{min-height:302px;flex:none;height:305px}
 #leader{top:18%;width:var(--size-compactHub)}
 #role{font-size:11px}
 .seat{width:min(48%,var(--size-compactWidth));height:var(--size-compactHeight);padding:7px 9px;touch-action:pan-y;cursor:pointer;gap:1px}
 .who{font-size:14px;gap:3px}.chief{font-size:9px;padding:2px}
 .seat .state,.provider{font-size:11px}.seat .line{font-size:12px}.seat .line:after{display:none}
 #panel{top:60px;bottom:8px;right:8px;width:calc(100% - 16px);padding:12px 15px}
 #tasks{grid-template-columns:1fr}.row{min-height:62px;padding:9px 12px}.ledger{margin-bottom:12px}
 #mode{padding:6px;font-size:13px}#guide{gap:4px;padding:5px}#guide input{font-size:14px}
}
@media(prefers-reduced-motion:reduce){*,*::after,*::before{animation:none!important;transition:none!important}}
#space.linking #wire{z-index:1}
#space.linking #leader{z-index:auto}
#space.linking #leader strong,#space.linking #role{z-index:2}
.seat.returning{border-color:var(--color-mint)}
@media(max-width:760px) and (max-height:510px){
 #panel{padding:8px 14px}
 #panel>.bar{margin-bottom:2px}
 #panel #close{padding:6px}
 #content p{padding:5px 0;font-size:14px}
 #content label{margin:6px 0;gap:3px}
 #content textarea{min-height:48px;height:54px;padding:6px}
 #content button,#content select{padding:6px 9px;margin-top:3px}
}

.seat.returning .state{font-size:0}
.seat.returning .state::before{content:"Bağlanıyor";font-size:12px;color:var(--color-mint)}


#space{min-height:325px}
@media(max-width:760px){#space{min-height:305px}.brand{gap:3px}header{gap:0;padding-inline:6px}header button{padding:7px}#stop{padding:8px}.seat .state{max-width:56px}}
@media(min-width:761px) and (max-width:1160px){.seat{padding-inline:9px}.seat .state{max-width:70px}}
html[data-theme="light"]{color-scheme:light}
html[data-theme="light"] .seat{--base:#fcfffe}
html[data-theme="light"] .seat[data-index="1"]{--base:#eaf8ff}
html[data-theme="light"] .seat[data-index="2"]{--base:#fff4ed}
html[data-theme="light"] #space{background:radial-gradient(#34655233 1px,transparent 1px) center / 22px 22px}
html[data-theme="light"] .accent{color:white}
html[data-theme="light"] .accent:hover,html[data-theme="light"] #stop:hover,html[data-theme="light"] .risk:hover{background:#104f40;color:white}
html[data-theme="light"] #leader #rings{stroke:#006549}
html[data-theme="light"] #light stop{stop-color:#c2f4de}
html[data-theme="light"] header{border-color:var(--color-edge)}
html[data-theme="light"] #leader img{filter:none}
@media(min-width:761px){
 .seat:before{content:"";position:absolute;top:calc(50% - 4px);width:6px;height:6px;border:1px solid var(--tone);border-radius:50%;background:var(--base);box-shadow:0 0 7px var(--tone)}
 .seat[data-index="0"]:before{right:-5px}
 .seat[data-index="1"]:before{left:-5px}
 .seat[data-index="2"]:before{top:-5px;left:calc(50% - 4px)}
 .seat.free:before,.seat.broken:before{display:none}
 .provider{font-size:12px;font-weight:600}
}
html[data-theme="light"] .seat{box-shadow:0 6px 20px #1b493814}
html[data-theme="light"] .seat.active,html[data-theme="light"] .seat:hover{box-shadow:0 4px 25px color-mix(in srgb,var(--tone) 18%,transparent)}
'''

SUITE_CSS = r'''
/* B2 üst çerçevesi, ekran dizini ve içerik ızgarası */
#switch,.project{font-size:14px;font-weight:600;white-space:nowrap}
#switch{margin-left:12px;background:var(--color-sheet);border:1px solid var(--color-edge)}
#switch:hover{border-color:var(--color-mint)}
#switch kbd{font:12px var(--font-code);color:var(--color-muted)}
.project{max-width:145px;overflow:hidden;justify-content:start}
.window{margin-left:10px;gap:0}
.window button{width:36px;font-size:19px;padding:5px}
#directory,#toast{position:fixed;z-index:7;box-shadow:var(--shadow-panel);border:1px solid var(--color-edge);background:var(--color-sheet);border-radius:18px}
#toast{top:68px;left:50%;transform:translateX(-50%);padding:12px 18px;pointer-events:none;max-width:90%;width:max-content;color:var(--color-mint)}
#directory{top:68px;left:50%;transform:translateX(-50%);width:min(960px,95%);padding:18px 24px 24px;max-height:calc(100dvh - 80px);overflow:auto}
#directory input,#desk :is(input,textarea),#content input{background:var(--color-night);border:1px solid var(--color-edge);border-radius:10px;padding:11px 14px;color:var(--color-ink);width:100%;min-width:0}
#directory .bar{position:sticky;top:-18px;background:var(--color-sheet);z-index:1;padding-block:4px 12px}
#map{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}
#map h2,#pager span,.stamp>span{font:13px var(--font-code);letter-spacing:.07em;color:var(--color-mint)}
#map h2{margin:16px 10px 9px}
#map button{width:100%;justify-content:space-between;text-align:left;min-height:41px}
#map button span,#pager button span{color:var(--color-muted)}
#map .here{background:var(--color-raised);color:var(--color-mint)}
#desk{width:min(90%,1160px);gap:20px}
#desk h1{font-size:clamp(27px,3vw,44px);overflow-wrap:anywhere}
#desk h1:focus{outline:none}
#scene,.box,.hero,.pair,.triplet{display:grid;gap:16px;min-width:0;align-content:start}
#scene{flex:1}
.pair{grid-template-columns:minmax(0,1.25fr) minmax(0,1fr)}
.triplet{grid-template-columns:repeat(3,minmax(0,1fr))}
.box,.hero{padding:clamp(18px,2.3vw,32px);border:1px solid var(--color-edge);border-radius:20px;background:var(--color-sheet);overflow-wrap:anywhere}
.box>*{min-width:0}
.box h2{font-size:21px;letter-spacing:-.035em}
.box p,.hero p,#content p{line-height:1.55}
.hero{grid-template-columns:1fr 2fr;align-items:center;gap:32px;padding:36px;background:radial-gradient(circle at 23% center,#34977126,transparent 39%),radial-gradient(#82b9aa20 1px,transparent 1px) center / 22px 22px}
.hero h2{font-size:clamp(24px,3vw,42px);margin:8px 0;letter-spacing:-.045em}
.hero p{margin-bottom:24px;max-width:52ch}
.halo{width:min(78%,198px);aspect-ratio:1;display:grid;place-items:center;position:relative;justify-self:center;border-radius:50%;border:1px dashed var(--color-mint);box-shadow:0 0 70px #42ffa329,inset 0 0 70px #42ffa325}
.halo img{width:36%}
.halo:before,.halo:after{content:"";position:absolute;inset:7% 20%;border:1px solid var(--color-mint);border-radius:50%;transform:rotate(45deg)}
.halo:after{transform:rotate(-45deg)}
.signal,.unit,.actions,#pager{display:flex;align-items:center;flex-wrap:wrap;gap:10px;min-width:0}
.signal{font-size:14px;color:var(--color-muted);margin-bottom:4px}
.signal strong{font-weight:500}
.signal small{margin-left:auto;color:var(--color-mint)}
.lamp{display:block;border:1px solid currentColor;width:9px;height:9px;border-radius:50%}
.tone7,.tone2{color:var(--color-mint)}
.tone3,.tone4{color:var(--color-honey)}
.tone5,.tone6{color:var(--color-rose)}
.signal:not(.tone0) .lamp{background:currentColor}
.unit{justify-content:space-between;border-top:1px solid var(--color-edge);padding-top:14px}
.unit>div:first-child{min-width:0;flex:1 1 125px}
.unit strong{font-weight:600}
.muted{font-size:14px;color:var(--color-muted)}
.unit p{margin-top:3px;font-size:13px}
.actions{gap:8px}
#scene button,#desk label select{font-size:14px;line-height:1.35;border:1px solid var(--color-edge);padding:10px 14px;min-height:40px;max-width:100%;text-align:left}
#scene button:hover{border-color:var(--color-mint)}
#scene button.accent{border-color:transparent}
#desk label{display:grid;gap:6px}
#desk label :is(input,textarea,select){color:var(--color-ink);font-size:15px}
#desk textarea{resize:vertical}
#desk ol{padding-left:23px;line-height:2;margin:0}
.stamp,.dialogue{padding:22px;background:var(--color-night);border-radius:14px;display:grid;gap:10px;min-width:0}
.stamp strong{font-size:clamp(22px,2.2vw,36px);font-weight:550;letter-spacing:-.04em}
.dialogue{overflow:auto;max-height:320px}
.bubble{justify-self:end;max-width:90%;background:var(--color-raised);padding:10px 16px;border-radius:14px 14px 2px 14px;white-space:pre-wrap}
.name{font-size:14px;font-weight:600}
.a0,.v0{--agent:var(--provider-fides)}
.a1,.v1{--agent:var(--provider-eos)}
.a2,.v2{--agent:var(--provider-fatum)}
.name,.vendor h2{color:var(--agent)}
.vendor{background:linear-gradient(155deg,color-mix(in srgb,var(--agent) 9%,var(--color-sheet)),var(--color-sheet) 74%);border-color:color-mix(in srgb,var(--agent) 48%,var(--color-edge))}
.vendor h2{font-size:26px}
.meter{display:grid;gap:6px;margin-top:10px}
progress{width:100%;height:8px;appearance:none;border:none}
progress::-webkit-progress-bar{background:var(--color-edge);border-radius:5px}
progress::-webkit-progress-value{background:var(--agent);border-radius:5px}
.flip[aria-checked=true]{color:var(--color-mint);background:var(--color-night)}
.wave{display:flex;gap:4px;align-items:center;height:116px}
.wave i{background:var(--color-mint);border-radius:3px;flex:1}
.swatch{height:64px;background:linear-gradient(90deg,#071311 33%,#6bf5c7 33% 66%,#ffab87 66%);border-radius:12px}
#pager{justify-content:space-between;border-top:1px solid var(--color-edge);padding-top:10px}
#pager span,#pager button{font-size:13px;color:var(--color-muted)}
.compact .box{gap:9px;padding:14px}
.compact .unit{padding-top:8px}
@media(max-width:960px){
 #desk{width:94%}.triplet{gap:9px}.box{padding:16px}.project{margin-left:0}
 #map{grid-template-columns:repeat(2,1fr)}
 #switch kbd,.window{display:none}
}
@media(max-width:760px){
 .triplet,.pair,.hero{grid-template-columns:minmax(0,1fr)}
 #desk{gap:14px}
 #desk h1{font-size:22px}
 #desk .eyebrow{letter-spacing:.05em}
 #scene,.box,.hero{gap:12px}
 .hero{padding:18px}.halo{width:86px}.hero p{margin-bottom:16px}
 #map{gap:4px}#directory{padding:10px;top:53px;max-height:calc(100dvh - 60px)}
 #directory .bar{top:-10px}
 #map button{font-size:14px;padding:8px}
 #switch{margin-left:4px;padding:7px;gap:4px;font-size:13px}
 #pager>span,#log,#team{display:none}
 #pager button{padding:6px}
 .signal small{margin:0}
 #desk .example select{max-width:119px}
 .actions{gap:5px}#scene button{padding:9px 10px}
}
@media(max-width:410px){#switch svg{display:none}.brand{font-size:16px}#desk .heading{align-items:start}}
'''
