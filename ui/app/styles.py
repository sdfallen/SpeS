"""Kâğıt stilleri: düzen, bileşenler ve Ayarlar bölümlerinin ortak parçaları.

Tasarım: docs/superpowers/specs/2026-12-18-kagit-ui-design.md. Değerler ``tokens.py``
değişkenlerinden gelir; burada ham renk yazılmaz (logo ve tehlike düğmesi hariç).
"""

APP_CSS = r'''
*{box-sizing:border-box}
[hidden]{display:none!important}
html,body{height:100%}
body{margin:0;display:grid;grid-template-columns:var(--side-w) minmax(0,1fr);background:var(--ground,var(--bg));color:var(--ink);
  font:15px/1.55 var(--font-ui);-webkit-font-smoothing:antialiased;overflow:hidden}
button,input,select,textarea{font:inherit;color:inherit}
button{background:none;border:0;cursor:pointer;padding:0}
button,#side,#bar,.seg,summary{user-select:none}
button:disabled{cursor:default;opacity:.5}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:6px}
h1,h2,h3,p{margin:0}
.i{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;flex:none}
.mark{flex:none}

/* ---- kenar çubuğu ---- */
#side{background:var(--side-ground,var(--side));border-right:1px solid var(--line);display:flex;flex-direction:column;gap:var(--s3);padding:var(--s4) var(--s3);min-height:0}
.brand{display:flex;align-items:center;gap:10px;padding:2px 8px 4px;font:600 20px/1 var(--font-title);letter-spacing:-.01em}
#newBtn{display:flex;align-items:center;gap:8px;padding:9px 12px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel);font-weight:500;transition:border-color var(--t-fast)}
#newBtn:hover{border-color:var(--accent)}
.seg{display:grid;grid-template-columns:1fr 1fr;padding:3px;border:1px solid var(--line);border-radius:var(--r);background:var(--panel)}
.seg button{padding:6px 0;border-radius:7px;color:var(--muted);font-size:14px;transition:background var(--t-fast),color var(--t-fast)}
.seg button[aria-pressed="true"]{background:var(--bg);color:var(--ink);box-shadow:0 1px 0 var(--line)}
#convList{flex:1;overflow-x:hidden;overflow-y:auto;display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:1px;margin:0 -4px;padding:0 4px}
#convList .h{font-size:12px;color:var(--faint);padding:12px 10px 4px}
.conv{display:flex;align-items:center;gap:6px;border-radius:var(--r-sm)}
.conv:hover,.conv:focus-within{background:var(--panel)}
.conv[aria-current="true"]{background:var(--panel);box-shadow:inset 2px 0 0 var(--accent)}
.conv .open{flex:1;min-width:0;text-align:left;padding:7px 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:14px}
.conv .more{opacity:0;padding:6px;border-radius:6px;color:var(--muted)}
.conv:hover .more,.conv:focus-within .more{opacity:1}
.conv .more:hover{background:var(--line)}
.side-empty{color:var(--faint);font-size:13px;padding:10px}
.foot{display:grid;gap:1px;border-top:1px solid var(--line);padding-top:var(--s2)}
.foot button{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:var(--r-sm);color:var(--muted);font-size:14px}
.foot button:hover{background:var(--panel);color:var(--ink)}
.foot kbd{margin-left:auto;font:12px var(--font-ui);color:var(--faint)}

/* ---- üst çubuk ---- */
#app{display:grid;grid-template-rows:var(--bar-h) minmax(0,1fr);min-width:0;min-height:0}
#bar{display:flex;align-items:center;gap:10px;padding:0 10px 0 28px;border-bottom:1px solid var(--line);min-width:0}
#title{font:500 16px/1.3 var(--font-ui);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:46%}
#title:focus{outline:none}
.pywebview-drag-region{flex:1;align-self:stretch}
.pill{display:inline-flex;align-items:center;gap:8px;height:32px;padding:0 12px;border:1px solid var(--line);border-radius:999px;font-size:13px;color:var(--muted);white-space:nowrap;transition:border-color var(--t-fast)}
.pill:hover{border-color:var(--line-strong);color:var(--ink)}
#alerts{color:var(--warn);border-color:var(--warn)}
#alerts b{min-width:18px;height:18px;border-radius:9px;background:var(--warn);color:var(--bg);font-size:11px;display:grid;place-items:center;padding:0 5px}
.faces{display:flex}
.face{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font:600 10px var(--font-ui);color:var(--bg);background:var(--muted);border:2px solid var(--bg);margin-left:-6px}
.face:first-child{margin-left:0}
.face.lead{background:var(--accent);color:var(--accent-ink)}
.face.off{background:transparent;color:var(--faint);border:1px dashed var(--faint)}
#stop{display:inline-flex;align-items:center;gap:7px;height:32px;padding:0 14px;border-radius:999px;border:1px solid var(--line);font-size:13px;font-weight:600;color:var(--muted);transition:background var(--t-fast),color var(--t-fast),border-color var(--t-fast)}
#stop i{width:9px;height:9px;border-radius:2px;background:currentColor}
#stop:hover{color:#fff;background:#a8321f;border-color:#a8321f}
#stop.live{color:#fff;background:#a8321f;border-color:#a8321f}
.window{display:flex;margin-left:6px}
.window button{width:38px;height:32px;border-radius:var(--r-sm);color:var(--muted);font-size:16px;display:grid;place-items:center}
.window button:hover{background:var(--panel);color:var(--ink)}
.window button[data-win="close"]:hover{background:#a8321f;color:#fff}

/* ---- konuşma ---- */
#conv{display:grid;grid-template-rows:minmax(0,1fr) auto;min-height:0}
#thread{overflow:auto;padding:var(--s6) var(--s6) var(--s3)}
.col{max-width:var(--col-w);margin:0 auto;display:grid;gap:var(--s5)}
.me{justify-self:end;max-width:82%;background:var(--bubble);padding:10px 16px;border-radius:14px 14px 4px 14px;white-space:pre-wrap;overflow-wrap:anywhere}
.reply{display:grid;gap:6px}
.who{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:var(--muted)}
.who i{width:8px;height:8px;border-radius:50%;background:var(--accent)}
.reply .body{white-space:pre-wrap;overflow-wrap:anywhere}
.reply.err .body{color:var(--danger)}
.conv .run{flex:none;width:8px;height:8px;margin-left:10px;border-radius:50%;background:var(--accent);animation:pulse 1.4s ease-in-out infinite}
.shot{margin-top:var(--s4);gap:8px;border:1px solid var(--line);border-radius:var(--r-lg);background:var(--panel);padding:12px 14px}
.shot[hidden]{display:none}
.shot small{color:var(--muted);font-size:13px;overflow-wrap:anywhere}
.shot-head{display:flex;align-items:baseline;gap:10px}.shot-head .link{margin-left:auto}
.shot-img{padding:0;border:0;background:none;cursor:zoom-in;justify-self:start;max-width:100%}
.shot-img img{display:block;max-width:100%;max-height:220px;border-radius:var(--r-sm);border:1px solid var(--line)}
.shot-big{display:block;max-width:100%;max-height:70vh}
.live{display:grid;gap:6px;border-left:2px solid var(--accent);padding:2px 0 2px 12px;font-size:14px}
.did{list-style:none;margin:0;padding:0;display:grid;gap:4px;color:var(--muted);font-size:14px}
.fold .did{margin-top:8px}
.did li{display:flex;gap:8px;align-items:baseline;overflow-wrap:anywhere}
.did li::before{content:"✓";color:var(--ok)}
.did small,.doing small{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.doing{display:flex;align-items:center;gap:8px;font-weight:500;overflow-wrap:anywhere}
.doing i{flex:none;width:8px;height:8px;border-radius:50%;background:var(--accent);animation:pulse 1.4s ease-in-out infinite}
@keyframes pulse{50%{opacity:.25}}
@media (prefers-reduced-motion:reduce){.doing i{animation:none}}
.fold{color:var(--muted);font-size:14px;border-left:2px solid var(--line);padding-left:12px}
.fold summary{cursor:pointer}
.fold pre{white-space:pre-wrap;font:13px/1.5 var(--font-code);margin:8px 0 0}
.empty{display:grid;justify-items:center;text-align:center;gap:var(--s3);padding-top:10vh}
.empty h2{font:500 36px/1.15 var(--font-title);letter-spacing:-.02em}
.empty p{color:var(--muted);max-width:46ch}
.empty .actions{justify-content:center;margin-top:var(--s2)}
#docks{display:grid;gap:var(--s2);padding:0 var(--s6)}
#docks>*{max-width:var(--col-w);margin:0 auto;width:100%}
.composer{padding:var(--s2) var(--s6) var(--s5)}
.box-in{max-width:var(--col-w);margin:0 auto;border:1px solid var(--line);background:var(--panel);border-radius:var(--r-xl);padding:12px 12px 10px 16px;display:grid;gap:8px;transition:border-color var(--t-fast)}
.box-in:focus-within{border-color:var(--accent)}
.box-in textarea{border:0;background:none;resize:none;outline:none;min-height:48px;max-height:30vh;line-height:1.5}
.box-in textarea::placeholder{color:var(--faint)}
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.chip{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 10px;border-radius:999px;border:1px solid var(--line);font-size:13px;color:var(--muted);background:transparent}
.chip select{border:0;background:transparent;color:var(--ink);font-size:13px;padding:0;cursor:pointer;outline:none}
.chip:hover{border-color:var(--line-strong)}
.files{display:flex;gap:6px;flex-wrap:wrap}
.file{display:inline-flex;align-items:center;gap:6px;padding:3px 4px 3px 10px;border-radius:999px;background:var(--bubble);font-size:13px}
.file button{width:22px;height:22px;border-radius:50%;color:var(--muted)}
.file button:hover{background:var(--line)}
#send{margin-left:auto;width:36px;height:36px;border-radius:var(--r);background:var(--accent);color:var(--accent-ink);display:grid;place-items:center;transition:transform var(--t-fast)}
#send:active{transform:scale(.96)}
.note{font-size:13px;color:var(--muted);padding:0 4px}
.note.err{color:var(--danger)}

/* ---- kartlar (iş, izin, uyarı) ---- */
.card{border:1px solid var(--line);background:var(--panel);border-radius:var(--r-lg);padding:14px 18px;display:grid;gap:10px}
.card-head{display:flex;align-items:center;gap:10px;font-weight:600;min-width:0}
.card-head .grow{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card-head small{font-weight:400;color:var(--muted);font-size:13px}
.tag{font-size:12px;font-weight:600;padding:2px 9px;border-radius:999px;border:1px solid currentColor;white-space:nowrap}
.tag.ok,.ok{color:var(--ok)}.tag.warn,.warn{color:var(--warn)}.tag.no,.no{color:var(--danger)}.tag.muted{color:var(--muted)}
.steps{list-style:none;margin:0;padding:0;display:grid}
.steps li{display:grid;grid-template-columns:18px minmax(0,1fr) auto;gap:10px;align-items:center;padding:7px 0;border-top:1px solid var(--line);font-size:14px}
.steps li:first-child{border-top:0}
.steps li .t{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.steps li small{color:var(--muted);font-size:13px;white-space:nowrap}
.steps li.child{padding-left:16px}
.card .meta{color:var(--muted);font-size:14px}
.blocked{border:1px solid var(--warn);border-radius:var(--r);padding:10px 12px;display:grid;gap:6px;font-size:14px}
.blocked.enter{animation:rise var(--t) var(--ease)}
.blocked p{margin:0}.blocked pre{margin:6px 0 0;white-space:pre-wrap;max-height:160px;overflow:auto;font-size:12px}
.blocked summary{cursor:pointer;color:var(--muted);font-size:13px}

/* ---- düğmeler ---- */
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.btn,.actions>button,#scene button:not(.flip):not(.chip){height:34px;padding:0 14px;border-radius:9px;border:1px solid var(--line);font-size:14px;font-weight:500;background:var(--panel);transition:border-color var(--t-fast),background var(--t-fast)}
.btn:hover,.actions>button:hover,#scene button:not(.flip):not(.chip):hover{border-color:var(--line-strong)}
.accent,.btn.primary,#scene button.accent,.actions>button.accent{background:var(--accent)!important;color:var(--accent-ink)!important;border-color:var(--accent)!important}
.risk,#scene button.risk,.actions>button.risk{color:var(--danger)!important;border-color:color-mix(in srgb,var(--danger) 45%,var(--line))!important}
.risk:hover{background:var(--danger-soft)!important}
.link{color:var(--accent);font-size:14px;font-weight:500}
.link:hover{text-decoration:underline}

/* ---- panel (diyalog ve açılır liste) ---- */
#scrim{position:fixed;inset:0;background:var(--scrim);z-index:20}
#panel{position:fixed;z-index:21;top:calc(var(--bar-h) + 8px);right:16px;width:min(420px,calc(100vw - 32px));max-height:calc(100vh - var(--bar-h) - 24px);overflow:auto;
  background:var(--raised);border:1px solid var(--line);border-radius:var(--r-xl);box-shadow:var(--shadow);padding:16px 18px 18px;animation:rise var(--t) var(--ease)}
#panel.center{top:50%;left:50%;right:auto;transform:translate(-50%,-50%);animation:fade var(--t) var(--ease)}
#panel .bar{display:flex;align-items:center;gap:8px;margin-bottom:6px}
#caption{font:500 19px/1.3 var(--font-title);flex:1}
#close{width:32px;height:32px;border-radius:var(--r-sm);display:grid;place-items:center;color:var(--muted)}
#close:hover{background:var(--panel)}
#content{display:grid;gap:10px}
#content p{line-height:1.5}
#content p b{display:block;font-size:12px;font-weight:600;color:var(--faint);margin-bottom:2px}
#content label{display:grid;gap:6px;font-size:13px;color:var(--muted)}
#content input,#content textarea,#content select{background:var(--bg);border:1px solid var(--line);border-radius:var(--r-sm);padding:9px 12px;color:var(--ink);font-size:14px}
.menu{display:grid;gap:2px;margin:0 -8px}
.menu button{display:flex;align-items:center;gap:10px;text-align:left;padding:9px 10px;border-radius:var(--r-sm);font-size:14px}
.menu button:hover{background:var(--panel)}
.menu button small{margin-left:auto;color:var(--muted);font-size:12px}
.member{display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;padding:8px 0;border-top:1px solid var(--line)}
.member:first-of-type{border-top:0}
.member small{display:block;color:var(--muted);font-size:13px}
@keyframes rise{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}

/* ---- komut paleti ---- */
#directory{position:fixed;z-index:22;top:12vh;left:50%;transform:translateX(-50%);width:min(560px,calc(100vw - 32px));background:var(--raised);border:1px solid var(--line);border-radius:var(--r-xl);box-shadow:var(--shadow);overflow:hidden;animation:fade var(--t-fast) var(--ease)}
#directory .search{display:flex;align-items:center;gap:10px;padding:12px 16px;border-bottom:1px solid var(--line)}
#search{flex:1;border:0;background:none;outline:none;font-size:16px}
#fold{font-size:12px;color:var(--faint);border:1px solid var(--line);border-radius:6px;padding:2px 6px}
#map{max-height:52vh;overflow:auto;padding:6px}
#map h2{font:600 12px var(--font-ui);color:var(--faint);padding:10px 10px 4px}
#map button{display:flex;width:100%;align-items:center;gap:10px;text-align:left;padding:8px 10px;border-radius:var(--r-sm);font-size:14px}
#map button:hover,#map button:focus-visible,#map button.here{background:var(--panel)}
#map button span{margin-left:auto;color:var(--faint);font-size:12px}
#map p{padding:14px;color:var(--muted)}

/* ---- bilgi notu ---- */
#copyBtn{position:fixed;z-index:30;background:var(--raised);color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--r-sm);box-shadow:var(--shadow);padding:7px 14px;font-size:14px}
#copyBtn:hover{border-color:var(--accent)}
#toast{position:fixed;z-index:30;bottom:24px;left:50%;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 16px;border-radius:var(--r);font-size:14px;max-width:min(560px,90vw);animation:fade var(--t) var(--ease)}

/* ---- Ayarlar ---- */
#settingsView{display:grid;grid-template-columns:220px minmax(0,1fr);min-height:0}
#settingsNav{border-right:1px solid var(--line);padding:var(--s5) var(--s3);overflow:auto;display:grid;align-content:start;gap:1px}
#settingsNav h2{font:600 12px var(--font-ui);color:var(--faint);padding:14px 10px 4px}
#settingsNav h2:first-child{padding-top:0}
#settingsNav button{text-align:left;padding:7px 10px;border-radius:var(--r-sm);font-size:14px;color:var(--muted)}
#settingsNav button:hover{background:var(--panel);color:var(--ink)}
#settingsNav button[aria-current="true"]{background:var(--panel);color:var(--ink);box-shadow:inset 2px 0 0 var(--accent)}
#settingsBody{overflow:auto;padding:var(--s5) var(--s6) var(--s7)}
#settingsBody .inner{max-width:820px;display:grid;gap:var(--s4)}
#back{display:inline-flex;align-items:center;gap:6px;color:var(--muted);font-size:14px;justify-self:start}
#back:hover{color:var(--ink)}
#screenTitle{font:500 30px/1.2 var(--font-title);letter-spacing:-.015em}
#screenTitle:focus{outline:none}
#scene{display:grid;gap:var(--s5);min-width:0}
.lead{color:var(--muted);margin-top:-8px;max-width:62ch}
/* Ayarlar tek sütundur: yan yana kutu yok. */
#scene .pair,#scene .triplet{grid-template-columns:minmax(0,1fr)}
.group-wrap{display:grid;gap:8px}
.group-title{font:600 13px var(--font-ui);color:var(--muted);padding:0 4px}
.group{border:1px solid var(--line);background:var(--panel);border-radius:var(--r-lg);overflow:hidden}
.item{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 18px;border-top:1px solid var(--line);flex-wrap:wrap}
.group>.item:first-child,.group>:first-child{border-top:0}
.item-text{flex:1 1 220px;min-width:0;display:grid;gap:2px}
.item-text strong{font-weight:600;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}
.goal{max-height:40vh;overflow:auto;white-space:pre-wrap;font-size:14px;line-height:1.55;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:var(--r-sm);padding:10px 12px}
.item-text small{color:var(--muted);font-size:13px;line-height:1.45}
.item .actions{flex:none}
.item-note{padding:12px 18px;color:var(--muted);font-size:14px;border-top:1px solid var(--line)}
.item-form{display:grid;gap:10px;padding:14px 18px;border-top:1px solid var(--line)}
.bars{display:grid;grid-template-columns:auto 1fr;gap:4px 10px;align-items:center;margin-top:6px;font-size:12px;color:var(--muted)}
.bars progress{height:5px}
.more{border:1px solid var(--line);border-radius:var(--r-lg);background:var(--panel)}
.more>summary{cursor:pointer;padding:12px 18px;font-size:14px;font-weight:500;color:var(--muted);list-style:none}
.more>summary::before{content:"▸ ";color:var(--faint)}
.more[open]>summary::before{content:"▾ "}
.more-body{display:grid;gap:12px;padding:0 18px 16px}
#scene .signal.tone0,#scene .signal.tone1{font-size:13px}
.group>.item.sub{padding-left:34px;background:color-mix(in srgb,var(--side) 35%,transparent)}
#scene .box>h2{font:600 15px/1.3 var(--font-ui)}
.box>.item{padding:10px 0;border-top:1px solid var(--line)}
.box>h2+.item,.box>p+.item{border-top:0}

/* Ayarlar bölümlerinin ortak parçaları (bölüm modülleri bu sınıfları kullanır) */
.signal{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--muted)}
.signal strong{font-weight:500}
.signal small{margin-left:auto;color:var(--ok)}
.lamp{width:8px;height:8px;border-radius:50%;border:1.5px solid currentColor}
.signal:not(.tone0) .lamp{background:currentColor}
.tone2,.tone7{color:var(--ok)}.tone3,.tone4{color:var(--warn)}.tone5,.tone6{color:var(--danger)}.tone1{color:var(--muted)}
.box{border:1px solid var(--line);background:var(--panel);border-radius:var(--r-lg);padding:18px 20px;display:grid;gap:12px;align-content:start;min-width:0;overflow-wrap:anywhere}
.box>h2{font:500 19px/1.3 var(--font-title)}
.box>button,.box>a{justify-self:start}
.box p{line-height:1.55}
.box>p>b,.box p>b{display:block;font-size:12px;font-weight:600;color:var(--faint);margin-bottom:2px}
.muted{color:var(--muted);font-size:14px}
.pair,.triplet,.box-stack{display:grid;gap:var(--s4);align-items:start;min-width:0}
.pair{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)}
.triplet{grid-template-columns:repeat(3,minmax(0,1fr))}
.unit{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-top:1px solid var(--line);padding-top:12px}
.unit>div:first-child{flex:1 1 160px;min-width:0}
.unit strong{font-weight:600}
.unit p{margin-top:2px;font-size:13px}
.proof{font-size:13px;font-weight:600}
.proof.yes{color:var(--ok)}
.stamp{background:var(--bg);border-radius:var(--r);padding:14px 16px;display:grid;gap:4px}
.stamp>span{font:600 11px var(--font-ui);letter-spacing:.06em;color:var(--faint)}
.stamp strong{font:500 24px/1.2 var(--font-title)}
.vendor h2{color:var(--ink)}
.meter{display:grid;gap:6px}
progress{width:100%;height:6px;appearance:none;border:0;border-radius:3px;overflow:hidden}
progress::-webkit-progress-bar{background:var(--line)}
progress::-webkit-progress-value{background:var(--accent)}
.flip{min-width:64px;height:30px;padding:0 12px;border-radius:999px;border:1px solid var(--line);font-size:13px;color:var(--muted);background:var(--bg)}
.flip[aria-checked="true"]{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}
#scene label{display:grid;gap:6px;font-size:13px;color:var(--muted)}
#scene label.check,#content label.check{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--ink);cursor:pointer}
label.check input{width:16px;height:16px;accent-color:var(--accent);margin:0}
#scene input:not([type=checkbox]),#scene textarea,#scene select{background:var(--bg);border:1px solid var(--line);border-radius:var(--r-sm);padding:9px 12px;color:var(--ink);font-size:14px;max-width:100%}
#scene textarea{resize:vertical}
#scene pre{white-space:pre-wrap;font:12px/1.5 var(--font-code);margin:0}
.hero{display:grid;grid-template-columns:auto 1fr;gap:var(--s5);align-items:center;border:1px solid var(--line);background:var(--panel);border-radius:var(--r-lg);padding:var(--s5)}
.hero h2{font:500 30px/1.15 var(--font-title);margin:4px 0}
.hero .eyebrow{font:600 11px var(--font-ui);letter-spacing:.08em;color:var(--accent)}
.signature-mark{font:600 11px var(--font-ui);letter-spacing:.08em;color:var(--faint)}

/* ---- dar pencere ---- */
@media (max-width:860px){
  body{grid-template-columns:minmax(0,1fr)}
  #side{display:none}
  body.side-open #side{display:flex;position:fixed;inset:0 auto 0 0;width:min(300px,86vw);z-index:25;box-shadow:var(--shadow);background:var(--side)}
  #menuBtn{display:grid!important}
  #bar{padding-left:10px}
  #title{max-width:40%}
  .pill span.lbl{display:none}
  #thread,#docks,.composer{padding-left:var(--s4);padding-right:var(--s4)}
  #settingsView{grid-template-columns:minmax(0,1fr)}
  #settingsNav{display:none}
  #settingsBody{padding:var(--s4)}
  .pair,.triplet,.hero{grid-template-columns:minmax(0,1fr)}
  .window{display:none}
}
#menuBtn{display:none;width:34px;height:34px;border-radius:var(--r-sm);place-items:center;color:var(--muted)}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
'''
