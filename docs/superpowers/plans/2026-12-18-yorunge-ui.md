# SpeS v2 Yörünge arayüzü Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eski arayüzü tamamen kaldırıp Fides'in onaylı Yörünge C tasarımını gerçek motora bağlı üretim arayüzü olarak yazmak.

**Architecture:** Yeni arayüz `ui/yorunge/` altında Python dize modülleri olarak (PyInstaller kuralı) dilim dilim kurulur. Dilimler boyunca eski arayüz varsayılan kalır, yenisi `SPES_UI=yorunge` ile açılır; son dilimde yenisi varsayılan olur ve eski `ui/*.py`, `assets/workspace.css` ile eski görünüm testleri silinir. Ekranlar host yanıtlarından kurulan tek bir görünüm modeli adaptöründen çizilir; host'un vermediği bilgi "Bilinmiyor" veya kapalı denetimdir.

**Tech Stack:** Python 3.13, pywebview + WebView2, düz JS (tek script bloğu), CSS; Node yalnız sözdizimi ve fizik testleri için.

**Spec:** Fides tasarımı `codex/spes-v2-design` @ `ab5ce2c`, dizin `design/` (CONTRACT.md, functions.md, flows.md, motion.md, components.md, tokens.css, visual-values.json, screens/*). Motor tasarımı: `docs/superpowers/specs/2026-12-17-spes-v2-agent-management-design.md`.

## Global Constraints

- Kaynak: tasarım dosyaları yalnız `ab5ce2c`'den okunur; `design/**` Fides'e aittir, bu dala kopyalanmaz. Taşınan her modülün başında kaynak commit yazılır.
- Hareket katsayıları ve `tokens.css` değerleri birebir korunur (B2 kullanıcı onaylı).
- Prototipe ait olanlar üretime girmez: `demo.js`, örnek veriler (Atlas, İŞ 024), `#scenario`/`#phase` seçicileri, "Örnek yazımı tamamla", "Örnek görevi bitir".
- Model, ajan, dosya ve host metni yalnız `textContent` ile yerleşir. Dinamik veriyle `innerHTML` yok.
- Telefon kodu ve sırlar DOM'a, loga, olaya girmez.
- Durdur her ekranda erişilebilir, model çağırmaz.
- Sohbet `coordination_route` çağırmaz.
- Yazma isteği tek `client_request_id` (≤80 ASCII) taşır; yeniden denemede aynı kimlik kullanılır. Yanıt kaybı, zaman aşımı veya eski sürüm yanıtında yeniden gönderilmez, durum yeniden okunur.
- Doğrulanmış (yeşil) durum yalnız host kanıtıyla: görev, deneme ve kaynakla eşleşen `verified=true`.
- Tek `<script>` bloğu; `ui.app_js`-benzeri `APPLICATION_JS / SCRIPT_DOCUMENT / SCRIPT_PARTS` dışa aktarımları korunur.
- Sabit test sayısı yazılmaz; koşuda gerçek sayı raporlanır.
- Sağlayıcılar ad + renkle gösterilir (logo kararı kullanıcıda bekliyor).
- Ajan adları: `claude`=Fatum, `codex`=Fides, `antigravity`=Eos.

## Review Focus

1. Yanıt kaybı veya zaman aşımında yazma isteğinin ikinci kez gönderilmesi → beklenen: yeniden okuma, aynı kimlik. (Görev 1 `test_lost_reply_rereads_instead_of_resending`)
2. Ajan raporu "bitti" dediğinde yeşil sayaç → beklenen: "Rapor geldi", sayaç artmaz. (Görev 2 `test_reported_without_host_proof_is_not_verified`)
3. Lider ayrılmışken yeni alt iş → beklenen: merkez "Lider seç", yeni iş kapalı. (Görev 2 `test_no_leader_disables_spawn`)
4. Uzun Türkçe metin ve HTML içeren model çıktısı → beklenen: düz metin, taşma yok. (Görev 1 `test_dynamic_text_never_uses_innerhtml`)
5. Durdur'a basıldığında bekleyen istekler → beklenen: hepsi geçersiz, fizik döngüsü durur. (Görev 1 `test_stop_calls_host_without_model`, Görev 2 `test_stop_freezes_orbit`)

---

### Task 1: Yörünge çerçevesi ve köprü adaptörü

**Files:**
- Create: `ui/yorunge/__init__.py`, `ui/yorunge/tokens.py` (TOKENS_CSS), `ui/yorunge/styles.py` (FRAME_CSS), `ui/yorunge/shell.py` (SHELL_MARKUP), `ui/yorunge/js_core.py` (JAVASCRIPT), `ui/yorunge/app_js.py` (SCRIPT_PARTS, APPLICATION_JS, SCRIPT_DOCUMENT), `ui/yorunge/document.py` (`build_document() -> str`)
- Modify: `gui.py` (`_HTML` seçimi: `SPES_UI=yorunge` ise yeni doküman)
- Test: `tests/test_yorunge_shell.py`

**Interfaces:**
- Produces (JS, global `SpeS` nesnesi): `SpeS.call(name, args, {write}) -> Promise<{ok, data, error_code, duplicate}>`; `SpeS.requestId(kind) -> string`; `SpeS.el(tag, cls, text) -> Element`; `SpeS.route(key)`; `SpeS.register(key, {title, group, render(view), refresh()})`; `SpeS.stopAll()`; host kancaları `onWakeDetected`, `onWakeTimeout`, `onVoiceResult` ve `window.SpeSNotionTools.update` tanımlı (gövdesi ilgili dilimde dolar).
- Produces (Python): `ui.yorunge.document.build_document() -> str`.

- [ ] Testleri yaz: `test_single_script_block`, `test_no_remote_resources`, `test_api_names_are_public_gui_methods` (JS'teki `api.x` adları `gui.Api` public metotlarının alt kümesi), `test_host_hooks_defined`, `test_dynamic_text_never_uses_innerhtml` (innerHTML yalnız sabit SVG sabitlerine), `test_stop_calls_host_without_model` (Durdur yolu yalnız `chat_cancel`, `desktop_task_stop`, `desktop_operator_stop`, `job_control(stop)` çağırır), `test_lost_reply_rereads_instead_of_resending` (Node ile: timeout sonrası aynı yazma ikinci kez çağrılmaz), `test_request_id_is_ascii_and_bounded`, `test_tokens_match_design_values` (motion katsayıları visual-values ile aynı sabit tablo), `test_env_switch_selects_document`.
- [ ] Çalıştır, başarısız olduklarını gör.
- [ ] Modülleri yaz: tokens birebir, çerçeve (marka, Menü/Ctrl+K dizini 4 grup, proje düğmesi, tema, Durdur, pencere düğmeleri, sürükleme bölgesi, çift tıkla büyüt), adaptör.
- [ ] `python -B -m unittest tests.test_yorunge_shell` geçer; `scripts/check_python_syntax.py` geçer.
- [ ] Commit.

### Task 2: İş ağacı ve yörünge fiziği

**Files:**
- Create: `ui/yorunge/js_orbit.py` (orbit.js fiziği, demo bağımlılıkları adaptöre çevrilmiş), `ui/yorunge/js_tree.py` (görünüm modeli + kartlar + alt işler + ayrıntı + yönerge), `ui/yorunge/tree_css.py`
- Modify: `core/long_job.py` (IR-C01: `public()` görev başına `source_head, verified, reviewer, last_failure, evidence` özetini ve `deliveries` listesini verir; tüm defter ve dosya yolları verilmez)
- Test: `tests/test_yorunge_tree.py`, `tests/test_task_delivery.py` (public alanları)

**Interfaces:**
- Consumes: `job_list()`, `chat_status().active_conversation.{team, team_lead, team_version, team_events}`, `chat_set_team_member`, `chat_set_team_lead(cid, agent, expected_version)`.
- Produces: `treeModel(status, jobs) -> {team:{leader_id, can_spawn, version, members[]}, tasks[], deliveries[], counts:{verified, reported}}` (saf fonksiyon, Node'da sınanır).

- [ ] Testler: `test_reported_without_host_proof_is_not_verified`, `test_no_leader_disables_spawn`, `test_detached_member_open_task_is_unassigned`, `test_stale_team_version_rereads`, `test_stop_freezes_orbit`, `test_orbit_constants_read_from_tokens`, `test_orbit_sleeps_after_settle` (Node, sahte rAF), `test_threshold_formula` (T = clamp(0.078·w, 72, 110)), `test_public_carries_delivery_summary_without_paths`.
- [ ] Başarısızlığı gör → uygula → geçir → commit.
- [ ] IR-C04 farkları (TeamCommand/WriterReceipt/PrivateStopReceipt, `team.private_start`) motorda yoksa Fides'e entegrasyon isteği yaz; arayüz bu eylemleri kapalı ve "Bilinmiyor" gösterir.

### Task 3: Sohbet ve Yeni iş

**Files:** `ui/yorunge/js_chat.py`, `ui/yorunge/js_start.py`, `ui/yorunge/chat_css.py`; Test: `tests/test_yorunge_chat.py`
**Interfaces:** Consumes çağrı 7–22 (functions.md), `coordination_route` yalnız Yeni iş'te.
- [ ] Testler: `test_chat_never_routes_work`, `test_send_reuses_request_id_on_retry`, `test_plan_only_starts_nothing`, `test_permission_change_drops_preview`, `test_attachments_render_as_text`, eski `test_chat_queue_frontend`, `test_chat_task_entry`, `test_space_isolation`, `test_permission_selection` kurallarının yeni karşılıkları.
- [ ] Başarısızlık → uygulama → geçir → commit.

### Task 4: Kurulum, bağlantılar, sağlık, projeler

**Files:** `ui/yorunge/js_setup.py`; Test: `tests/test_yorunge_setup.py`
**Interfaces:** çağrı 29, 44, 46, 57–60, 64, 68–71.
- [ ] Testler: `test_api_key_never_echoed`, `test_first_health_read_is_not_a_warning`, `test_project_remove_requires_current_list`, eski `test_setup_wizard`, `test_environment_health_card`, `test_project_remove`, `test_api_onboarding` kurallarının karşılıkları. → commit.

### Task 5: İş defteri, istekler, limitler, ekip

**Files:** `ui/yorunge/js_jobs.py`; Test: `tests/test_yorunge_jobs.py`
**Interfaces:** çağrı 1–6, 19, 23–25, 48, 86, 95, 96; `job_list` (sahibi bu ekran), `natural_deny` (İstekler ekranında Reddet).
- [ ] Testler: `test_resume_only_current_record`, `test_approval_bound_to_generation`, `test_expired_request_is_not_approval`, `test_writer_recovery_requires_confirmation`, eski `test_resume_card`, `test_card_action_errors`, `test_permission_continuation_ui` karşılıkları. → commit.

### Task 6: Masaüstü, tanılama, onarım, önizleme

**Files:** `ui/yorunge/js_tools.py`; Test: `tests/test_yorunge_tools.py`
**Interfaces:** çağrı 31, 33–43, 47, 54–56, 61–67, 74–76; `diagnostics_prepare_repair` sahibi Onarım.
- [ ] Testler: `test_window_change_cuts_input`, `test_operator_and_task_stop_are_separate`, `test_failed_test_never_shown_as_pass`, `test_preview_generation_cancelled_on_chat_change`, eski `test_desktop_task_ui`, `test_investigation_*_frontend`, `test_repair_plan_panel`, `test_app_preview`, `test_work_panel_preview`, `test_self_diagnostics_ui` karşılıkları. → commit.

### Task 7: Ses, telefon, hafıza, beceriler, güvenlik, ücretsiz, ayarlar

**Files:** `ui/yorunge/js_misc.py`; Test: `tests/test_yorunge_misc.py`
**Interfaces:** çağrı 5, 26–28, 32, 45, 49–53, 72–73, 77–94.
- [ ] Testler: `test_mobile_code_never_in_dom`, `test_free_channel_consent_per_channel`, `test_guard_actions_only_from_host`, `test_push_to_talk_releases_on_blur`, eski `test_free_chat*`, `test_security_hardening`, `test_mobile_server` arayüz kuralları. → commit.

### Task 8: Geçiş: yeni arayüz varsayılan, eskisi silinir

**Files:**
- Delete: `ui/app_js.py, document.py, js_*.py, shell.py, styles.py, theme.py`, `assets/workspace.css`, eski görünüm testleri (`test_gui_modern_theme`, `test_gui_design_system`, `test_calm_main_screen`, `test_gui_compact*`, `test_ui_layout`, `test_claude_ui` …)
- Modify: `gui.py`, `scripts/check_gui_javascript.py`, `scripts/verify_desktop_package.py`, `SpeS.spec`, `tests/test_gui_frontend_boundary.py`, karışık test dosyaları (yalnız arayüz testleri yeni karşılığına taşınır)
- [ ] Önce tam koşu, kırılan her testi listele: "görünüm" → sil; "kural" → Görev 1–7'deki karşılığını göster, yoksa ekle. Liste `docs/superpowers/plans/2026-12-18-yorunge-rule-ledger.md` olarak kaydedilir.
- [ ] `check_python_syntax`, `check_gui_javascript`, `run_safe_tests` geçer → commit.

### Task 9: Gerçek pencerede kabul

- [ ] `SPES_DESKTOP_GLASS=0` ile kaynak SpeS'i aç; 22 ekran, iki tema, klavye, Durdur yolları gözlemlenir.
- [ ] WebView2'de motion.md "C · Son ölçüm yöntemi" ile 60 fps ölçümü; DPI, yenileme hızı ve sonuç kaydedilir (LIVE VERIFIED yalnız bu ölçümle).
- [ ] Paket kurma, push, PR kullanıcı onayı olmadan yapılmaz.
