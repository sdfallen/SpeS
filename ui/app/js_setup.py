"""Kurulum ekranları: İlk açılış, Bağlantılar, Ortam sağlığı, Projeler.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js setup/accounts/health/projects,
flows.md 1). Durumlar host'tan okunur: ``onboarding_status``, ``environment_health``,
``chat_status.projects``. API anahtarı yalnız parola kutusunda durur; gönderilir gönderilmez
kutu boşaltılır, ekran durumuna veya olaylara yazılmaz. Proje kaldırma yerel klasörü silmez.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  // Kart sırası iş ağacıyla aynı renkler: 0 Fides, 1 Eos, 2 Fatum. Host sağlayıcı anahtarları.
  var PROVIDERS = [
    { id: 'codex', name: 'Fides', vendor: 'OpenAI · Codex', account: 'account', install: 'install', key: true },
    { id: 'gemini', name: 'Eos', vendor: 'Google · Antigravity', account: 'account_agy', install: 'install_agy', key: true },
    { id: 'claude', name: 'Fatum', vendor: 'Anthropic · Claude', account: 'account', install: 'install', key: false }
  ];
  var STATE_TEXT = { ready: 'Hazır', pending: 'Giriş penceresi açık', unverified: 'Doğrulanmadı', missing: 'Giriş gerekli',
                     not_installed: 'Araç kurulmadı', unknown: 'Bilinmiyor' };
  var CHECK_LABEL = { python: 'Python', git: 'Git', folder: 'Proje klasörü', project_folder: 'Proje klasörü', squad: 'Squad',
                      codex: 'Codex (Fides)', codex_cli: 'Codex (Fides)', antigravity: 'Antigravity (Eos)', agy: 'Antigravity (Eos)',
                      antigravity_cli: 'Antigravity (Eos)', claude: 'Claude Code (Fatum)', claude_cli: 'Claude Code (Fatum)' };

  SpeS.providerCards = function (onboarding) {
    var providers = (onboarding && onboarding.providers) || null;
    return PROVIDERS.map(function (p) {
      var info = providers && providers[p.id], state = 'unknown';
      if (info) {
        state = info.ready ? 'ready' : info.login_pending ? 'pending' : !info.installed ? 'not_installed'
          : info.verification_status === 'unverified' || info.configured ? 'unverified' : 'missing';
      }
      return { id: p.id, name: p.name, vendor: p.vendor, state: state, label: STATE_TEXT[state],
               message: info ? String(info.auth_message || '') : '', method: info ? info.method || '' : '',
               account: p.account, install: p.install, key: p.key };
    });
  };
  SpeS.healthSummary = function (health) {
    var checks = health && Array.isArray(health.checks) ? health.checks : [];
    if (!health || !health.checked_at || !checks.length) {
      var diag = (health && health.diagnostics) || {};
      if (diag.error) return { phase: 'error', text: 'Denetim yapılamadı: ' + diag.error, rows: [] };
      // Motor, proje seçili değilken denetlenecek bir şey olmadığını boş ve "ok" yanıtla bildirir.
      if (health && health.status === 'ok' && !checks.length && !diag.refreshing) {
        return { phase: 'empty', text: 'Bu konuşmada proje seçili değil; yalnız bilgisayar ölçümleri gösteriliyor', rows: [] };
      }
      return { phase: 'empty', text: 'Henüz kontrol edilmedi', rows: [] };
    }
    var tone = { ok: 'yes', warn: 'warn', blocked: 'no', unknown: '' };
    var rows = checks.map(function (c) {
      return { id: c.id, label: CHECK_LABEL[c.id] || String(c.id || 'Kontrol'), status: c.status, tone: tone[c.status] || '',
               summary: String(c.summary_tr || ''), fix: String(c.fix_tr || '') };
    });
    var worst = health.status;
    return { phase: worst === 'ok' ? 'verified' : worst === 'blocked' ? 'error' : worst === 'warn' ? 'limited' : 'empty',
             text: worst === 'ok' ? 'Ortam hazır' : worst === 'blocked' ? 'Engelleyen sorun var' : worst === 'warn' ? 'Dikkat gereken kontrol var' : 'Durum bilinmiyor',
             rows: rows, checkedAt: health.checked_at };
  };
  // Host'un remove_project karşılaştırmasıyla aynı küme (proje yoksa varsayılan proje).
  SpeS.projectConversations = function (status, projectId) {
    return ((status && status.conversations) || []).filter(function (c) {
      return (c.project_id || 'squad-pilot') === projectId;
    }).map(function (c) { return c.id; });
  };
  SpeS.submitKey = function (provider, input) {
    var key = String(input.value || '').trim();
    input.value = '';
    if (key.length < 10 || key.length > 1024) {
      return Promise.resolve({ ok: false, data: null, error: 'Geçerli API anahtarını gir.', error_code: 'invalid_key', duplicate: false });
    }
    return SpeS.call('onboarding_begin', ['key', provider, key], { write: true });
  };

  var st = { onboarding: null, health: null, stats: null, busy: '', notice: '', poll: 0 };
  function notice(text) { st.notice = String(text || ''); }
  function rerender() { ['setup', 'accounts', 'health', 'projects'].forEach(function (k) { SpeS.rerender(k); }); }
  function readOnboarding(force) {
    return SpeS.call('onboarding_status', [!!force]).then(function (r) {
      if (r.ok) st.onboarding = r.data || {};
      else notice(r.error);
      var job = st.onboarding && st.onboarding.job, auto = st.onboarding && st.onboarding.auto_setup;
      var pending = SpeS.providerCards(st.onboarding).some(function (c) { return c.state === 'pending'; });
      var busy = (job && job.state === 'running') || (auto && (auto.state === 'running' || auto.state === 'stopping')) || pending;
      if (busy && !st.poll) st.poll = setInterval(function () { readOnboarding(false).then(rerender); }, 1500);
      if (!busy && st.poll) { clearInterval(st.poll); st.poll = 0; }
      return r;
    });
  }
  function readStatus() {
    return SpeS.call('chat_status', []).then(function (r) { if (r.ok) SpeS.state.status = r.data || {}; return r; });
  }
  function act(name, args, done) {
    st.busy = name;
    rerender();
    return SpeS.call(name, args, { write: true }).then(function (r) {
      st.busy = '';
      if (!r.ok) notice(r.error); else if (done) done(r.data);
      return r;
    });
  }
  function goButton(label, key, cls) { var b = SpeS.button(label, null, cls || ''); b.dataset.go = key; return b; }
  function noticeLine() { return st.notice ? SpeS.el('p', 'muted', st.notice) : null; }

  // ---- Kurulum ----
  function renderSetup(scene) {
    var auto = (st.onboarding && st.onboarding.auto_setup) || {};
    var running = auto.state === 'running' || auto.state === 'stopping';
    if (running) scene.appendChild(SpeS.signal('running', 'Hazırlanıyor · ' + (auto.current_label || 'sıradaki araç') +
      ' (' + ((auto.done || []).length) + '/' + (auto.total || 0) + ')'));
    else if (auto.state === 'partial' || Object.keys(auto.failed || {}).length) scene.appendChild(SpeS.signal('limited', 'Bazı araçlar kurulamadı'));
    var control;
    if (running) control = SpeS.button('Durdur', function () { act('onboarding_auto', ['stop']).then(function () { return readOnboarding(true); }).then(rerender); }, 'risk');
    else if (auto.state === 'ready' || auto.state === 'done') control = SpeS.tag('Hazır', 'ok');
    else control = SpeS.button('Hazırla', function () {
      SpeS.confirm('Araçlar indirilsin mi?', [SpeS.field('İndirme', auto.download || 'Bilinmiyor'),
        SpeS.field('Kapsam', 'Yalnız SpeS’in kendi araçları kurulur. Hesap girişi ayrıca yapılır.')], 'Hazırla', function () {
        act('onboarding_auto', ['prepare']).then(function () { return readOnboarding(true); }).then(rerender);
      });
    }, 'accent');
    var ready = SpeS.providerCards(st.onboarding).filter(function (c) { return c.state === 'ready'; }).length;
    scene.appendChild(SpeS.group('', [
      SpeS.item('Otomatik hazırlık', 'Codex, Antigravity ve Claude Code araçlarını kurar · ' + (auto.download || 'boyut bilinmiyor'), control),
      SpeS.item('Ajan hesapları', st.onboarding ? ready + ' / 3 ajan bağlı' : 'Okunuyor…', goButton('Bağlantılar', 'accounts')),
      SpeS.item('Ortam', 'Python, Git ve proje klasörü', goButton('Kontrol et', 'health')),
      SpeS.item('Ücretsiz sohbet', 'Kendi anahtarınla, kurulum gerekmeden', goButton('Aç', 'free'))]));
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- Bağlantılar ----
  function keyForm(card) {
    var form = SpeS.el('form', '');
    var label = SpeS.el('label', '', 'API anahtarı');
    var input = SpeS.el('input');
    input.type = 'password';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.maxLength = 1024;
    input.placeholder = 'Anahtarı yapıştır';
    label.appendChild(input);
    form.appendChild(label);
    var row = SpeS.el('div', 'actions');
    var save = SpeS.el('button', 'accent', 'Anahtarı doğrula');
    save.type = 'submit';
    row.appendChild(save);
    row.appendChild(SpeS.button('Vazgeç', function () { SpeS.panel.close(); }));
    form.appendChild(row);
    form.appendChild(SpeS.el('p', 'muted', (st.onboarding && st.onboarding.api_billing_note) ||
      'API anahtarı kullanımı sağlayıcının API kotasına tabidir.'));
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      SpeS.submitKey(card.id, input).then(function (r) {
        SpeS.panel.close();
        SpeS.toast(r.ok ? card.name + ' anahtarı doğrulanıyor…' : r.error);
        return readOnboarding(true);
      }).then(rerender);
    });
    return form;
  }
  function renderAccounts(scene) {
    var job = (st.onboarding && st.onboarding.job) || {};
    if (job.state === 'running') scene.appendChild(SpeS.signal('running', job.message || 'Bağlantı hazırlanıyor'));
    else if (job.state === 'failed') scene.appendChild(SpeS.signal('error', job.message || 'Bağlantı kurulamadı'));
    else if (!st.onboarding) scene.appendChild(SpeS.signal('loading', 'Oturumlar okunuyor'));
    var rows = SpeS.providerCards(st.onboarding).map(function (card) {
      var busy = job.state === 'running' || card.state === 'pending';
      var acts = SpeS.el('div', 'actions');
      if (!st.onboarding) acts.appendChild(SpeS.tag('Okunuyor…'));
      else if (card.state === 'ready') acts.appendChild(SpeS.tag('Bağlı', 'ok'));
      else if (card.state === 'pending') acts.appendChild(SpeS.tag('Giriş penceresi açık', 'warn'));
      else {
        var main = card.state === 'not_installed'
          ? SpeS.button('Aracı kur', function () { act('onboarding_begin', [card.install, card.id, '']).then(function () { return readOnboarding(true); }).then(rerender); })
          : SpeS.button('Bağlan', function () { act('onboarding_begin', [card.account, card.id, '']).then(function () { return readOnboarding(true); }).then(rerender); });
        main.disabled = busy;
        acts.appendChild(main);
        if (card.key) {
          var key = SpeS.button('Anahtarla', function () { SpeS.panel.open(card.name + ' · API anahtarı', [keyForm(card)], { center: true }); });
          key.disabled = busy;
          acts.appendChild(key);
        }
      }
      var sub = !st.onboarding ? card.vendor : card.vendor + (card.state === 'ready' ? (card.method === 'account' ? ' · hesapla' : card.method && card.method !== 'none' ? ' · API anahtarıyla' : '')
        : card.message ? ' · ' + card.message : ' · ' + card.label);
      return SpeS.item(card.name, sub, acts);
    });
    var refresh = SpeS.button('Yeniden denetle', function () {
      act('onboarding_refresh', []).then(function () { return readOnboarding(true); }).then(rerender);
    });
    scene.appendChild(SpeS.group('', rows));
    var tail = SpeS.el('div', 'actions'); tail.appendChild(refresh); scene.appendChild(tail);
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- Ortam sağlığı ----
  function renderHealth(scene) {
    var sum = SpeS.healthSummary(st.health), checking = st.busy === 'environment_health';
    scene.appendChild(SpeS.signal(checking ? 'loading' : sum.phase, checking ? 'Ortam okunuyor' : sum.text));
    var tone = { ok: 'ok', warn: 'warn', blocked: 'no' }, word = { ok: 'Hazır', warn: 'Dikkat', blocked: 'Engel' };
    var rows = sum.rows.map(function (row) {
      return SpeS.item(row.label, row.summary + (row.fix && row.status !== 'ok' ? ' · ' + row.fix : ''),
                       SpeS.tag(word[row.status] || 'Bilinmiyor', tone[row.status] || 'muted'));
    });
    if (rows.length) scene.appendChild(SpeS.group('', rows));
    var acts = SpeS.el('div', 'actions');
    var again = SpeS.button('Yeniden kontrol et', function () { checkHealth(true); });
    again.disabled = checking;
    acts.appendChild(again);
    scene.appendChild(acts);
    var s = st.stats;
    var pct = function (v) { return '%' + Number(v || 0).toLocaleString('tr-TR', { maximumFractionDigits: 1 }); };
    scene.appendChild(SpeS.group('Bu bilgisayar', s ? [
      SpeS.item('Bellek', pct(s.mem) + ' kullanımda' + (s.low_spec ? ' · düşük donanım modu' : '')),
      SpeS.item('İşlemci', pct(s.cpu)), SpeS.item('Disk', pct(s.disk) + ' dolu')] : ['Henüz ölçüm yok.']));
    var tools = SpeS.el('div', 'actions');
    tools.appendChild(SpeS.button('Ajan bağlantısını sına', function () {
      act('provider_probe', []).then(function (r) { SpeS.toast(r.ok ? 'Sağlayıcı bağlantısı yanıt verdi.' : 'Sınama başarısız: ' + r.error); rerender(); });
    }));
    tools.appendChild(SpeS.button('Yerel köprüyü sına', function () {
      SpeS.call('ping', []).then(function (r) { SpeS.toast(r.ok && r.data && r.data.online ? 'Yerel köprü yanıt veriyor.' : 'Yerel köprü yanıt vermedi.'); });
    }));
    tools.appendChild(SpeS.button('Uygulama olayları', openUiEvents));
    scene.appendChild(SpeS.more('Gelişmiş', [tools]));
    var n = noticeLine(); if (n) scene.appendChild(n);
  }
  // Motor denetimi arka planda yapar: ilk yanıt "kontrol ediliyor" olabilir. Ekran açıkken
  // sonuç gelene dek kısa aralıklarla yeniden sorulur (yeniden denetim başlatmadan).
  function checkHealth(force, tries) {
    tries = tries || 0;
    st.busy = 'environment_health';
    if (!tries && SpeS.state.screen === 'health') rerender();
    return Promise.all([SpeS.call('environment_health', [!!force && !tries]), SpeS.call('get_stats', [])]).then(function (r) {
      var data = r[0].ok ? r[0].data || null : null;
      if (r[0].ok) st.health = data; else notice(r[0].error);
      if (r[1].ok && r[1].data && typeof r[1].data.cpu === 'number') st.stats = r[1].data;
      if (data && data.diagnostics && data.diagnostics.refreshing && tries < 20 && SpeS.state.screen === 'health') {
        setTimeout(function () { checkHealth(false, tries + 1); }, 1500);
        return;
      }
      st.busy = '';
      rerender();
    });
  }
  function openUiEvents() {
    SpeS.call('ui_events', []).then(function (r) {
      var items = r.ok && r.data ? (Array.isArray(r.data) ? r.data : r.data.events || []) : [];
      SpeS.panel.open('Uygulama olayları', items.length ? items.slice(-40).reverse().map(function (e) {
        var at = e && e.at ? new Date(e.at * 1000).toLocaleTimeString('tr-TR') : 'Olay';
        return SpeS.field(at, e && (e.text || e.message || e.kind) ? (e.text || e.message || e.kind) : String(e));
      }) : [r.ok ? 'Kayıtlı olay yok.' : 'Olaylar okunamadı: ' + r.error]);
    });
  }

  // ---- Projeler ----
  function renderProjects(scene) {
    var status = SpeS.state.status || {}, list = Array.isArray(status.projects) ? status.projects : [];
    var current = SpeS.currentProject();
    var rows = list.map(function (p) {
      var control;
      if (current && current.id === p.id) control = SpeS.tag('Seçili', 'ok');
      else {
        control = SpeS.button('Seç', function () {
          act('project_select', [p.id]).then(readStatus).then(function () { SpeS.loadStatus(); rerender(); });
        });
        control.disabled = !p.exists;
      }
      return SpeS.item(p.name || p.id, p.exists ? (p.workflow === 'warband' ? 'Korumalı proje' : 'Yerel klasör') : 'Klasör bulunamadı', control);
    });
    scene.appendChild(SpeS.group('', rows.length ? rows : ['Listede proje yok.']));
    var add = SpeS.el('div', 'actions');
    add.appendChild(SpeS.button('Klasör ekle', function () {
      act('project_pick_add', []).then(function (r) {
        if (r.ok && r.data && r.data.project) SpeS.toast((r.data.project.name || 'Proje') + ' eklendi.');
        return readStatus();
      }).then(function () { SpeS.loadStatus(); rerender(); });
    }, 'accent'));
    scene.appendChild(add);
    if (current) {
      var ids = SpeS.projectConversations(status, current.id);
      var remove = SpeS.button('Listeden kaldır', function () {
        SpeS.confirm('Proje listeden kaldırılsın mı?', [
          SpeS.field(current.name || current.id, 'Klasör ve dosyaları silinmez; yalnız SpeS listesinden çıkar.'),
          SpeS.field('Sohbetler', ids.length + ' konuşma silinir (yerel kurtarma kopyasıyla).')], 'Listeden kaldır', function () {
          act('project_remove', [current.id, ids, true]).then(function (r) {
            if (r.ok) SpeS.toast('Proje listeden kaldırıldı. Klasör yerinde.');
            return readStatus();
          }).then(function () { SpeS.loadStatus(); rerender(); });
        });
      }, 'risk');
      remove.disabled = current.id === 'squad-pilot';
      var purge = SpeS.button('Sohbetlerini sil', function () {
        SpeS.confirm('Projenin sohbetleri silinsin mi?', [SpeS.field(current.name || current.id, ids.length + ' konuşma silinir. Klasör ve dosyalar kalır.')],
          'Sohbetleri sil', function () {
            act('chat_delete_project', [current.id, ids, true, '']).then(function (r) {
              if (r.ok) SpeS.toast('Proje sohbetleri silindi.');
              return readStatus();
            }).then(function () { SpeS.loadStatus(); rerender(); });
          });
      }, 'risk');
      purge.disabled = !ids.length;
      scene.appendChild(SpeS.more('Seçili proje: ' + (current.name || current.id), [
        SpeS.item('Listeden kaldır', 'Klasör yerinde kalır; ' + ids.length + ' konuşma silinir.', remove),
        SpeS.item('Sohbetlerini sil', ids.length + ' konuşma; dosyalara dokunulmaz.', purge)]));
    }
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  SpeS.register('setup', { render: renderSetup, refresh: function () { return readOnboarding(false).then(rerender); },
                           leave: function () { clearInterval(st.poll); st.poll = 0; } });
  SpeS.register('accounts', { render: renderAccounts, refresh: function () { return readOnboarding(false).then(rerender); },
                              leave: function () { clearInterval(st.poll); st.poll = 0; } });
  SpeS.register('health', { render: renderHealth, refresh: function () { return checkHealth(false); } });
  SpeS.register('projects', { render: renderProjects, refresh: function () { return readStatus().then(rerender); } });
})();
"""
