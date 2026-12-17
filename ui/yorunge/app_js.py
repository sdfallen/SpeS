"""Yörünge uygulama betiğinin sıralı birleşimi; GUI veya sağlayıcı içe aktarmaz."""

from ui.yorunge.js_core import JAVASCRIPT as CORE

SCRIPT_PARTS = (CORE,)
APPLICATION_JS = "".join(SCRIPT_PARTS)
SCRIPT_DOCUMENT = "<script>" + APPLICATION_JS + "</script>\n</body>\n</html>\n"
