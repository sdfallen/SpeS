"""Geçmeyen adımda iş durur, nedenini sade dille söyler, seçenek sunar (20 Ara, Ali).

Eskiden bir kilometre taşı üç denemede geçmeyince ekip sıradaki taşa geçiyordu; o da geçmeyince
bir sonrakine... ve token yanıyordu. Artık iş o adımda durur ve kullanıcının seçimini bekler:
Tekrar dene, Başka yolla dene, Bu adımı atla (ya da İşi durdur).
"""
import time
import unittest
from unittest.mock import patch

from core.job_intent import blocked_choice
from core.long_job import (CHOICES, JobError, JobLedger, MAX_ATTEMPTS, failure_reason, milestone_prompt,
                           resumable)
from tests import test_long_job, test_long_job_chat
from tests.test_ui_shell import NODE, run_node


class StopLoopTests(test_long_job.LongJobTests):
    def failing(self, passes=lambda runs: False):
        runs, writers = [], []

        def run(ledger, milestone, writer, stop):
            runs.append(milestone["id"])
            writers.append(writer)
            return {"status": "completed"}
        verify = lambda stop: {"ok": passes(runs), "summary": "FAILED test_oyun.py::test_skor - AssertionError"}
        return runs, writers, run, verify

    def test_a_failed_step_stops_the_job_with_a_plain_reason(self):
        runs, _, run, verify = self.failing()
        job, ledger, notes = self.job(run, verify=verify)
        job.run()
        self.assertEqual(runs, ["m1"] * MAX_ATTEMPTS, "the next step never starts over a failed one")
        self.assertEqual(ledger.data["milestones"][1]["status"], "pending")
        blocked = ledger.data["blocked"]
        self.assertEqual((blocked["milestone"], blocked["step"], blocked["attempts"], blocked["kind"], blocked["suggest"]),
                         ("m1", 1, MAX_ATTEMPTS, "check", "other_way"))
        self.assertIn("testleri", blocked["reason"])
        self.assertNotIn("AssertionError", blocked["reason"], "technical text stays in the detail")
        self.assertIn("AssertionError", blocked["detail"])
        self.assertIn("sonraki adıma geçilmedi", notes[-1])
        self.assertIn("Neden:", notes[-1])
        self.assertIn("Başka yolla dene", notes[-1])
        public = ledger.public()["blocked"]
        self.assertEqual(public["choices"], list(CHOICES))
        self.assertEqual(public["reason"], blocked["reason"])
        # Starting it again (Sürdür, a restart) never jumps over the stopped step.
        job.run()
        self.assertEqual(runs, ["m1"] * MAX_ATTEMPTS)
        self.assertEqual(resumable(JobLedger.load(ledger.path), self.clock.now), "")

    def test_retry_gives_the_step_one_more_attempt_then_asks_again(self):
        runs, _, run, verify = self.failing()
        job, ledger, notes = self.job(run, verify=verify)
        job.run()
        info = job.decide("retry")
        self.assertEqual((info["label"], info["step"]), ("Tekrar dene", 1))
        self.assertNotIn("blocked", ledger.data)
        job.run()
        self.assertEqual(runs, ["m1"] * (MAX_ATTEMPTS + 1), "one attempt per choice, not a fresh three")
        self.assertEqual(ledger.data["blocked"]["milestone"], "m1")
        self.assertEqual(ledger.data["milestones"][1]["status"], "pending")

    def test_retry_that_passes_goes_on_to_the_next_step(self):
        runs, _, run, verify = self.failing(passes=lambda runs: len(runs) > MAX_ATTEMPTS)
        job, ledger, _ = self.job(run, verify=verify)
        job.run()
        job.decide("retry")
        job.run()
        self.assertEqual(runs, ["m1"] * (MAX_ATTEMPTS + 1) + ["m2"])
        self.assertEqual(ledger.data["status"], "done")

    def test_another_way_tells_the_writer_and_prefers_another_agent(self):
        runs, writers, run, verify = self.failing(passes=lambda runs: len(runs) > MAX_ATTEMPTS)
        prompts = []
        job, ledger, _ = self.job(run, verify=verify)
        job.writers = lambda: ("claude", "codex")
        job.run()
        self.assertEqual(set(writers), {"claude"})
        job.decide("other_way", "pygame yerine tkinter kullan")
        milestone = ledger.data["milestones"][0]
        prompts.append(milestone_prompt(ledger, milestone, "codex"))
        self.assertIn("BAŞKA BİR YOL", prompts[0])
        self.assertIn("pygame yerine tkinter kullan", prompts[0])
        self.assertIn("testleri", prompts[0])  # the plain reason travels with it
        job.run()
        self.assertEqual(writers[MAX_ATTEMPTS], "codex", "the agent whose way failed goes last")
        self.assertEqual(ledger.data["milestones"][0]["status"], "done")
        self.assertTrue(any("Başka yolla dene — pygame" in d["text"] for d in ledger.data["decisions"]))

    def test_plain_retry_after_another_way_drops_the_old_note(self):
        _, _, run, verify = self.failing()
        job, ledger, _ = self.job(run, verify=verify)
        job.run()
        job.decide("other_way", "x")
        job.run()
        job.decide("retry")
        self.assertNotIn("other_way", ledger.data["milestones"][0])

    def test_skip_moves_on_only_by_the_users_choice(self):
        runs, _, run, verify = self.failing(passes=lambda runs: runs[-1] == "m2")
        job, ledger, notes = self.job(run, verify=verify)
        job.run()
        job.decide("skip")
        job.run()
        self.assertEqual(runs, ["m1"] * MAX_ATTEMPTS + ["m2"])
        self.assertEqual([m["status"] for m in ledger.data["milestones"]], ["skipped", "done"])
        self.assertEqual(ledger.data["status"], "done")

    def test_the_waiting_time_is_given_back(self):
        _, _, run, verify = self.failing()
        job, ledger, _ = self.job(run, verify=verify)
        job.run()
        deadline = ledger.data["deadline"]
        self.clock.now += 5 * 3600  # longer than the job's own two hours
        job.decide("skip")
        self.assertEqual(ledger.data["deadline"], deadline + 5 * 3600)

    def test_no_choice_without_a_stopped_step_or_after_stop(self):
        job, ledger, _ = self.job(lambda l, m, w, s: {"status": "completed"})
        with self.assertRaises(JobError):
            job.decide("retry")
        _, _, run, verify = self.failing()
        job, ledger, _ = self.job(run, verify=verify)
        job.run()
        with self.assertRaises(JobError):
            job.decide("bilinmeyen")
        job.stop()
        with self.assertRaises(JobError):
            job.decide("retry")

    def test_a_turn_that_did_not_finish_suggests_retry(self):
        calls = []
        job, ledger, notes = self.job(lambda l, m, w, s: calls.append(1) or {"status": "failed", "summary": "Traceback ..."})
        job.run()
        self.assertEqual(len(calls), MAX_ATTEMPTS)
        self.assertEqual((ledger.data["blocked"]["kind"], ledger.data["blocked"]["suggest"]), ("turn", "retry"))


