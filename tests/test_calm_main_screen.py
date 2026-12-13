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
        for element_id in ("btnNewChat", "btnCommand", "btnSelfDiagnostics", "btnPreview", "btnPanels", "orbCore"):
            self.assertIn(f'id="{element_id}"', sidebar)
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
