"""Yörünge uygulama betiğinin sıralı birleşimi; GUI veya sağlayıcı içe aktarmaz."""

from ui.yorunge.js_core import JAVASCRIPT as CORE
from ui.yorunge.js_orbit import JAVASCRIPT as ORBIT
from ui.yorunge.js_tree import JAVASCRIPT as TREE

SCRIPT_PARTS = (CORE, ORBIT, TREE)
APPLICATION_JS = "".join(SCRIPT_PARTS)
SCRIPT_DOCUMENT = "<script>" + APPLICATION_JS + "</script>\n</body>\n</html>\n"
