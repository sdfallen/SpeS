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
#scene .box>p>b{display:block;font-size:13px;color:var(--color-muted);margin-bottom:4px}
"""

HEAD = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SpeS</title>
<style>
"""


def build_document() -> str:
    """pywebview'e verilen tam doküman."""
    css = TOKENS_CSS + ORBIT_CSS + SUITE_CSS + MARK_CSS
    return HEAD + css + "</style>\n</head>\n" + SHELL_MARKUP + SCRIPT_DOCUMENT
