# A1 — Görev yetki politikası + defter v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uzun işin kilometre taşlarını üst/alt ilişkili görevlere çevirmek ve alt görevin yetkisini motorda sınırlamak (üst ∩ ajan kabiliyeti ∩ proje kapsamı).

**Architecture:**
- Yeni saf modül `core/task_policy.py` yetkiyi hesaplar ya da reddeder.
- `core/long_job.py` defteri v2 şemasına geçer. Kilometre taşları aynı `milestones` listesinde kalır; her birine `parent`, `owner`, `permission`, `source_head` eklenir. v1 defterleri yüklenirken göç edilir.
- `LongJob.add_task` alt görevi politika üzerinden açar.
- Döngü, görevin sahibi ve yetkisiyle çalışır.

**Tech Stack:** Python 3.13, unittest (`scripts/run_safe_tests.py`), mevcut `JobLedger` / `LongJob`.

**Spec:** `docs/superpowers/specs/2026-12-17-spes-v2-agent-management-design.md`

## Global Constraints

- Yetki seviyeleri tam olarak `read-only` < `project` < `full`.
- Tek yazıcı kuralı kalır; bu plan paralel koşu eklemez.
- "Dur" yolu değişmez; modelsizdir.
- v1 defterli eski iş, v2 kodda devam ettirilebilmeli.
- Bilinmeyen, bozuk ya da okunamayan yetki değeri en dar yetki sayılır (kapalı başarısızlık).
- Kullanıcıya dönen hata metinleri Türkçe.
- Test adedi kodda sabitlenmez.

## Review Focus

1. **v1 defter + v2 kod:** Eski bir `ledger.json` (alan yok) yüklenip devam ettirilir. Göç idempotenttir, durumları değiştirmez, ikinci yüklemede aynı sonucu verir. → Task 2, `test_v1_ledger_migrates_once_and_keeps_status`.
2. **Windows yol kapsamı:** `C:\Proje` ile `c:\proje\alt`, sonda ters bölü, `..` ile dışarı çıkış ve aynı önekli kardeş klasör (`C:\Proje2`). → Task 1, `test_scope_*`.
3. **Bozuk yetki değeri:** Defterde `permission: "admin"` ya da `None` gibi değerler `read-only` sayılır, yetkiyi genişletmez. → Task 1, `test_unknown_permission_is_read_only`.
4. **Bitmiş üste alt görev:** Üst görev `done`, `skipped` ya da iş durdurulmuşsa alt görev açılmaz. → Task 3, `test_add_task_refuses_closed_parent_and_stopped_job`.
5. **Sahibi limitte olan görev:** Başka yazıcıya kaymaz, sahibini bekler. → Task 3, `test_owned_task_waits_for_its_owner`.

---

### Task 1: `core/task_policy.py`

**Files:**
- Create: `core/task_policy.py`
- Test: `tests/test_task_policy.py`

**Interfaces:**
- Produces:
  - `PERMISSIONS = ("read-only", "project", "full")`
  - `class TaskPolicyError(ValueError)`, alanı `.reason` şunlardan biri: `"escalation_denied"`, `"capability_denied"`, `"not_lead"`, `"outside_scope"`, `"unknown_agent"`.
  - `normalize(level) -> str`: bilinmeyen → `"read-only"`.
  - `agent_ceiling(agent: str) -> str`: `long_job.WRITER_ORDER` içindeki ajan `"full"`; değilse `TaskPolicyError("unknown_agent")`.
  - `resolve_permission(parent: str, requested: str | None, ceiling: str) -> str`
  - `check_scope(project_path: str, target: str | None) -> None`
  - `may_spawn(role: str) -> None`

- [ ] **Step 1: Write the failing tests**

