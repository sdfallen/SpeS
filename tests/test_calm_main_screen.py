"""Calm main screen (13 Dec 2026, Ali): sidebar tools, "Kime" picker, team panel limits."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from ui.app_js import APPLICATION_JS
from ui.shell import SHELL_MARKUP

ROOT = Path(__file__).resolve().parents[1]


def _js(start: str, end: str) -> str:
    return APPLICATION_JS[APPLICATION_JS.index(start):APPLICATION_JS.index(end)]


def _node(code: str):
    return subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=15)


class CalmMarkupTests(unittest.TestCase):
    def test_rail_tools_live_in_the_sidebar(self):
        self.assertNotIn('class="app-rail', SHELL_MARKUP)
        sidebar = SHELL_MARKUP[SHELL_MARKUP.index('<aside class="sidebar"'):SHELL_MARKUP.index('<main class="main')]
        for element_id in ("btnNewChat", "btnCommand", "btnSelfDiagnostics", "btnPanels", "orbCore"):
            self.assertIn(f'id="{element_id}"', sidebar)
        # Second pass (Ali, 13 Dec): the sidebar keeps only chats and four links; the agent list,
        # the work panel, the repair plan and the cleanup button live in Ayarlar.
        tools = SHELL_MARKUP[SHELL_MARKUP.index('<aside class="inspector"'):SHELL_MARKUP.index('<aside class="preview-pane"')]
        for element_id in ("agentConnections", "btnPreview", "btnRepairPlan", "btnDeleteProjectChats"):
            self.assertNotIn(f'id="{element_id}"', sidebar)
            self.assertIn(f'id="{element_id}"', tools)
        composer = SHELL_MARKUP[SHELL_MARKUP.index('id="recipientPicker"'):SHELL_MARKUP.index('id="btnSend"')]
        self.assertNotIn("Onarım planı", composer)
        topbar = SHELL_MARKUP[SHELL_MARKUP.index('<header class="topbar'):SHELL_MARKUP.index('</header>')]
        self.assertIn('id="btnSidebar"', topbar)
        self.assertIn('id="btnTeamPanel"', topbar)

    def test_kime_offers_exactly_the_agent_buttons(self):
        menu = SHELL_MARKUP[SHELL_MARKUP.index('id="recipientMenu"'):SHELL_MARKUP.index('id="agentSegGroup"')]
        recipients = re.findall(r'data-recipient="([a-z]+)"', menu)
        segs = re.findall(r'class="agent-seg-btn[^"]*" data-agent="([a-z]+)"', SHELL_MARKUP)
        self.assertEqual(sorted(recipients), sorted(segs))
        self.assertIn("<b>Ekip</b>", menu)

    def test_each_agent_shows_the_two_windows_apart(self):
        for lane in ("Codex", "Claude", "Agy"):
            block = re.search(rf'id="lane{lane}Limits".*?</div></div>', SHELL_MARKUP, re.S)
            self.assertIsNotNone(block, lane)
            self.assertIn('data-window="five_hour"', block.group(0))
            self.assertIn("5 saatlik hak", block.group(0))
            self.assertIn('data-window="week"', block.group(0))
            self.assertIn("Haftalık hak", block.group(0))

    def test_team_panel_docks_only_with_room_and_the_compact_window_keeps_its_picker(self):
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        calm = css[css.index("Calm main screen (13 Dec 2026, Ali)"):]
        self.assertIn("@container (min-width: 820px)", calm)
        self.assertIn("body.compact .recipient { display: none; }", calm)
        self.assertIn('body.team-hidden .lane-col, body.team-hidden .team-head { display: none; }', calm)
        # The topbar has no room for the team button at 820px and below (window controls clipped at 780px).
        self.assertIn("@container (max-width: 820px) { .team-panel-btn { display: none; } }", calm)


class CalmSecondPassTests(unittest.TestCase):
    """Ali, 13 Dec: "Hâlâ öncekine benziyor ve çok karmaşık." The old parts leave the main screen."""

    def test_technical_details_and_expired_alerts_stay_out_of_sight(self):
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        second = css[css.index("Calm main screen, second pass"):]
        self.assertIn("body:not(.detail-technical) .msg-technical { display: none; }", second)
        self.assertIn('.chat:not(.show-old-alerts) > .msg[data-old-alert="1"] { display: none; }', second)
        messages = (ROOT / "ui" / "js_messages.py").read_text(encoding="utf-8")
        self.assertIn("details.className = 'technical-details msg-technical'", messages)
        self.assertIn("syncOldAlertsBar();", messages)
        chat = (ROOT / "ui" / "js_chat.py").read_text(encoding="utf-8")
        self.assertEqual(chat.count("classList.toggle('detail-technical'"), 2)

    def test_team_cards_keep_ekipte_behind_the_gear_and_the_tab_says_is(self):
        self.assertIn('data-space="work" id="spaceTabWork" aria-selected="true" title="İş: görevler, dosyalar ve bilgisayar kontrolü">İş</button>', SHELL_MARKUP)
        self.assertNotIn("Kime yazarsan o cevaplar", SHELL_MARKUP)
        self.assertEqual(SHELL_MARKUP.count('<small class="lane-limits-none">Limit bilgisi yok</small>'), 3)
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        second = css[css.index("Calm main screen, second pass"):]
        self.assertIn('.crew[data-focus="collaboration"] .lane-col[data-settings="open"] .team-toggle { display: inline-flex; }', second)


class SoftGlassTests(unittest.TestCase):
    """Ali, 13 Dec: corners too heavy, add a little transparency."""

    def test_light_corners_and_frosted_panels_with_solid_fallbacks(self):
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        glass = css[css.index("Softer corners and frosted glass"):]
        self.assertIn("--r-md: 8px;", glass)
        self.assertIn("--r-xl: 12px;", glass)
        self.assertNotIn("999px", glass)
        self.assertIn("backdrop-filter: blur(18px)", glass)
        self.assertIn("body.low-spec .sidebar, body.low-spec .inspector, body.low-spec .composer { background: var(--surface-1); }", glass)
        self.assertIn("@media (prefers-reduced-transparency: reduce)", glass)


    def test_sidebar_and_team_panel_float_as_glass_cards(self):
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        floating = css[css.index("Floating glass panels"):]
        self.assertIn("border-radius: var(--panel-r);", floating)
        self.assertIn(".stage::before {", floating)
        self.assertIn("backdrop-filter: blur(22px)", floating)
        self.assertIn(".topbar { border-bottom: 0; }", floating)
        self.assertIn("body.low-spec .stage::before", floating)


class WorkScreenAsDesignedTests(unittest.TestCase):
    """14 Dec 2026 (Ali, with the design picture): step card, short replies, notices under the bell."""

    def setUp(self):
        self.css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")

    def test_notices_wait_in_the_tray_not_over_the_chat(self):
        topbar = SHELL_MARKUP[SHELL_MARKUP.index('<header class="topbar'):SHELL_MARKUP.index('</header>')]
        self.assertIn('id="btnNotices"', topbar)
        self.assertIn('id="noticeCount"', topbar)
        tray = SHELL_MARKUP[SHELL_MARKUP.index('id="noticeTray"'):SHELL_MARKUP.index('id="noticeEmpty"')]
        dock = SHELL_MARKUP[SHELL_MARKUP.index('<div class="dock">'):SHELL_MARKUP.index('id="composer"')]
        for element_id in ("envHealth", "resumeCard", "securityBanner", "writerRecoveryPanel", "repairChip"):
            with self.subTest(element_id=element_id):
                self.assertEqual(SHELL_MARKUP.count(f'id="{element_id}"'), 1)
                self.assertIn(f'id="{element_id}"', tray)
                self.assertNotIn(f'id="{element_id}"', dock)
        # Stop controls never move into a tray.
        self.assertNotIn('id="btnCancel"', tray)
        self.assertNotIn('id="btnDesktopTaskStop"', tray)
        self.assertIn('.notice-tray { position: absolute;', self.css)
        self.assertIn('.notice-tray[hidden] { display: none; }', self.css)
        self.assertIn("document.getElementById?.('noticeTrayList')", APPLICATION_JS)

    @unittest.skipUnless(shutil.which("node"), "node")
    def test_bell_counts_visible_notices_and_ignores_expired_ones(self):
        code = r"""
