"""Kâğıt tasarım değişkenleri: renk, yazı, ölçü, hareket.

Tasarım: docs/superpowers/specs/2026-12-18-kagit-ui-design.md. Varsayılan Windows temasına uyar
(``data-theme="system"``); koyu eş ``html[data-theme="dark"]``. Masaüstü camı açıkken yalnız zemin
(``--ground``) ve kenar çubuğu (``--side-ground``) hafif saydamlaşır. Yazı tipleri Windows'un kendi yazı tipleridir.
"""

_DARK = r'''
  --bg:#1a1815;--side:#151310;--panel:#221f1a;--raised:#2a2620;--ink:#efe7d9;--muted:#a99f8f;--faint:#857b6c;
  --line:#353028;--line-strong:#4a4338;--accent:#e08a5f;--accent-ink:#1a1815;--accent-soft:#3a2a20;
  --ok:#8fc49f;--ok-soft:#203026;--warn:#e2b25c;--warn-soft:#352a17;--danger:#f08a7a;--danger-soft:#3b211c;
  --bubble:#2a2620;--focus:#e08a5f;--scrim:rgba(0,0,0,.5);--shadow:0 12px 40px rgba(0,0,0,.45);
  --mark-ring:#e08a5f;--mark-core:#efe7d9;
  color-scheme:dark;
'''
# Koyu eş: elle seçilince ya da sistem modunda Windows koyuyken (betik beklemeden).
_DARK_RULES = 'html[data-theme="dark"]{' + _DARK + '}\n@media (prefers-color-scheme:dark){html[data-theme="system"]{' + _DARK + '}}\n'

# Hafif buzlu cam (19 Ara, Ali: "Çok düz ya" → "Cam efekti olabilir aslında"). Yalnız Windows camı
# kabul edince (gui: data-desktop-glass="on") zemin ve kenar çubuğu biraz saydamlaşır; masaüstü
# arkada belli belirsiz görünür. Kartlar, balonlar ve yazı alanları opak kalır (okunaklılık).
_GLASS_DARK = '--ground:rgba(26,24,21,.82);--side-ground:rgba(21,19,16,.74);'
_GLASS_RULES = (
    'html[data-desktop-glass="on"]{--ground:rgba(246,241,231,.8);--side-ground:rgba(239,232,218,.72);}\n'
    'html[data-desktop-glass="on"][data-theme="dark"]{' + _GLASS_DARK + '}\n'
    '@media (prefers-color-scheme:dark){html[data-desktop-glass="on"][data-theme="system"]{' + _GLASS_DARK + '}}\n'
    # Windows'ta "saydamlığı azalt" ya da erişilebilirlik tercihi: zemin yeniden dolu.
    '@media (prefers-reduced-transparency:reduce){html[data-desktop-glass="on"][data-theme]'
    '{--ground:var(--bg);--side-ground:var(--side);}}\n'
)

TOKENS_CSS = r'''
:root{
  --bg:#f6f1e7;--side:#efe8da;--panel:#fbf8f1;--raised:#ffffff;--ink:#1d1a16;--muted:#6b6357;--faint:#8c8273;
  --line:#ddd3c2;--line-strong:#cbbfaa;--accent:#b4532a;--accent-ink:#ffffff;--accent-soft:#f3dfd2;
  --ok:#3d6b4a;--ok-soft:#e1ecdf;--warn:#8a5a12;--warn-soft:#f4e6c9;--danger:#a8321f;--danger-soft:#f6dcd5;
  --bubble:#ece4d4;--focus:#b4532a;--scrim:rgba(29,26,22,.28);--shadow:0 12px 40px rgba(60,45,25,.16);
  --mark-ring:#b4532a;--mark-core:#1d1a16;
  --font-title:"Sitka Display","Sitka Heading","Sitka Text",Georgia,"Times New Roman",serif;
  --font-ui:"Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;
  --font-code:"Cascadia Mono",Consolas,"Courier New",monospace;
  --r-sm:8px;--r:10px;--r-lg:12px;--r-xl:16px;
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;
  --side-w:264px;--col-w:720px;--bar-h:56px;
  --t-fast:120ms;--t:180ms;--ease:cubic-bezier(.2,.7,.2,1);
  color-scheme:light;
}
''' + _DARK_RULES + _GLASS_RULES + r'''
'''
