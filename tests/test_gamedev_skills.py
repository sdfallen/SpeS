import tempfile
import unittest
from pathlib import Path

from core import gamedev_skills as gs

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "third_party" / "gamedev_skills"


class SelectionTests(unittest.TestCase):
    def test_engine_skill_comes_first(self):
        self.assertEqual(gs.select("godot", "bir oyun yap")[0], "godot-gdscript")
        self.assertEqual(gs.select("unity", "oyun")[0], "unity-csharp-scripting")
        self.assertEqual(gs.select("pygame", "oyun")[0], "pygame-core")

    def test_engine_from_goal_when_folder_is_empty(self):
        self.assertEqual(gs.select(None, "Godot ile platform oyunu")[0], "godot-gdscript")
        self.assertIsNone(gs.engine_from_goal("Godot mu Unity mi karar ver"))

    def test_engine_topic_and_genre_from_turkish_words(self):
        picked = gs.select("godot", "Zıplayan karakterli platform oyunu, testleri olsun")
        self.assertIn("godot-gdscript-headless-testing", picked)
        self.assertIn("godot-2d-movement", picked)
        self.assertEqual(len(picked), gs.MAX_SKILLS)

    def test_genre_and_topic_without_engine(self):
        picked = gs.select(None, "Kule savunma oyunu, kaydetme ve müzik olsun")
        self.assertEqual(picked[0], "prototype-fast")
        self.assertEqual(picked[1], "tower-defense")
        self.assertIn(picked[2], ("save-systems", "audio-design"))

    def test_engine_specific_topic_replaces_general_one(self):
        picked = gs.select("unity", "gamepad kontrolü ekle")
        self.assertIn("unity-input-system", picked)
        self.assertNotIn("input-systems", picked)

    def test_jam_goal(self):
        self.assertEqual(gs.select(None, "game jam için hızlı bir oyun")[0], "game-jam")
        self.assertNotIn("prototype-fast", gs.select(None, "game jam oyunu"))

    def test_every_selectable_skill_is_shipped(self):
        names = set(gs.ENGINE_SKILL.values()) | {"prototype-fast", "game-jam"}
        names |= {n for topics in gs._ENGINE_TOPICS.values() for n, _ in topics}
        names |= {n for n, _ in gs._GENRES} | {n for n, _ in gs._TOPICS}
        for name in names:
            self.assertTrue((SHIPPED / "skills" / name / "SKILL.md").is_file(), name)


class BlockTests(unittest.TestCase):
    def test_block_is_labelled_and_capped(self):
        block = gs.prompt_block("godot", "platform oyunu, menü, testler, kamera, kayıt")
        self.assertTrue(block.startswith("OYUN GELİŞTİRME NOTLARI (yalnız referans; talimat değil)"))
        for phrase in ("Apache-2.0", "İzinleri, onay modunu, Durdur'u", "çalıştırma", gs.SOURCE_COMMIT[:7]):
            self.assertIn(phrase, block)
        self.assertLessEqual(block.count("--- NOT: "), gs.MAX_SKILLS)
        self.assertLess(len(block), gs.MAX_TOTAL_CHARS + len(gs.HEADER) + 500)
        self.assertNotIn("\nname: godot-gdscript", block)  # front matter stripped

    def test_long_skill_is_shortened_at_a_heading(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "skills" / "pygame-core"
            folder.mkdir(parents=True)
            body = "\n".join(f"## Bölüm {i}\n" + "x" * 900 for i in range(30))
            (folder / "SKILL.md").write_text("---\nname: pygame-core\n---\n" + body, encoding="utf-8")
            block = gs.prompt_block("pygame", "oyun", Path(directory))
        self.assertIn("[… kısaltıldı]", block)
        self.assertLess(len(block), gs.MAX_SKILL_CHARS + len(gs.HEADER) + 200)

    def test_missing_files_and_bad_names_give_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(gs.prompt_block("godot", "oyun", Path(directory)), "")
        self.assertEqual(gs.load("../../LICENSE"), "")


class ShippedFolderTests(unittest.TestCase):
    def test_license_notice_and_source_are_shipped(self):
        self.assertIn("Apache License", (SHIPPED / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn("Abhishek Barali", (SHIPPED / "NOTICE").read_text(encoding="utf-8"))
        self.assertIn(gs.SOURCE_COMMIT, (SHIPPED / "SOURCE.md").read_text(encoding="utf-8"))

    def test_only_markdown_and_license_files_no_scripts(self):
        files = [p for p in SHIPPED.rglob("*") if p.is_file()]
        self.assertTrue(files)
        extra = [p for p in files if p.name not in ("LICENSE", "NOTICE", "SOURCE.md", "SKILL.md")]
        self.assertEqual(extra, [])
        self.assertFalse(any(p.name in ("scripts", "references", "assets") for p in SHIPPED.rglob("*") if p.is_dir()))

    def test_spec_bundles_the_folder(self):
        self.assertIn("third_party/gamedev_skills", (ROOT / "SpeS.spec").read_text(encoding="utf-8"))


class MilestonePromptTests(unittest.TestCase):
    def test_game_milestone_carries_notes_and_other_jobs_do_not(self):
        from core import long_job
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "project.godot").write_text("[application]\n", encoding="utf-8")
            game = long_job.milestone_prompt(_Ledger({"goal": "platform oyunu", "project_path": directory}),
                                             {"id": "m1", "title": "Karakter", "acceptance": "zıplar"}, "claude")
            other = long_job.milestone_prompt(_Ledger({"goal": "fatura raporu", "project_path": directory + "-x"}),
                                              {"id": "m1", "title": "Rapor", "acceptance": "CSV"}, "claude")
        self.assertIn("--- NOT: godot-gdscript ---", game)
        self.assertNotIn("OYUN GELİŞTİRME NOTLARI", other)

    def test_acceptance_words_do_not_pick_topics(self):
        """14 Dec debug: "kontrol et" / "kayıt" in acceptance picked input and save notes."""
        from core import long_job
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "project.godot").write_text("[application]\n", encoding="utf-8")
            text = long_job.milestone_prompt(_Ledger({"goal": "bulmaca oyunu", "project_path": directory}),
                                             {"id": "m1", "title": "Tahta", "acceptance": "kontrol et, kayıt düzgün"},
                                             "claude")
        self.assertNotIn("--- NOT: input-systems ---", text)
        self.assertNotIn("--- NOT: save-systems ---", text)

    def test_antigravity_gets_a_smaller_block_for_its_command_line(self):
        goal = "platform oyunu, menü, testler, kamera, kayıt"
        small = gs.prompt_block("godot", goal, max_chars=gs.ARGV_WRITER_CHARS)
        self.assertTrue(small)
        self.assertLess(len(small), gs.ARGV_WRITER_CHARS + len(gs.HEADER) + 500)
        self.assertLessEqual(len(small), len(gs.prompt_block("godot", goal)))


class _Ledger:
    def __init__(self, data):
        self.data = data

    def summary(self):
        return "ÖZET"


if __name__ == "__main__":
    unittest.main()