const assert=require('node:assert/strict');
const mk=(id,tone,hidden)=>({id,hidden,dataset:{},querySelector:()=>tone?{dataset:{tone}}:null});
const list={children:[mk('envHealth','warn',false),mk('resumeCard','info',false),mk('securityBanner','fail',true)],
  querySelector:()=>null};
const btn={dataset:{},title:'',attrs:{},listeners:{},classList:{_s:new Set(),toggle(c,on){on?this._s.add(c):this._s.delete(c)},remove(c){this._s.delete(c)},contains(c){return this._s.has(c)}},
  addEventListener(t,f){this.listeners[t]=f},setAttribute(k,v){this.attrs[k]=v},contains:()=>false,focus(){}};
const tray={hidden:true,contains:()=>false};const count={hidden:true,textContent:''};const empty={hidden:false};
const els={btnNotices:btn,noticeTray:tray,noticeTrayList:list,noticeCount:count,noticeEmpty:empty};
global.document={getElementById:id=>els[id]||null,addEventListener(){},documentElement:{}};
global.getComputedStyle=()=>({display:'block'});
""" + _js("  const noticeBtn = document.getElementById('btnNotices');", "  syncNotices();\n") + r"""
syncNotices();
assert.equal(btn.dataset.count,'2');assert.equal(btn.dataset.tone,'warn');assert.equal(count.textContent,'2');
assert.equal(count.hidden,false);assert.equal(empty.hidden,true);assert.ok(btn.classList.contains('has-new'));
list.children[2].hidden=false;syncNotices();
assert.equal(btn.dataset.count,'3');assert.equal(btn.dataset.tone,'fail');
btn.listeners.click({stopPropagation(){}});assert.equal(tray.hidden,false);assert.ok(!btn.classList.contains('has-new'));
list.children.push({hidden:false,dataset:{quiet:'1'},querySelector:()=>null});   // expired alerts: listed, not counted
syncNotices();assert.equal(btn.dataset.count,'3');
for(const c of list.children)c.hidden=true;syncNotices();
assert.equal(count.hidden,true);assert.equal(btn.dataset.tone,'');
"""
        result = _node(code)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_step_card_and_short_reply_styles(self):
        layer = self.css[self.css.index("Work screen as designed (14 Dec 2026"):]
        for rule in ('.step-card {', '.agent-step[data-state="now"]', 'animation: spes-step-spin 1s linear infinite',
                     '.agent-step-ck', '.agent-step.is-new', '.msg-more > summary',
                     'body:not(.detail-technical) .msg-state-note { display: none; }',
                     'body.low-spec .step-card .agent-live-gem::before { animation: none;'):
            with self.subTest(rule=rule):
                self.assertIn(rule, layer)
        self.assertIn("'Devamını göster'", APPLICATION_JS)

    def test_replies_are_signed_with_the_agent_name(self):
        self.assertIn("const TEAM_PERSONA = {claude: 'Fatum', codex: 'Fides', antigravity: 'Eos'};", APPLICATION_JS)
        self.assertNotIn("'ANTIGRAVITY'", APPLICATION_JS)


class ShortReplyInstructionTests(unittest.TestCase):
    def test_short_mode_keeps_code_lists_and_steps_out_of_the_main_reply(self):
        from core.response_style import communication_instruction, closing_reminder, DETAIL_MARKER
        text = communication_instruction("short")
        self.assertIn("programcı olmayan biri okuyacak", text)
        self.assertIn("saatli adım kartında", text)
        self.assertIn(DETAIL_MARKER, closing_reminder("short"))
        self.assertEqual(closing_reminder("technical"), "")
        self.assertEqual(closing_reminder("short", "kapsamlı rapor hazırla"), "")


@unittest.skipUnless(shutil.which("node"), "node")
class CalmBehaviourTests(unittest.TestCase):
    def test_limit_panel_shows_each_window_with_its_own_reset(self):
        code = r'''
const assert=require('node:assert/strict');
function row(win){
  const val={textContent:''}, bar={style:{}}, note={textContent:''};
  return {dataset:{window:win}, querySelector:s=>s==='.lane-limit-val'?val:s==='.lane-limit-bar i'?bar:note, val, bar, note};
}
const panels={};
for (const id of ['laneCodexLimits','laneClaudeLimits','laneAgyLimits']) {
  const rows=[row('five_hour'),row('week')];
  panels[id]={dataset:{}, rows, querySelectorAll:()=>rows};
}
const document={getElementById:id=>panels[id]||null};
''' + _js("  const LIMIT_PANELS =", "  async function refreshAgentLimits()") + r'''
const now=new Date(2026,11,13,15,0);
const today=new Date(2026,11,13,18,40).getTime()/1000;
const later=new Date(2026,11,16,9,0).getTime()/1000;
renderLimitPanel('codex',{five_hour:62,week:34,resets_at:today,week_resets_at:later,source:'codex-session',state:'ok'},now);
const [five,week]=panels.laneCodexLimits.rows;
assert.equal(five.val.textContent,'%62'); assert.equal(five.bar.style.width,'62%');
assert.match(five.note.textContent,/^Yenilenir: bugün 18:40$/);
assert.equal(week.val.textContent,'%34');
assert.match(week.note.textContent,/^Yenilenir: /); assert.doesNotMatch(week.note.textContent,/bugün|yarın/);
renderLimitPanel('claude',{five_hour:85,week:10,resets_at:today*1000,source:'claude-stream',state:'warn'},now);
const [cfive,cweek]=panels.laneClaudeLimits.rows;
assert.equal(cfive.dataset.state,'warn'); assert.match(cfive.note.textContent,/^Az kaldı\. Yenilenir: bugün 18:40$/);
assert.equal(cweek.note.textContent,'Yenilenme saati bilinmiyor.');
renderLimitPanel('antigravity',{source:'unavailable',state:'unknown'},now);
const [afive,aweek]=panels.laneAgyLimits.rows;
assert.equal(afive.val.textContent,'—'); assert.equal(afive.note.textContent,'Bu ajan limit bilgisi vermiyor.');
assert.equal(aweek.note.textContent,'');
// One short line instead of two empty bars (second pass, Ali 13 Dec).
assert.equal(panels.laneAgyLimits.dataset.source,'none');
renderLimitPanel('antigravity',{five_hour:20,week:5,source:'agy',state:'ok'},now);
assert.equal(panels.laneAgyLimits.dataset.source,undefined);
'''
        result = _node(code)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_kime_presses_the_agent_button_and_follows_it(self):
        code = r'''
const assert=require('node:assert/strict');
function el(extra){return Object.assign({dataset:{},attrs:{},listeners:{},hidden:false,disabled:false,title:'',textContent:'',
  setAttribute(k,v){this.attrs[k]=String(v);}, addEventListener(t,f){this.listeners[t]=f;}, focus(){}, contains(){return false;}},extra);}
const segs={antigravity:el({classList:{contains:()=>false}}),codex:el({}),claude:el({disabled:true,title:'Hesaplar ve CLI kurulumu'}),collaboration:el({})};
let active='antigravity';
for (const [agent,b] of Object.entries(segs)) { b.dataset.agent=agent; b.click=()=>{active=agent;}; }
const items=['antigravity','codex','claude','collaboration'].map(r=>{const i=el({});i.dataset.recipient=r;return i;});
const menu=el({hidden:true, querySelectorAll:()=>items});
const picker=el({}), button=el({}), name=el({});
const docListeners={};
const document={
  getElementById:id=>({recipientPicker:picker,btnRecipient:button,recipientMenu:menu,recipientName:name,agentSegGroup:null})[id]||null,
  querySelector:sel=>{ if(sel==='.agent-seg-btn.active') return segs[active]; const m=sel.match(/data-agent="([a-z]+)"/); return m?segs[m[1]]:null; },
  addEventListener:(t,f)=>{docListeners[t]=f;}
};
const MutationObserver=undefined;
''' + _js("  const recipientPicker = document.getElementById('recipientPicker');", "  document.getElementById('btnWinMinimize')") + r'''
assert.equal(name.textContent,'Eos'); assert.equal(picker.dataset.agent,'antigravity');
assert.equal(items[2].disabled,true); assert.equal(items[2].title,'Hesaplar ve CLI kurulumu');
button.listeners.click({stopPropagation(){}});
assert.equal(menu.hidden,false); assert.equal(button.attrs['aria-expanded'],'true');
items[3].listeners.click();
assert.equal(active,'collaboration'); assert.equal(name.textContent,'Ekip'); assert.equal(menu.hidden,true);
assert.equal(items[3].attrs['aria-checked'],'true'); assert.equal(items[0].attrs['aria-checked'],'false');
items[2].listeners.click();
assert.equal(active,'collaboration');
'''
        result = _node(code)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
