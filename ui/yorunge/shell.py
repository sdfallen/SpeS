"""Yörünge gövde işaretlemesi: yalnız sunum. Davranış ``js_core`` ve ekran modüllerindedir.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c, design/screens/index.html.
Prototipe ait örnek durum seçicileri, örnek veriler ve sayfa altı imzası alınmadı.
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

_STROKE = ('fill="none" stroke="currentColor" stroke-linejoin="round" '
           'stroke-linecap="round" stroke-width="1.8"')

SHELL_MARKUP = f"""<body>
{LOGO_SYMBOL}
<header>
  <div class="brand"><svg width="36" height="36" aria-hidden="true"><use href="#spes-mark"/></svg>SpeS</div>
  <button id="switch" aria-expanded="false" aria-controls="directory" title="Tüm ekranlar · Ctrl+K"><svg width="17" height="17" viewBox="0 0 18 18" fill="currentColor" aria-hidden="true"><rect x="1" y="1" width="6" height="6" rx="2"/><rect x="11" y="1" width="6" height="6" rx="2"/><rect x="1" y="11" width="6" height="6" rx="2"/><rect x="11" y="11" width="6" height="6" rx="2"/></svg><span>Menü</span><kbd>Ctrl K</kbd></button>
  <button class="project" id="project" data-go="projects">Proje seç</button>
  <span class="pywebview-drag-region"></span>
  <button id="theme" aria-label="Açık ve koyu tema" title="Temayı değiştir"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="10" cy="10" r="4"/><path d="M10 0v3m0 14v3M0 10h3m14 0h3M3 3l2 2m10 10 2 2M3 17l2-2M15 5l2-2"/></svg></button>
  <button id="help" aria-label="Hareket rehberi" title="Hareket rehberi" hidden>?</button>
  <button id="team" data-go="limits" aria-label="Ekip limitleri" title="Ekip limitleri"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" {_STROKE}><path d="M11 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M1 20a6 6 0 0 1 12 0m2-16a4 4 0 1 1 0 8m1 2q6 0 6 6"/></svg></button>
  <button id="log" aria-label="Olaylar" title="Olaylar"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" {_STROKE}><path d="M3 4v6h6M3 10a9 9 0 1 1 2 8m7-11v5l3 2"/></svg></button>
  <button id="stop"><i></i><span>Durdur</span></button>
  <div class="window"><button data-win="minimize" aria-label="Küçült">−</button><button data-win="toggle_maximize" aria-label="Büyüt veya geri yükle">□</button><button data-win="close" aria-label="Kapat">×</button></div>
</header>
<nav id="directory" hidden aria-label="Tüm ekranlar"><div class="bar"><input type="search" aria-label="Ekran ara" placeholder="Bir ekran veya araç ara…" id="search" autocomplete="off"><button id="fold" aria-label="Menüyü kapat">Esc</button></div><div id="map"></div></nav>
<div id="toast" hidden role="status"></div>
<main id="desk" hidden>
  <div class="heading"><div><div class="eyebrow" id="group"></div><h1 tabindex="-1" id="screenTitle"></h1></div></div>
  <div id="scene"></div>
</main>
<main id="tree">
  <div class="heading"><div><div class="eyebrow" id="treeEyebrow"></div><h1 tabindex="-1" id="title"></h1></div></div>
  <section id="space" aria-label="İş ağacı" aria-describedby="hint">
    <canvas id="wire" aria-hidden="true"></canvas>
    <button id="leader" aria-label="SpeS merkezi. İş ve lider seçimi">
      <svg viewBox="-160 -160 320 320" aria-hidden="true">
        <defs><radialGradient id="light"><stop stop-color="#0d211e"/><stop offset=".68" stop-color="#125644"/><stop offset="1" stop-color="#0b201c" stop-opacity="0"/></radialGradient></defs>
        <circle r="160" fill="url(#light)"/><circle r="151" stroke-dasharray="2 6" fill="none" stroke="#508d79"/>
        <g id="rings" fill="none" stroke="#75ffd1" stroke-width=".94"></g>
        <g fill="#a8ffdf"><circle cx="-151" r="3"/><circle cx="151" r="3"/></g>
      </svg>
      <svg class="core-mark" width="48" height="48" aria-hidden="true"><use href="#spes-mark"/></svg><small id="role">SpeS</small>
    </button>
    <div id="slots"></div>
  </section>
  <div id="notice" role="status" aria-live="polite"></div>
  <div id="hint"><span class="wide">Çekip bırak veya fırlat · Sağ tuşla SpeS’e bağla</span><span class="narrow">Ayırmak için ajana dokun</span></div>
  <section class="ledger" aria-label="İşler ve kanıtlar">
    <div class="bar"><h2>Alt işler</h2><span id="count"></span></div>
    <div id="tasks"></div>
  </section>
  <form id="guide"><button type="button" id="mode"><span>Yönlendir</span></button><input id="guideText" aria-label="Ekibe talimat" placeholder="Ekibe bir not yaz…" maxlength="2000" autocomplete="off"><button class="accent" id="guideSend" aria-label="Gönder"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" {_STROKE}><path d="M12 20V4m-7 7 7-7 7 7"/></svg></button></form>
</main>
<aside id="panel" hidden aria-labelledby="caption">
  <div class="bar"><h2 id="caption"></h2><button id="close" aria-label="Kapat"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" {_STROKE}><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
  <div id="content"></div>
</aside>
"""
