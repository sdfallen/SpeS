"""Yörünge Sohbet ve Yeni iş: iş başlatma yalnız Yeni iş ekranında, yazma onaylı."""
import json
import re
import unittest

from tests.test_ui_shell import NODE, run_node
from ui.app.app_js import APPLICATION_JS, SCRIPT_PARTS
from ui.app.js_chat import JAVASCRIPT as CHAT_JS
from ui.app.js_start import JAVASCRIPT as START_JS


class StaticRuleTests(unittest.TestCase):
    def test_chat_never_routes_work(self):
        self.assertNotIn("coordination_route", CHAT_JS)
        owners = [part for part in SCRIPT_PARTS if "coordination_route" in part]
        self.assertEqual(owners, [START_JS])

    def test_chat_sends_read_only(self):
        sends = re.findall(r"call\('chat_send',\s*\[([^\]]*)\]", CHAT_JS)
        self.assertTrue(sends)
        for args in sends:
            self.assertIn("false, false, 'read-only'", args)

    def test_messages_render_as_text(self):
        for js in (CHAT_JS, START_JS):
            self.assertNotIn("innerHTML", js)
            self.assertNotIn("insertAdjacentHTML", js)

    def test_work_space_alone_routes_through_start_work(self):
        # Sohbet alanı salt okuma chat_send; iş yönlendirmesi yalnız İş alanından, js_start üzerinden.
        self.assertIn("SpeS.register('chat'", APPLICATION_JS)
        self.assertNotIn("SpeS.register('start'", APPLICATION_JS)
        branch = CHAT_JS[CHAT_JS.index("      if (work) {\n        // İş alanı"):]
        branch = branch[:branch.index("      } else {")]
        self.assertIn("SpeS.startWork(", branch)
        self.assertEqual(CHAT_JS.count("SpeS.startWork("), 1)
        self.assertIn("if (plan.confirm) { SpeS.confirm(", CHAT_JS)


@unittest.skipUnless(NODE, "node gerekli")
class ChatBehaviourTests(unittest.TestCase):
    def test_message_view_names_agents_and_keeps_text(self):
        r = run_node("""return [
          SpeS.messageView({id:'1',role:'user',content:'<b>merhaba</b>'}),
          SpeS.messageView({id:'2',role:'assistant',sender:'codex',content:'yanıt'}),
          SpeS.messageView({id:'3',role:'assistant',sender:'spes',status:'failed',content:''}),
          SpeS.messageView({id:'4',role:'assistant',sender:'antigravity',status:'running',content:''})];""")
        self.assertEqual(r[0], {"id": "1", "kind": "user", "name": "Sen", "text": "<b>merhaba</b>", "detail": ""})
        self.assertEqual((r[1]["kind"], r[1]["name"], r[1]["text"]), ("bot", "Fides", "yanıt"))
        self.assertEqual((r[2]["kind"], r[2]["name"]), ("err", "SpeS"))
        self.assertEqual(r[3]["text"], "…")

    def test_draft_keeps_request_id_until_success(self):
        r = run_node("""
          const d=SpeS.draftId();
          const a=d.idFor('selam'), b=d.idFor('selam'), c=d.idFor('selam!');
          d.sent(); const e=d.idFor('selam!');
          return [a===b, a!==c, c!==e];""")
        self.assertEqual(r, [True, True, True])

    def test_start_plan_confirms_write(self):
        r = run_node("return ['read-only','project','full','bozuk'].map(l=>SpeS.startPlan(l));")
        self.assertEqual([x["level"] for x in r], ["read-only", "project", "full", "read-only"])
        self.assertEqual([x["write"] for x in r], [False, True, True, False])
        self.assertEqual([bool(x["confirm"]) for x in r], [False, True, True, False])

    def test_start_route_result_points_to_owner_screen(self):
        r = run_node("""return [
          SpeS.routeOutcome({handled:true,diagnostics_started:true}).screen,
          SpeS.routeOutcome({handled:true,diagnostics_repair:true}).screen,
          SpeS.routeOutcome({handled:true,natural_started:true}).screen,
          SpeS.routeOutcome({handled:false,intent:'task'}).send,
          SpeS.routeOutcome({handled:true,permission_status:'x'}).text];""")
        self.assertEqual(r, ["inspect", "repair", "desktop", True, "x"])

    def test_start_sends_selected_permission_with_request_id(self):
        r = run_node("""
          const calls=[];
          window.pywebview={api:new Proxy({}, {get:(_,n)=>async(...a)=>{calls.push([n,a]);
            if(n==='chat_new')return {status:'ok',data:{id:'w1',conversation_id:'w1'}};
            if(n==='coordination_route')return {status:'ok',data:{handled:false,intent:'task'}};
            return {status:'ok',data:{}}}})};
          const res=await SpeS.startWork({text:'Oyun yap',level:'project',projectId:'p1',models:{}});
          return {res, calls};""")
        names = [c[0] for c in r["calls"]]
        self.assertEqual(names, ["chat_new", "coordination_route", "chat_send"])
        send = r["calls"][2][1]
        self.assertEqual(send[:7], ["Oyun yap", "collaboration", "w1", True, True, "project", "project"])
        self.assertRegex(send[7], r"^chat_send-")
        self.assertEqual(r["calls"][1][1][4], "project")
        self.assertTrue(r["res"]["ok"])

    def test_work_message_goes_to_the_open_conversation(self):
        r = run_node("""
          const calls=[];
          window.pywebview={api:new Proxy({}, {get:(_,n)=>async(...a)=>{calls.push([n,a]);
            if(n==='coordination_route')return {status:'ok',data:{handled:false,intent:'task'}};
            return {status:'ok',data:{}}}})};
          await SpeS.startWork({text:'Testleri koş',level:'read-only',projectId:'p1',models:{},conversationId:'w9'});
          return calls.map(c=>[c[0],c[1][2]]);""")
        self.assertEqual(r, [["coordination_route", "p1"], ["chat_send", "w9"]])

    def test_sidebar_groups_by_space_and_age(self):
        r = run_node("""const now=1000000; return SpeS.groupConversations([
          {id:'a',space:'chat',updated_at:now-60},{id:'b',space:'work',updated_at:now-60},
          {id:'c',space:'chat',updated_at:now-86400*3},{id:'d',updated_at:now-86400*30}],'chat',now)
          .map(g=>[g[0],g[1].map(c=>c.id)]);""")
        self.assertEqual(r, [["Bugün", ["a"]], ["Bu hafta", ["c"]], ["Daha eski", ["d"]]])

    def test_blocking_states_reach_the_top_bar(self):
        r = run_node("""return SpeS.pendingItems({writer_recovery:{blocked:true},resume_card:{status:'needs_user',goal:'Oyun',conversation_id:'w1'},
          security_banner:{visible:true,count:2,conversation_id:'sec'}},{pending:{id:'r1',conversation_id:'c2'}},'c1').map(i=>i.kind);""")
        self.assertEqual(r, ["approval", "writer", "job", "security"])

    def test_start_stops_after_handled_route(self):
        r = run_node("""
          const calls=[];
          window.pywebview={api:new Proxy({}, {get:(_,n)=>async(...a)=>{calls.push(n);
            if(n==='chat_new')return {status:'ok',data:{id:'w1'}};
            if(n==='coordination_route')return {status:'ok',data:{handled:true,diagnostics_started:true}};
            return {status:'ok',data:{}}}})};
          await SpeS.startWork({text:'uygulamayı incele',level:'read-only',projectId:'',models:{}});
          return calls;""")
        self.assertEqual(r, ["chat_new", "coordination_route"])


if __name__ == "__main__":
    unittest.main()
