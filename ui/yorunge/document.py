"""Yörünge dokümanı: baş, tasarım değişkenleri, stiller, gövde ve tek betik.

Uzak kaynak yok; yazı tipleri Windows sistem fontlarıdır.
"""
from ui.yorunge.app_js import SCRIPT_DOCUMENT
from ui.yorunge.shell import SHELL_MARKUP
from ui.yorunge.styles import ORBIT_CSS, SUITE_CSS
from ui.yorunge.tokens import TOKENS_CSS

# Satır içi logo için tema renkleri (brand/orbit.svg ve brand/day.svg değerleri).
MARK_CSS = """
:root{--mark-ring:#6bf5c7;--mark-core:#effbf6}
html[data-theme="light"]{--mark-ring:#00654c;--mark-core:#071311}
.brand svg{flex:none}
#leader .core-mark{position:relative;width:27%;height:auto}
.box-stack{display:grid;gap:16px;align-content:start;min-width:0}
#title:focus,#screenTitle:focus{outline:none}
#scene .box>p>b{display:block;font-size:13px;color:var(--color-muted);margin-bottom:4px}
"""

# Gömülü eklenti, temel adres değişimi ve form gönderimi kapalı (eski arayüzden korunan politika).
DOCUMENT_POLICY = "object-src 'none'; base-uri 'none'; form-action 'none'"

DOCUMENT_HEAD = (
    "<!DOCTYPE html>\n"
    '<html lang="tr">\n'
    "<head>\n"
    '<meta charset="utf-8">\n'
    f'<meta http-equiv="Content-Security-Policy" content="{DOCUMENT_POLICY}">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
    "<title>SpeS</title>\n"
)

# Masaüstü camı (core.window_glass): pencere bulanıklığı açıldığında yalnız işaretli sayfa zeminini inceltir.
GLASS_CSS = """
:root[data-desktop-glass="on"] body{background:color-mix(in oklab, var(--color-night) 58%, transparent)}
:root[data-desktop-glass="on"] header{background:color-mix(in oklab, var(--color-night) 72%, transparent)}
@media (prefers-reduced-transparency: reduce){:root[data-desktop-glass="on"] body,:root[data-desktop-glass="on"] header{background:var(--color-night)}}
"""


def build_document() -> str:
    """pywebview'e verilen tam doküman."""
    css = TOKENS_CSS + ORBIT_CSS + SUITE_CSS + MARK_CSS + GLASS_CSS
    return DOCUMENT_HEAD + "<style>\n" + css + "</style>\n</head>\n" + SHELL_MARKUP + SCRIPT_DOCUMENT