class ReasonTests(unittest.TestCase):
    def test_each_failure_has_plain_words_and_a_suggestion(self):
        cases = [
            (dict(built=True, hold=True), "cleanup", "retry", "kapandığını"),
            (dict(built=False, result={"status": "failed"}), "turn", "retry", "yarıda"),
            (dict(built=True, look={"verdict": "crashed"}), "crash", "other_way", "hata verip kapandı"),
            (dict(built=True, look={"verdict": "no_window"}), "no_window", "other_way", "pencere"),
            (dict(built=True, look={"verdict": "broken_page"}), "page", "other_way", "web sayfası"),
            (dict(built=True, look={"verdict": "window_seen"}), "trial", "other_way", "beklenen sonuç"),
            (dict(built=True, review={"ok": False, "by": "codex"}), "review", "other_way", "Fides"),
            (dict(built=True, check={"ok": False}), "check", "other_way", "testleri"),
        ]
        for kwargs, kind, suggest, words in cases:
            why = failure_reason(**kwargs)
            self.assertEqual((why["kind"], why["suggest"]), (kind, suggest), kwargs)
            self.assertIn(words, why["text"])
            self.assertTrue(why["hint"])


class WordTests(unittest.TestCase):
    def test_the_cards_choices_in_words(self):
        cases = {"Tekrar dene": ("retry", ""), "bir daha dene": ("retry", ""), "yeniden deneyin": ("retry", ""),
                 "Başka yolla dene": ("other_way", ""), "başka bir yol dene": ("other_way", ""),
                 "Bu adımı atla": ("skip", ""), "atla": ("skip", ""), "sonraki adıma geç": ("skip", ""),
                 "Farklı şekilde dene, tkinter kullan": ("other_way", "Farklı şekilde dene, tkinter kullan")}
        for text, expected in cases.items():
            self.assertEqual(blocked_choice(text), expected, text)
        for text in ("tekrar deneme", "atlama", "durdur", "ne durumda", ""):
            self.assertIsNone(blocked_choice(text), text)


