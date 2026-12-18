"""Yörünge uygulama betiğinin sıralı birleşimi; GUI veya sağlayıcı içe aktarmaz."""

from ui.app.js_core import JAVASCRIPT as CORE
from ui.app.js_orbit import JAVASCRIPT as ORBIT
from ui.app.js_tree import JAVASCRIPT as TREE
from ui.app.js_chat import JAVASCRIPT as CHAT
from ui.app.js_start import JAVASCRIPT as START
from ui.app.js_setup import JAVASCRIPT as SETUP
from ui.app.js_work import JAVASCRIPT as WORK
from ui.app.js_tools import JAVASCRIPT as TOOLS
from ui.app.js_misc import JAVASCRIPT as MISC

SCRIPT_PARTS = (CORE, ORBIT, TREE, CHAT, START, SETUP, WORK, TOOLS, MISC)
APPLICATION_JS = "".join(SCRIPT_PARTS)
SCRIPT_DOCUMENT = "<script>" + APPLICATION_JS + "</script>\n</body>\n</html>\n"
