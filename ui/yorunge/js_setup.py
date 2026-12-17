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
  var CHECK_LABEL = { python: 'Python', git: 'Git', folder: 'Proje klasörü', squad: 'Squad', codex: 'Codex (Fides)',
                      antigravity: 'Antigravity (Eos)', agy: 'Antigravity (Eos)', claude: 'Claude Code (Fatum)' };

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
  function unit(title, sub, control) {
    var row = SpeS.el('div', 'unit'), info = SpeS.el('div');
    info.appendChild(SpeS.el('strong', '', title));
    if (sub) info.appendChild(SpeS.el('p', 'muted', sub));
    row.appendChild(info);
    if (control) row.appendChild(control);
    return row;
  }
  function stamp(eyebrow, big, sub) {
    var s = SpeS.el('div', 'stamp');
    s.appendChild(SpeS.el('span', '', eyebrow));
    s.appendChild(SpeS.el('strong', '', big));
    if (sub) s.appendChild(SpeS.el('p', 'muted', sub));
    return s;
  }
  function noticeLine() { return st.notice ? SpeS.el('p', 'muted', st.notice) : null; }

  // ---- İlk açılış ----
  function renderSetup(scene) {
    var auto = (st.onboarding && st.onboarding.auto_setup) || {};
    var hero = SpeS.el('section', 'hero'), halo = SpeS.el('div', 'halo');
    var mark = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    mark.setAttribute('viewBox', '0 0 48 48');
    mark.setAttribute('width', '72'); mark.setAttribute('height', '72');
    var use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    use.setAttribute('href', '#spes-mark');
    mark.appendChild(use);
    halo.appendChild(mark);
    hero.appendChild(halo);
    var text = SpeS.el('div');
    text.appendChild(SpeS.el('div', 'eyebrow', 'BAŞLANGIÇ'));
    text.appendChild(SpeS.el('h2', '', 'Tek bir ajan yeter.'));
    text.appendChild(SpeS.el('p', 'muted', 'Tek bir hesapla sohbet edebilir, diğerlerini sonra ekleyebilirsin. ' +
      'Otomatik hazırlık ' + (auto.download || 'gerekli araçları indirir') + '.'));
    var acts = SpeS.el('div', 'actions');
    var running = auto.state === 'running' || auto.state === 'stopping';
    if (running) acts.appendChild(SpeS.button('Hazırlığı durdur', function () { act('onboarding_auto', ['stop']).then(function () { return readOnboarding(true); }).then(rerender); }, 'risk'));
    else acts.appendChild(SpeS.button('Otomatik hazırla', function () {
      SpeS.confirm('Araçlar indirilsin mi?', [SpeS.field('İndirme', auto.download || 'Bilinmiyor'),
        SpeS.field('Kapsam', 'Yalnız SpeS’in kendi araçları kurulur. Hesap girişi ayrıca yapılır.')], 'Hazırla', function () {
        act('onboarding_auto', ['prepare']).then(function () { return readOnboarding(true); }).then(rerender);
      });
    }, 'accent'));
    acts.appendChild(goButton('Adım adım bağla', 'accounts'));
    text.appendChild(acts);
    hero.appendChild(text);
    var phase = running ? SpeS.signal('running', 'Hazırlanıyor · ' + (auto.current_label || 'sıradaki araç') +
      ' (' + ((auto.done || []).length) + '/' + (auto.total || 0) + ')')
      : auto.state === 'ready' || auto.state === 'done' ? SpeS.signal('verified', 'Araçlar hazır')
      : auto.state === 'partial' || Object.keys(auto.failed || {}).length ? SpeS.signal('limited', 'Bazı araçlar kurulamadı')
      : !st.onboarding ? SpeS.signal('loading', 'Bu bilgisayar okunuyor')
      : SpeS.signal('empty', 'Kurulum yöntemini seç');
    scene.appendChild(phase);
    scene.appendChild(hero);
    var cards = SpeS.providerCards(st.onboarding);
    var ready = cards.filter(function (c) { return c.state === 'ready'; }).length;
    var pair = SpeS.el('div', 'pair');
    pair.appendChild(SpeS.box('Bu bilgisayar', [
      unit('Sağlayıcı araçları', st.onboarding ? ready + ' / 3 ajan hazır' : 'Bilinmiyor', goButton('Bağlantılar', 'accounts')),
      unit('Ortam', 'Python, Git ve proje klasörü denetimi', goButton('Kontrol et', 'health')),
      noticeLine()]));
    pair.appendChild(SpeS.box('Yalnız sohbet', ['Kendi anahtarınla ücretsiz kanaldan da sohbet edebilirsin. Ücretsiz kota sağlayıcının koşullarına bağlıdır.',
      goButton('Ücretsiz sohbet', 'free')]));
    scene.appendChild(pair);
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
    scene.appendChild(job.state === 'running' ? SpeS.signal('running', job.message || 'Bağlantı hazırlanıyor')
      : job.state === 'failed' ? SpeS.signal('error', job.message || 'Bağlantı kurulamadı')
      : !st.onboarding ? SpeS.signal('loading', 'Oturumlar okunuyor')
      : SpeS.signal('empty', 'Her ajan ayrı bağlanır; biri yeterli.'));
    var grid = SpeS.el('div', 'triplet');
    SpeS.providerCards(st.onboarding).forEach(function (card, i) {
      var acts = SpeS.el('div', 'actions'), busy = job.state === 'running' || card.state === 'pending';
      if (card.state === 'not_installed') {
        var install = SpeS.button('Aracı kur', function () {
          act('onboarding_begin', [card.install, card.id, '']).then(function () { return readOnboarding(true); }).then(rerender);
        }, 'accent');
        install.disabled = busy;
        acts.appendChild(install);
      } else if (card.state !== 'ready') {
        var login = SpeS.button('Hesapla bağlan', function () {
          act('onboarding_begin', [card.account, card.id, '']).then(function () { return readOnboarding(true); }).then(rerender);
        }, 'accent');
        login.disabled = busy;
        acts.appendChild(login);
      }
      if (card.key && card.state !== 'ready') {
        var key = SpeS.button('Anahtar gir', function () { SpeS.panel.open(card.name + ' · API anahtarı', [keyForm(card)]); });
        key.disabled = busy;
        acts.appendChild(key);
      }
      var box = SpeS.box(card.name, [SpeS.el('p', 'muted', card.vendor),
        stamp('OTURUM', card.label, card.message || (card.method && card.method !== 'none' ? 'Yöntem: ' + (card.method === 'account' ? 'hesap' : 'API anahtarı') : '')),
        acts], 'vendor v' + i);
      grid.appendChild(box);
    });
    scene.appendChild(grid);
    var tail = SpeS.el('div', 'actions');
    tail.appendChild(SpeS.button('Yenile', function () {
      act('onboarding_refresh', []).then(function () { return readOnboarding(true); }).then(rerender);
    }));
    tail.appendChild(goButton('Ortam sağlığı', 'health'));
    tail.appendChild(goButton('Sohbete geç', 'chat', 'accent'));
    scene.appendChild(tail);
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- Ortam sağlığı ----
  function renderHealth(scene) {
    var sum = SpeS.healthSummary(st.health);
    scene.appendChild(SpeS.signal(st.busy === 'environment_health' ? 'loading' : sum.phase,
      st.busy === 'environment_health' ? 'Ortam okunuyor' : sum.text));
    var pair = SpeS.el('div', 'pair');
    var rows = sum.rows.map(function (row) {
      var badge = SpeS.el('span', 'proof ' + row.tone, row.status === 'ok' ? '✓ Hazır' : row.status === 'warn' ? 'Dikkat'
        : row.status === 'blocked' ? 'Engel' : 'Bilinmiyor');
      return unit(row.label, row.summary + (row.fix && row.status !== 'ok' ? ' · ' + row.fix : ''), badge);
    });
    var acts = SpeS.el('div', 'actions');
    acts.appendChild(SpeS.button('Yeniden kontrol et', function () { checkHealth(true); }, 'accent'));
    acts.appendChild(SpeS.button('Bağlantıyı sına', function () {
      act('provider_probe', []).then(function (r) { SpeS.toast(r.ok ? 'Sağlayıcı bağlantısı yanıt verdi.' : 'Sınama başarısız: ' + r.error); rerender(); });
    }));
    acts.appendChild(goButton('Bağlantılar', 'accounts'));
    pair.appendChild(SpeS.box('Ortam denetimi', (rows.length ? rows : ['Kontrol sonucu yok. “Yeniden kontrol et” ile başlat.'])
      .concat([acts, noticeLine()])));
    var s = st.stats;
    var pct = function (v) { return '%' + Number(v || 0).toLocaleString('tr-TR', { maximumFractionDigits: 1 }); };
    var local = s ? [stamp('BELLEK', pct(s.mem), 'İşlemci ' + pct(s.cpu) + ' · Disk ' + pct(s.disk) + (s.low_spec ? ' · düşük donanım modu' : ''))]
      : ['Henüz ölçüm yok.'];
    var tail = SpeS.el('div', 'actions');
    tail.appendChild(SpeS.button('Yerel köprüyü sına', function () {
      SpeS.call('ping', []).then(function (r) { SpeS.toast(r.ok && r.data && r.data.online ? 'Yerel köprü yanıt veriyor.' : 'Yerel köprü yanıt vermedi.'); });
    }));
    tail.appendChild(SpeS.button('Olayları aç', openUiEvents));
    pair.appendChild(SpeS.box('Yerel ölçümler', local.concat([tail])));
    scene.appendChild(pair);
  }
  function checkHealth(force) {
    st.busy = 'environment_health';
    if (SpeS.state.screen === 'health') rerender();
    return Promise.all([SpeS.call('environment_health', [!!force]), SpeS.call('get_stats', [])]).then(function (r) {
      st.busy = '';
      if (r[0].ok) st.health = r[0].data || null; else notice(r[0].error);
      if (r[1].ok && r[1].data && typeof r[1].data.cpu === 'number') st.stats = r[1].data;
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
    scene.appendChild(list.length ? SpeS.signal('empty', list.length + ' proje · dosyalar cihazında kalır')
      : SpeS.signal('empty', 'Listede proje yok'));
    var pair = SpeS.el('div', 'pair');
    var rows = list.map(function (p) {
      var control = SpeS.el('div', 'actions');
      if (current && current.id === p.id) control.appendChild(SpeS.el('span', 'proof yes', 'Seçili'));
      else {
        var pick = SpeS.button('Seç', function () {
          act('project_select', [p.id]).then(readStatus).then(function () { SpeS.loadStatus(); rerender(); });
        });
        pick.disabled = !p.exists;
        control.appendChild(pick);
      }
      return unit(p.name || p.id, p.exists ? (p.workflow === 'warband' ? 'Korumalı proje' : 'Yerel proje') : 'Klasör bulunamadı', control);
    });
    var add = SpeS.el('div', 'actions');
    add.appendChild(SpeS.button('Klasör ekle', function () {
      act('project_pick_add', []).then(function (r) {
        if (r.ok && r.data && r.data.project) SpeS.toast((r.data.project.name || 'Proje') + ' eklendi.');
        return readStatus();
      }).then(function () { SpeS.loadStatus(); rerender(); });
    }, 'accent'));
    pair.appendChild(SpeS.box('Çalışma klasörleri', (rows.length ? rows : ['Bir klasör ekle.']).concat([add, noticeLine()])));
    var side;
    if (!current) side = SpeS.box('Seçili proje', ['Bir klasör seç.']);
    else {
      var ids = SpeS.projectConversations(status, current.id);
      var acts = SpeS.el('div', 'actions');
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
      acts.appendChild(remove);
      var purge = SpeS.button('Proje sohbetlerini sil', function () {
        SpeS.confirm('Projenin sohbetleri silinsin mi?', [SpeS.field(current.name || current.id, ids.length + ' konuşma silinir. Klasör ve dosyalar kalır.')],
          'Sohbetleri sil', function () {
            act('chat_delete_project', [current.id, ids, true, '']).then(function (r) {
              if (r.ok) SpeS.toast('Proje sohbetleri silindi.');
              return readStatus();
            }).then(function () { SpeS.loadStatus(); rerender(); });
          });
      }, 'risk');
      purge.disabled = !ids.length;
      acts.appendChild(purge);
      side = SpeS.box('Seçili proje', [stamp('PROJE', current.name || current.id, 'Dosyalar cihazında kalır.'),
        SpeS.field('Sohbetler', ids.length + ' konuşma'), acts]);
    }
    pair.appendChild(side);
    scene.appendChild(pair);
  }

  SpeS.register('setup', { render: renderSetup, refresh: function () { return readOnboarding(false).then(rerender); },
                           leave: function () { clearInterval(st.poll); st.poll = 0; } });
  SpeS.register('accounts', { render: renderAccounts, refresh: function () { return readOnboarding(false).then(rerender); },
                              leave: function () { clearInterval(st.poll); st.poll = 0; } });
  SpeS.register('health', { render: renderHealth, refresh: function () { return checkHealth(false); } });
  SpeS.register('projects', { render: renderProjects, refresh: function () { return readStatus().then(rerender); } });
})();
"""