```python
class TaskPolicyTests(unittest.TestCase):
    def test_inherit_takes_the_narrower_of_parent_and_ceiling(self):
        self.assertEqual(resolve_permission("full", None, "project"), "project")
        self.assertEqual(resolve_permission("project", "inherit", "full"), "project")
    def test_explicit_broader_than_parent_is_denied(self):
        with self.assertRaises(TaskPolicyError) as c: resolve_permission("read-only", "project", "full")
        self.assertEqual(c.exception.reason, "escalation_denied")
    def test_explicit_broader_than_agent_is_denied(self):
        with self.assertRaises(TaskPolicyError) as c: resolve_permission("full", "full", "project")
        self.assertEqual(c.exception.reason, "capability_denied")
    def test_narrower_request_is_kept(self):
        self.assertEqual(resolve_permission("full", "read-only", "full"), "read-only")
    def test_unknown_permission_is_read_only(self):
        self.assertEqual(normalize("admin"), "read-only"); self.assertEqual(normalize(None), "read-only")
        self.assertEqual(resolve_permission("admin", None, "full"), "read-only")
    def test_scope_inside_and_case_insensitive(self):   # tmp dir root
        check_scope(str(root), str(root / "src"))
        check_scope(str(root), str(root).upper() + "\\src\\")   # Windows only: skipUnless win32
        check_scope(str(root), None)
    def test_scope_outside_parent_dir_and_sibling_prefix(self):
        for target in (str(root / ".." / "x"), str(root) + "2", "D:\\baska"):
            with self.assertRaises(TaskPolicyError) as c: check_scope(str(root), target)
            self.assertEqual(c.exception.reason, "outside_scope")
    def test_only_the_lead_spawns(self):
        may_spawn("lead")
        with self.assertRaises(TaskPolicyError) as c: may_spawn("worker")
        self.assertEqual(c.exception.reason, "not_lead")
    def test_agent_ceiling(self):
        self.assertEqual(agent_ceiling("codex"), "full")
        with self.assertRaises(TaskPolicyError) as c: agent_ceiling("grok")
        self.assertEqual(c.exception.reason, "unknown_agent")
```

- [ ] **Step 2: Run, expect FAIL** (`ModuleNotFoundError: core.task_policy`)

  Run: `python -B -m unittest tests.test_task_policy -v`

- [ ] **Step 3: Implement `core/task_policy.py`**
  - `check_scope`: `Path.resolve(strict=False)` ve `os.path.normcase` sonrası `os.path.commonpath([root, target]) == root`. Farklı sürücü `ValueError` → `outside_scope`.
  - Hata metinleri Türkçe ve kısa, örneğin "Alt görev üst görevden geniş yetki isteyemez."

- [ ] **Step 4: Run, expect PASS** (aynı komut)

- [ ] **Step 5: Commit** — `git add core/task_policy.py tests/test_task_policy.py`, mesaj "Görev yetki politikası: alt görev üstünden geniş olamaz".

---

### Task 2: Defter v2 şeması ve v1 göçü

**Files:**
- Modify: `core/long_job.py`
  - `validate_spec`: her taşa `parent: None`, `owner: None`, `permission: <spec permission_level>`, `source_head: None`; dönüş sözlüğüne `"schema": 2`.
  - `JobLedger.load`: göç.
  - `JobLedger.public`: taş alanlarına `parent`, `owner`, `permission`.
- Test: `tests/test_task_tree.py`

**Interfaces:**
- Consumes: `task_policy.normalize`
- Produces:
  - `LEDGER_SCHEMA = 2`
  - `migrate_ledger(data: dict) -> bool` (değiştiyse `True`). `JobLedger.load` bunu çağırır, değiştiyse `save()`.
  - Taş sözlüğü alanları: `parent: str | None`, `owner: str | None`, `permission: str`, `source_head: str | None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_new_ledger_is_v2_with_root_tasks(self):
    ledger = JobLedger.create(spec(permission_level="project"), root=tmp)
    self.assertEqual(ledger.data["schema"], 2)
    m = ledger.data["milestones"][0]
    self.assertEqual((m["parent"], m["owner"], m["permission"], m["source_head"]), (None, None, "project", None))
def test_v1_ledger_migrates_once_and_keeps_status(self):
    # v1 dosyası elle yazılır: schema yok, taşlarda yeni alanlar yok, biri "done" biri "running"
    first = JobLedger.load(path).data; second = JobLedger.load(path).data
    self.assertEqual(first, second); self.assertEqual(first["schema"], 2)
    self.assertEqual([m["status"] for m in first["milestones"]], ["done", "running"])
    self.assertEqual(first["milestones"][0]["permission"], "full")   # v1 permission_level "full" idi
def test_corrupt_permission_in_ledger_becomes_read_only(self):
    # taşta permission "admin" → load sonrası "read-only"
def test_public_shows_tree_fields(self):
    self.assertEqual(set(ledger.public()["milestones"][0]) >= {"parent", "owner", "permission"}, True)
```

