"""Kâğıt gövde işaretlemesi: yalnız sunum. Davranış ``js_*`` modüllerindedir.

İki yüzey: Konuşma (#conv) ve Ayarlar (#settingsView). Tasarım:
docs/superpowers/specs/2026-12-18-kagit-ui-design.md.
"""

# İki elipsli logo bir kez tanımlanır, <use> ile çoğaltılır. Renkler temadan gelir.
LOGO_SYMBOL = (
    '<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
    '<symbol id="spes-mark" viewBox="0 0 48 48">'
    '<g fill="none" stroke-width="5.3" style="stroke:var(--mark-ring)">'
    '<ellipse cx="24" cy="24" rx="22.4" ry="10.4" transform="rotate(40 24 24)"/>'
    '<ellipse cx="24" cy="24" rx="22.4" ry="10.4" transform="rotate(-40 24 24)"/></g>'
    '<circle cx="24" cy="24" r="4.25" style="fill:var(--mark-core)"/></symbol></svg>'
)

_I = 'class="i" viewBox="0 0 24 24" aria-hidden="true"'

SHELL_MARKUP = f"""<body>
{LOGO_SYMBOL}
<aside id="side" aria-label="Konuşmalar">
  <div class="brand"><svg class="mark" width="28" height="28" aria-hidden="true"><use href="#spes-mark"/></svg>SpeS</div>
  <button id="newBtn" type="button"><svg {_I}><path d="M12 5v14M5 12h14"/></svg><span>Yeni sohbet</span></button>
  <div class="seg" id="space" role="group" aria-label="Alan">
    <button type="button" data-space="chat" aria-pressed="true">Sohbet</button>
    <button type="button" data-space="work" aria-pressed="false">İş</button>
  </div>
  <nav id="convList" aria-label="Konuşma listesi"></nav>
  <div class="foot">
    <button type="button" id="searchBtn"><svg {_I}><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>Ara<kbd>Ctrl K</kbd></button>
    <button type="button" id="settingsBtn"><svg {_I}><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>Ayarlar</button>
  </div>
</aside>
<div id="app">
  <header id="bar">
    <button type="button" id="menuBtn" aria-label="Konuşmalar"><svg {_I}><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
    <h1 id="title" tabindex="-1">SpeS</h1>
    <span class="pywebview-drag-region"></span>
    <button type="button" class="pill" id="alerts" hidden aria-label="Bekleyenler"><b id="alertCount">0</b><span class="lbl">Bekliyor</span></button>
    <button type="button" class="pill" id="teamPill" aria-label="Ekip"><span class="faces" id="faces"></span><span class="lbl" id="teamText">Ekip</span></button>
    <button type="button" id="stop"><i></i><span>Durdur</span></button>
    <div class="window"><button type="button" data-win="minimize" aria-label="Küçült">&#8211;</button><button type="button" data-win="toggle_maximize" aria-label="Büyüt veya geri yükle">&#9633;</button><button type="button" data-win="close" aria-label="Kapat">&#215;</button></div>
  </header>
  <main id="conv">
    <section id="thread" aria-label="Mesajlar"><div class="col" id="messages" aria-live="polite"></div><div class="col shot" id="shot" hidden></div></section>
    <div>
      <div id="docks"></div>
      <div class="composer">
        <div class="box-in">
          <div class="files" id="files"></div>
          <textarea id="draft" rows="2" placeholder="Ekibe yaz…" aria-label="Mesaj"></textarea>
          <div class="tools">
            <label class="chip">Kime <select id="recipient" aria-label="Kime"></select></label>
            <label class="chip" id="permChip" hidden>Yetki <select id="perm" aria-label="Yetki"></select></label>
            <button type="button" class="chip" id="attach" aria-label="Dosya ekle"><svg {_I}><path d="m21 12-8.5 8.5a5 5 0 0 1-7-7L14 5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4L15.5 8"/></svg></button>
            <button type="button" id="send" aria-label="Gönder"><svg {_I}><path d="M12 19V5M5 12l7-7 7 7"/></svg></button>
          </div>
        </div>
        <p class="note" id="note" role="status"></p>
      </div>
    </div>
  </main>
  <main id="settingsView" hidden>
    <nav id="settingsNav" aria-label="Ayarlar bölümleri"></nav>
    <section id="settingsBody"><div class="inner">
      <button type="button" id="back"><svg {_I}><path d="m15 18-6-6 6-6"/></svg>Konuşmaya dön</button>
      <h1 id="screenTitle" tabindex="-1"></h1>
      <p id="screenLead" class="lead"></p>
      <div id="scene"></div>
    </div></section>
  </main>
</div>
<div id="scrim" hidden></div>
<aside id="panel" hidden role="dialog" aria-labelledby="caption">
  <div class="bar"><h2 id="caption"></h2><button type="button" id="close" aria-label="Kapat"><svg {_I}><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
  <div id="content"></div>
</aside>
<div id="directory" hidden role="dialog" aria-label="Ara">
  <div class="search"><svg {_I}><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input type="search" id="search" placeholder="Konuşma ya da ayar ara…" autocomplete="off" aria-label="Ara"><button type="button" id="fold">Esc</button></div>
  <div id="map"></div>
</div>
<button type="button" id="copyBtn" hidden>Kopyala</button>
<div id="toast" hidden role="status"></div>
"""