class StopChatTests(test_long_job_chat.LongJobChatTests):
    def make(self, replies):
        chat = test_long_job_chat.FakeChat(self.project, replies=replies)
        job = chat._make_job(JobLedger.create({
            "goal": "Yılan oyunu", "project_path": str(self.project), "conversation_id": "c1", "hours": 1,
            "milestones": [{"title": "Skor tablosu", "acceptance": "skor görünür"},
                           {"title": "Ses", "acceptance": "ses çalar"}]}))
        chat._jobs()[job.ledger.data["id"]] = job
        return chat, job

    def wait_blocked(self, job):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not job.ledger.data.get("blocked"):
            time.sleep(0.02)
        job.thread.join(max(0.0, deadline - time.monotonic()))
        self.assertTrue(job.ledger.data.get("blocked"), "the job never stopped at the failed step")

    FAILED = [("failed", "Hata: modül bulunamadı", "claude")] * MAX_ATTEMPTS

    def test_the_card_button_retries_the_step_and_the_job_goes_on(self):
        chat, job = self.make(self.FAILED + [("completed", "Bitti", "claude"), ("completed", "KABUL: EVET", "codex")]
                              + [("completed", "Bitti", "claude"), ("completed", "KABUL: EVET", "codex")] * 2)
        with patch("core.long_job_chat.POLL_SECONDS", 0.02), patch("core.long_job.keep_awake"):
            job.start()
            self.wait_blocked(job)
            self.assertEqual(len(chat.sent), MAX_ATTEMPTS, "the second step was not started")
            self.assertTrue(chat._job_owns_chat(job), "the stopped job listens to the chat")
            self.assertTrue(any("Neden:" in m["content"] for m in chat.store.get()["messages"]))
            out = chat.job_control(job.ledger.data["id"], "retry")
            self.assertEqual(out["decision"], "Tekrar dene")
            self.assertEqual(self.wait_done(chat, job.ledger.data["id"]), "done")
        self.assertEqual([m["status"] for m in job.ledger.data["milestones"]], ["done", "done"])
        self.assertTrue(any("bir kez daha deneniyor" in m["content"] for m in chat.store.get()["messages"]))

    def test_words_choose_too_and_a_note_becomes_another_way(self):
        chat, job = self.make(self.FAILED + [("failed", "yine olmadı", "claude")] * 3)
        with patch("core.long_job_chat.POLL_SECONDS", 0.02), patch("core.long_job.keep_awake"):
            job.start()
            self.wait_blocked(job)
            status = chat._job_words(chat.store.get(), "ne durumda", job)
            self.assertIn("Neden:", status["assistant_message"]["content"])
            answer = chat._job_words(chat.store.get(), "devam", job)
            self.assertIn("seçimini bekliyor", answer["assistant_message"]["content"])
            self.assertEqual(len(chat.sent), MAX_ATTEMPTS)
            answer = chat._job_words(chat.store.get(), "requests yerine urllib kullan", job)
            self.assertIn("başka bir yoldan", answer["assistant_message"]["content"])
            self.wait_blocked(job)
        self.assertEqual(len(chat.sent), MAX_ATTEMPTS + 1, "one more attempt, then it asks again")
        self.assertIn("requests yerine urllib kullan", chat.sent[-1]["text"])
        self.assertIn("BAŞKA BİR YOL", chat.sent[-1]["text"])

    def test_a_stopped_job_found_on_disk_takes_the_choice(self):
        chat, job = self.make(self.FAILED + [("completed", "Bitti", "claude"), ("completed", "KABUL: EVET", "codex")] * 2)
        with patch("core.long_job_chat.POLL_SECONDS", 0.02), patch("core.long_job.keep_awake"):
            job.start()
            self.wait_blocked(job)
            job_id = job.ledger.data["id"]
            chat._jobs().clear()  # SpeS restarted: the job is on disk only
            self.assertEqual(chat._active_job_in("c1").ledger.data["id"], job_id)
            listed = next(j for j in chat.job_list() if j["id"] == job_id)
            self.assertTrue(listed["chat_owned"])
            with self.assertRaises(JobError):
                chat.job_control(job_id, "resume")  # Sürdür never jumps over the stopped step
            chat._jobs().clear()
            chat.job_control(job_id, "skip_step")
            self.assertEqual(self.wait_done(chat, job_id), "done")
        self.assertEqual([m["status"] for m in chat._jobs()[job_id].ledger.data["milestones"]], ["skipped", "done"])


@unittest.skipUnless(NODE, "node gerekli")
class CardTests(unittest.TestCase):
    def test_the_card_shows_why_and_the_suggested_choice_first(self):
        r = run_node("var b={milestone:'m2',title:'Skor',step:2,attempts:3,at:5,reason:'Testler geçmedi.',"
                     "hint:'Başka yolla dene.',suggest:'retry',detail:' FAILED x '};"
                     "return [SpeS.blockedView({status:'needs_user',blocked:b}),"
                     "SpeS.blockedView({status:'needs_user'}),SpeS.blockedView({status:'running',blocked:b}),"
                     "SpeS.blockedView({status:'needs_user',stopped:true,blocked:b})];")
        view = r[0]
        self.assertEqual(view["title"], "2. adım geçmedi (3 deneme)")
        self.assertEqual((view["step"], view["reason"], view["detail"]), ("Skor", "Testler geçmedi.", "FAILED x"))
        self.assertEqual([c["label"] for c in view["choices"]], ["Tekrar dene", "Başka yolla dene", "Bu adımı atla"])
        self.assertEqual([c["action"] for c in view["choices"] if c["primary"]], ["retry"])
        self.assertIn("sıradaki adıma geçmedi", view["note"])
        self.assertEqual(r[1:], [None, None, None])

    def test_the_stopped_job_offers_the_choices_and_no_resume(self):
        r = run_node("return [SpeS.jobActions({status:'needs_user',blocked:{milestone:'m1'}}),"
                     "SpeS.jobActions({status:'needs_user'})];")
        self.assertEqual(r[0], ["retry", "other_way", "skip_step", "stop", "open_folder"])
        self.assertEqual(r[1], ["stop", "open_folder"])


if __name__ == "__main__":
    unittest.main()
