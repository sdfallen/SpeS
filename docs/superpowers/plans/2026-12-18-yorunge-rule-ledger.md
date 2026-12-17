# Yörünge geçişi · kural defteri

18 Aralık 2026. Eski arayüz (`ui/*.py`, `assets/workspace.css`) silindi; yeni arayüz `ui/yorunge/`. Bu defter, eski arayüz testlerinin hangi kuralı koruduğunu ve kuralın yeni arayüzde nerede sınandığını gösterir.

**Sınıflandırma:**

- **Görünüm:** Eski arayüzün işaretlemesine, CSS'ine veya kimliklerine bağlı testler. Yeni tasarımda karşılığı yoktur ve silindi.
- **Kural:** Davranış veya güvenlik kuralı koruyan testler. Yeni teste taşındı.

Arka uç testleri (aynı dosyada kalan Python testleri) olduğu gibi korundu.

## Tümüyle silinen test dosyaları

| Dosya | Tür | Yeni karşılık |
|---|---|---|
| test_calm_main_screen, test_gui_compact_layout, test_gui_design_system, test_gui_modern_theme, test_gui_wave2_status, test_gui_live_activity, test_claude_ui, test_ui_layout | Görünüm | Yörünge düzeni: test_yorunge_shell (çerçeve), tarayıcıda 22 ekran × 1366/360 taşma kontrolü |
| test_gui_frontend_boundary | Kural | Aşağıdaki kurallar test_yorunge_shell `BoundaryTests` ve `DocumentTests` içinde sınanıyor: köprü yüzeyi, yalnız Python modülü, uzak kaynak yok, tek betik, statik içe aktarma |
| test_card_action_errors | Kural | Hata yanıtı yeniden gönderilmez, durum yeniden okunur: test_yorunge_shell `test_lost_reply_rereads_instead_of_resending`, `test_write_retry_reuses_request_id` |
| test_chat_queue_frontend | Kural | Tek etki: `test_draft_keeps_request_id_until_success`. Durdur sonrası geç yanıt: `test_stop_invalidates_pending_writes`. Sohbet iş başlatmaz: `test_chat_never_routes_work` |
| test_environment_health_card | Kural | İlk okuma uyarı değil: `test_first_health_read_is_not_a_warning`. Host metni düz metin: her modülde `innerHTML` yasağı |
| test_investigation_frontend, test_investigation_permissions_frontend | Kural | İzin yalnız host kimlikleriyle: test_yorunge_tools `test_scope_binding_requires_host_identities` |
| test_notion_tools_ui | Görünüm | Notion ajanı kaldırılmıştı; `window.SpeSNotionTools.update` kancası yalnız olay yayar (`test_host_hooks_defined`) |
| test_alert_card, test_chat_keyboard, test_diagnostics_poll, test_elevation_ui, test_gui_connection_polling, test_permission_continuation_ui | Görünüm/Kural | Uyarı eylemleri yalnız host listesinden: `test_guard_actions_only_from_host`. Otomatik onay yok: `test_no_html_injection_and_no_auto_approval` |

## Karışık dosyalardan çıkarılan arayüz testleri

| Dosya · test | Yeni karşılık |
|---|---|
| test_app_preview · çerçeve kutusu, köken, sekmeler | `test_preview_frame_is_sandboxed_without_same_origin`, `test_image_preview_accepts_only_raster_types` |
| test_resume_card · test_3 (arayüz) | İş defteri `jobActions`, sohbette taslak: `test_job_actions_follow_status` |
| test_security_hardening · Tam Yetki risk açıklaması | test_yorunge_misc `test_full_access_explains_the_risk_before_turning_on` |
| test_security_hardening · CSP | `ui.yorunge.document.DOCUMENT_POLICY` (aynı test, yeni modül) |
| test_gui_compact · imza, mobil kopyala, büyüt | `test_creator_signature_is_kept`, `test_mobile_code_never_in_view`, pencere düğmeleri çerçevede |
| test_agent_permissions · varsayılan salt okuma, test_message_intent, test_permission_selection | `test_chat_sends_read_only`, `test_start_plan_confirms_write`, `test_start_sends_selected_permission_with_request_id` |
| test_chat_task_entry, test_desktop_task_ui · tek giriş | Yeni iş tek başlatma yeri: `test_chat_never_routes_work`, `test_start_stops_after_handled_route` |
| test_conversation_delete, test_project_remove · onay | Sohbet ve Projeler `SpeS.confirm`; `test_project_remove_requires_current_list` |
| test_reliability_evidence · devam taslağı gönderilmez | Sohbet `prepareResume` → Yeni iş taslağı, gönderim yok |
| test_free_chat, test_free_chat_codex · sayfa | `test_free_channel_consent_per_channel`, `test_free_key_cleared_after_connect` |
| test_api_onboarding · parola alanı | `test_key_field_is_a_password_field`, `test_api_key_never_echoed_or_kept` |
| test_self_diagnostics_ui · kart | Tanılama ekranı; yanlış başarı yok: `test_failed_test_never_shown_as_pass` |
| test_space_isolation · Sohbet/İş ayrımı | Sohbet ekranında iki sekme, sohbet salt okuma |
| test_one_request_job · iş içi talimat katlanır | Aynı test, `ui.yorunge.js_chat` üzerinde |
| test_window_glass · cam zemini | Aynı test, `ui.yorunge.document.GLASS_CSS` üzerinde |
| test_repair_plan_panel, test_setup_wizard, test_work_panel_preview | Köprü ve arka uç testleri kaldı; arayüz kuralları test_yorunge_tools ve test_yorunge_setup içinde |
| test_model_routing · `_HTML` metni | Köprü kısmı kaldı |
| test_chat_model_defaults, test_agent_chat, test_attached_desktop, test_auto_setup, test_response_style, test_warband_squad_status, test_notion_frontend_integration | Görünüm; Ekip ekranında model seçimi |

## Diğer değişiklikler

- **Paket onarımı ve öz teşhis:** `workspace.css` artık paketlenmiyor. Onarım izin listesinde iki marka dosyası var (ico ve 48 px png); kısmi hata geri alma testi geçerliliğini koruyor.
- **Pencere zemini:** Rengi Yörünge gecesine çevrildi (`#071311` / `#f2f8f5`).
- **Simgeler:** Uygulama simgesi ve Android başlatıcı yeni iki elipsli logoya geçti (`scripts/build_brand_assets.py`).
