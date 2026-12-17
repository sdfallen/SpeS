"""Yörünge uygulama betiğinin sıralı birleşimi; GUI veya sağlayıcı içe aktarmaz."""

from ui.yorunge.js_core import JAVASCRIPT as CORE
from ui.yorunge.js_orbit import JAVASCRIPT as ORBIT
from ui.yorunge.js_tree import JAVASCRIPT as TREE
from ui.yorunge.js_chat import JAVASCRIPT as CHAT
from ui.yorunge.js_start import JAVASCRIPT as START
from ui.yorunge.js_setup import JAVASCRIPT as SETUP
from ui.yorunge.js_work import JAVASCRIPT as WORK
from ui.yorunge.js_tools import JAVASCRIPT as TOOLS
from ui.yorunge.js_misc import JAVASCRIPT as MISC

SCRIPT_PARTS = (CORE, ORBIT, TREE, CHAT, START, SETUP, WORK, TOOLS, MISC)
APPLICATION_JS = "".join(SCRIPT_PARTS)
SCRIPT_DOCUMENT = "<script>" + APPLICATION_JS + "</script>\n</body>\n</html>\n"
