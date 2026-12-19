"""SpeS dokümanı: baş, Kâğıt değişkenleri, stiller, gövde ve tek betik.

Uzak kaynak yok; yazı tipleri Windows'un kendi yazı tipleridir. Masaüstü camı açıkken (Windows
kabul edince) zemin ve kenar çubuğu hafif saydamlaşır; kartlar ve yazı alanları opak kalır (19 Ara).
"""
from ui.app.app_js import SCRIPT_DOCUMENT
from ui.app.shell import SHELL_MARKUP
from ui.app.styles import APP_CSS
from ui.app.tokens import TOKENS_CSS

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


def build_document() -> str:
    """pywebview'e verilen tam doküman."""
    return DOCUMENT_HEAD + "<style>\n" + TOKENS_CSS + APP_CSS + "</style>\n</head>\n" + SHELL_MARKUP + SCRIPT_DOCUMENT