- [ ] **Step 2: Run, expect FAIL** — `python -B -m unittest tests.test_task_tree -v`
- [ ] **Step 3: Implement** — `migrate_ledger`: `setdefault` ile ekler, `permission`'ı `normalize`'dan geçirir. v1 için varsayılan, taşın yetkisi olarak defterdeki `permission_level`'dir.
- [ ] **Step 4: Run, expect PASS.** Ayrıca: `python -B -m unittest tests.test_long_job tests.test_long_job_chat tests.test_long_job_stop tests.test_long_job_lifecycle_safety tests.test_one_request_job` → PASS. Var olan testlerdeki `public()` beklentileri yeni alanlarla kırılırsa yalnız beklenti genişletilir.
- [ ] **Step 5: Commit** — "Uzun iş defteri v2: taşlar görev ağacı alanları taşır, v1 göç eder".

---

### Task 3: `LongJob.add_task` ve döngünün sahibi/yetkiyi kullanması

**Files:**
- Modify: `core/long_job.py`
  - `LongJob.add_task`;
  - `pick_writer(self, only: str | None = None)`;
  - `_loop`: `self.pick_writer(milestone.get("owner"))`;
  - `_run_one`: başlarken `source_head`.
- Modify: `core/long_job_chat.py` `_job_run_milestone`. `send_message` çağrısında:
  - `write = milestone["permission"] != "read-only"`,
  - `confirm_write = write`,
  - `full_access = milestone["permission"] == "full"`.
- Test: `tests/test_task_tree.py` (aynı dosyaya ek)

**Interfaces:**
- Consumes: Task 1 tümü; Task 2 taş alanları.
- Produces: `LongJob.add_task(parent_id: str, title: str, acceptance: str, owner: str, permission: str | None = None, *, role: str = "lead", target: str | None = None) -> dict`. Yeni taşı döndürür; ya da `TaskPolicyError` fırlatır.
  - Ret de kabul de `ledger.event` ile yazılır. Ret metni: `f"Alt görev reddedildi ({reason}): {title}"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_child_inherits_narrowed_permission_and_parent(self):
    task = job.add_task("m1", "Testleri oku", "Rapor var", owner="codex", permission="read-only")
    self.assertEqual((task["parent"], task["permission"], task["owner"], task["status"]), ("m1", "read-only", "codex", "pending"))
def test_escalation_is_refused_before_anything_runs(self):
    # job permission_level "project"; permission="full" iste
    with self.assertRaises(TaskPolicyError): job.add_task("m1", "X", "Y", owner="codex", permission="full")
    self.assertEqual(len(job.ledger.data["milestones"]), 1)
    self.assertIn("Alt görev reddedildi (escalation_denied)", job.ledger.data["events"][-1]["text"])
def test_worker_cannot_spawn_and_target_outside_project_is_refused(self):
    # role="worker" → not_lead ; target=başka klasör → outside_scope ; ikisinde de taş sayısı değişmez
def test_add_task_refuses_closed_parent_and_stopped_job(self):
    # parent "done" / "skipped" → JobError ; ledger.data["stopped"]=True → JobError
def test_owned_task_waits_for_its_owner(self):
    # limits(): codex limitte, claude boş; owner="codex" taşı için pick_writer("codex") → (None, wake_at)
def test_read_only_task_runs_without_write(self):
    # LongJobChat sahte send_message ile: permission "read-only" taşta write=False, full_access=False
def test_run_records_source_head(self):
    # git'li geçici proje; _run_one sonrası taşın source_head'i `git rev-parse HEAD`
```

- [ ] **Step 2: Run, expect FAIL** — `python -B -m unittest tests.test_task_tree -v`
- [ ] **Step 3: Implement**
  - Kurallar:
    - `add_task`, defter kilidi altında çalışır.
    - Üst taş yoksa / kapalıysa ya da iş durmuşsa `JobError` (Türkçe).
    - Sıra: `may_spawn(role)` → `check_scope(project_path, target)` → `resolve_permission(parent["permission"], permission, agent_ceiling(owner))`.
    - 20 taş sınırı `add_milestone` ile aynı.
    - Kimlik: `f"m{len+1}"`.
    - Taşı ekledikten sonra `self.wake.set()`.
  - `pick_writer(only)`: `only` verilirse sıra yalnız `[only]`.
- [ ] **Step 4: Run, expect PASS.** Ardından tam takım:
  - `python -B scripts/check_python_syntax.py`
  - `python -B scripts/run_safe_tests.py`

  Gerçekten çalışan test adedi rapora yazılır.
- [ ] **Step 5: Commit** — "Uzun iş: lider alt görev açar, yetki politikadan geçer, taş sahibini bekler".
