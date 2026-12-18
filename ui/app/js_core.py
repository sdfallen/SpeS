"""Yörünge çekirdeği: köprü adaptörü, rota, menü, tema, pencere ve global Durdur.

Kurallar (design/CONTRACT.md @ ab5ce2c):
- Host yanıtı ``{ok, data, error, error_code, duplicate}`` olarak normalize edilir.
- Yazma isteği zaman aşımı, kayıp yanıt veya Durdur sonrası geç yanıtta tekrar
  gönderilmez; durum yeniden okunur ve sonuç "doğrulanamadı" sayılır.
- Durdur yalnız host durdurma çağrılarını yapar, model çağırmaz.
- Dinamik metin yalnız textContent ile yerleşir.
Yükleme anında DOM'a dokunulmaz; Node testleri betiği DOM'suz çalıştırır.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS = {};
  var TIMEOUT = {};
  var epoch = 0, seq = 0, listeners = Object.create(null);
  SpeS.timeoutMs = 20000;
  SpeS.state = { screen: 'tree', status: null, desktopStopRef: '' };

  // ---- köprü ----
  function bridge() { return window.pywebview && window.pywebview.api; }
  function message(raw, data) {
    if (raw && raw.message) return String(raw.message);
    if (typeof data === 'string' && data) return data;
    if (data && typeof data === 'object' && (data.message || data.error)) return String(data.message || data.error);
    return 'İşlem tamamlanamadı';
  }
  function normalize(raw) {
    if (raw == null) return { ok: true, data: null, error: '', error_code: '', duplicate: false };
    if (typeof raw === 'object' && typeof raw.status === 'string' && (raw.status === 'ok' || raw.status === 'error')) {
      var data = raw.data, ok = raw.status === 'ok';
      var code = '';
      if (!ok) code = String((data && typeof data === 'object' && (data.reason || data.code)) || raw.code || 'host_error');
      return { ok: ok, data: ok ? data : (data && typeof data === 'object' ? data : null),
               error: ok ? '' : message(raw, data), error_code: code,
               duplicate: !!(data && typeof data === 'object' && data.duplicate) };
    }
    var failed = typeof raw === 'object' && (raw.ok === false || !!raw.error);
    return { ok: !failed, data: raw, error: failed ? message(raw, raw) : '',
             error_code: failed ? String(raw.reason || raw.code || 'host_error') : '',
             duplicate: !!(typeof raw === 'object' && raw.duplicate) };
  }
  function unconfirmed(code) {
    return { ok: false, data: null, error_code: code, duplicate: false,
             error: code === 'stopped' ? 'Durdur sonrası gelen yanıt uygulanmadı; durum yeniden okunuyor.'
                                       : 'Sonuç doğrulanamadı; aynı işlem tekrar gönderilmedi, durum yeniden okunuyor.' };
  }
  function reread(opts) {
    try { (opts && typeof opts.reread === 'function' ? opts.reread : SpeS.refresh)(); } catch (e) { /* yeniden okuma isteğe bağlı */ }
  }
  SpeS.requestId = function (kind) {
    var base = String(kind || 'req').replace(/[^A-Za-z0-9_]/g, '').slice(0, 24) || 'req';
    seq += 1;
    return (base + '-' + Date.now().toString(36) + '-' + seq.toString(36) + '-' +
            Math.random().toString(36).slice(2, 8)).slice(0, 80);
  };
  SpeS.call = function (name, args, opts) {
    opts = opts || {};
    var api = bridge(), fn = api && api[name];
    if (typeof fn !== 'function') {
      return Promise.resolve({ ok: false, data: null, error: 'SpeS bağlantısı hazır değil', error_code: 'no_bridge', duplicate: false });
    }
    var started = epoch, timer;
    var timeout = new Promise(function (resolve) { timer = setTimeout(function () { resolve(TIMEOUT); }, SpeS.timeoutMs); });
    var run = Promise.resolve().then(function () { return fn.apply(api, args || []); });
    return Promise.race([run, timeout]).then(function (raw) {
      clearTimeout(timer);
      if (raw === TIMEOUT) {
        if (opts.write) { reread(opts); return unconfirmed('unconfirmed'); }
        return { ok: false, data: null, error: 'Yanıt gecikti', error_code: 'timeout', duplicate: false };
      }
      if (opts.write && started !== epoch) { reread(opts); return unconfirmed('stopped'); }
      var res = normalize(raw);
      if (!res.ok && /stale|team_version|expected_version/i.test(res.error_code + ' ' + res.error)) reread(opts);
      return res;
    }, function (error) {
      clearTimeout(timer);
      if (opts.write) { reread(opts); return unconfirmed('unconfirmed'); }
      return { ok: false, data: null, error: String((error && error.message) || error || 'Köprü hatası'), error_code: 'bridge_error', duplicate: false };
    });
  };

  // ---- olaylar ----
  SpeS.on = function (type, fn) { (listeners[type] = listeners[type] || []).push(fn); };
  SpeS.emit = function (type, payload) {
    (listeners[type] || []).slice().forEach(function (fn) { try { fn(payload); } catch (e) { /* bir dinleyici diğerini durdurmaz */ } });
  };

  // ---- DOM yardımcıları (yalnız textContent) ----
  function $(sel) { return document.querySelector(sel); }
  SpeS.$ = $;
  SpeS.el = function (tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  SpeS.button = function (label, onClick, cls) {
    var b = SpeS.el('button', cls || '', label);
    b.type = 'button';
    if (onClick) b.addEventListener('click', onClick);
    return b;
  };
  SpeS.clear = function (node) { while (node && node.firstChild) node.removeChild(node.firstChild); return node; };

  // ---- ekranlar ----
  // [anahtar, menü adı, başlık, grup] · design/screens/suite.js katalog sırası.
  var CATALOG = [
    ['setup', 'İlk açılış', 'SpeS’e hoş geldin', 'Kurulum'],
    ['accounts', 'Bağlantılar', 'Hesaplar ve bağlantılar', 'Kurulum'],
    ['health', 'Ortam sağlığı', 'Sorun var mı?', 'Kurulum'],
    ['projects', 'Projeler', 'Projelerini yönet', 'Kurulum'],
    ['chat', 'Sohbet', 'Sohbet', 'Ekip'],
    ['start', 'Yeni iş', 'Neyi birlikte yapalım?', 'Ekip'],
    ['tree', 'İş ağacı', 'İş ağacı', 'Ekip'],
    ['team', 'Ekip', 'Ekip ve modeller', 'Ekip'],
    ['jobs', 'İş defteri', 'İş defteri', 'Ekip'],
    ['inbox', 'İstekler', 'Bekleyen izinler', 'Ekip'],
    ['limits', 'Limitler', 'Kalan haklar', 'Ekip'],
    ['desktop', 'Masaüstü', 'Masaüstü denetimi', 'Araçlar'],
    ['inspect', 'Tanılama', 'Uygulamayı incele', 'Araçlar'],
    ['repair', 'Onarım', 'Onarım ve sınama', 'Araçlar'],
    ['preview', 'Önizleme', 'İş ürünleri', 'Araçlar'],
    ['voice', 'Ses', 'Ses ve konuşma', 'Araçlar'],
    ['mobile', 'Telefon', 'Telefon erişimi', 'Araçlar'],
    ['memory', 'Hafıza', 'Hatırlananlar', 'Tercihler'],
    ['skills', 'Beceriler', 'Görev becerileri', 'Tercihler'],
    ['guard', 'Güvenlik', 'Güvenlik ve erişim', 'Tercihler'],
    ['free', 'Ücretsiz sohbet', 'Kendi anahtarınla sohbet', 'Tercihler'],
    ['settings', 'Ayarlar', 'SpeS ayarları', 'Tercihler']
  ];
  var GROUPS = ['Kurulum', 'Ekip', 'Araçlar', 'Tercihler'];
  var screens = Object.create(null);
  CATALOG.forEach(function (row) { screens[row[0]] = { key: row[0], label: row[1], title: row[2], group: row[3] }; });
  SpeS.catalog = CATALOG;
  // Bir ekran modülü kendini kaydeder: {render(scene), refresh(), leave()}.
  SpeS.register = function (key, impl) {
    if (!screens[key]) throw new Error('Bilinmeyen ekran: ' + key);
    Object.keys(impl).forEach(function (k) { screens[key][k] = impl[k]; });
  };

  var PHASES = {
    empty: ['tone0', ''], loading: ['tone1', ''], running: ['tone2', ''], awaiting_approval: ['tone3', ''],
    limited: ['tone4', ''], error: ['tone5', ''], stopped: ['tone6', ''], verified: ['tone7', '']
  };
  // Durum şeridi: phase sekiz durumdan biri; proof yalnız host kanıtıyla verilir.
  SpeS.signal = function (phase, text, proof) {
    var tone = (PHASES[phase] || PHASES.empty)[0];
    var row = SpeS.el('div', 'signal ' + tone);
    row.setAttribute('role', 'status');
    row.appendChild(SpeS.el('span', 'lamp'));
    row.appendChild(SpeS.el('strong', '', text));
    if (phase === 'verified' && proof && proof.summary) row.appendChild(SpeS.el('small', '', proof.summary));
    return row;
  };
  SpeS.box = function (title, children, cls) {
    var box = SpeS.el('section', 'box ' + (cls || ''));
    if (title) box.appendChild(SpeS.el('h2', '', title));
    (children || []).forEach(function (c) { if (c) box.appendChild(typeof c === 'string' ? SpeS.el('p', 'muted', c) : c); });
    return box;
  };

  function renderDesk(meta) {
    var scene = SpeS.clear($('#scene'));
    $('#group').textContent = 'SpeS / ' + meta.group;
    $('#screenTitle').textContent = meta.title;
    if (typeof meta.render === 'function') {
      meta.render(scene);
    } else {
      scene.appendChild(SpeS.signal('empty', 'Bu ekran henüz yeni arayüze bağlanmadı'));
      scene.appendChild(SpeS.box(meta.label, ['Bağlantı sonraki dilimde gelir. Bu sırada hiçbir işlem yapılmaz.']));
    }
  }
  // params: başka ekranın bıraktığı tek seferlik veri (ör. Sohbet'ten Yeni iş'e taslak).
  SpeS.route = function (key, params) {
    if (!screens[key]) key = 'tree';
    SpeS.state.params = params || null;
    var previous = screens[SpeS.state.screen];
    if (previous && previous.key !== key && typeof previous.leave === 'function') previous.leave();
    SpeS.state.screen = key;
    toggleMenu(false, true);
    SpeS.panel.close();
    var meta = screens[key], onTree = key === 'tree';
    document.title = 'SpeS · ' + meta.label;
    $('#tree').hidden = !onTree;
    $('#desk').hidden = onTree;
    $('#help').hidden = !onTree;
    $('#toast').hidden = true;
    window.scrollTo(0, 0);
    if (onTree) {
      SpeS.emit('tree.shown');
      $('#title').focus({ preventScroll: true });
    } else {
      SpeS.emit('tree.hidden');
      renderDesk(meta);
      $('#screenTitle').focus({ preventScroll: true });
    }
    if (typeof meta.refresh === 'function') meta.refresh();
  };
  SpeS.refresh = function () {
    var meta = screens[SpeS.state.screen];
    loadStatus();
    if (meta && typeof meta.refresh === 'function') meta.refresh();
  };
  SpeS.rerender = function (key) {
    if (SpeS.state.screen === key && key !== 'tree') renderDesk(screens[key]);
  };

  // ---- menü (Ctrl+K) ----
  function directory(query) {
    var map = SpeS.clear($('#map'));
    var needle = String(query || '').trim().toLocaleLowerCase('tr');
    var any = false;
    GROUPS.forEach(function (group) {
      var found = CATALOG.filter(function (r) {
        return r[3] === group && (r[1] + ' ' + r[2] + ' ' + r[3]).toLocaleLowerCase('tr').indexOf(needle) !== -1;
      });
      if (!found.length) return;
      any = true;
      var col = SpeS.el('div');
      col.appendChild(SpeS.el('h2', '', group));
      found.forEach(function (r) {
        var b = SpeS.button(r[1], null, r[0] === SpeS.state.screen ? 'here' : '');
        b.dataset.go = r[0];
        b.appendChild(SpeS.el('span', '', '↗')).setAttribute('aria-hidden', 'true');
        col.appendChild(b);
      });
      map.appendChild(col);
    });
    if (!any) map.appendChild(SpeS.el('p', 'muted', 'Eşleşme yok. Daha kısa bir ad dene.'));
  }
  function toggleMenu(on, quiet) {
    var picker = $('#directory');
    if (!picker) return;
    picker.hidden = !on;
    $('#switch').setAttribute('aria-expanded', String(on));
    if (on) {
      SpeS.emit('menu.opened');
      SpeS.panel.close();
      $('#search').value = '';
      directory('');
      $('#search').focus();
    } else if (!quiet) {
      $('#switch').focus({ preventScroll: true });
    }
  }

  // ---- bilgi notu ve panel ----
  var toastTimer = 0;
  SpeS.toast = function (text) {
    var t = $('#toast');
    if (!t) return;
    clearTimeout(toastTimer);
    t.textContent = String(text || '');
    t.hidden = false;
    toastTimer = setTimeout(function () { t.hidden = true; }, 2900);
  };
  SpeS.panel = {
    open: function (title, children, origin) {
      var panel = $('#panel');
      $('#caption').textContent = String(title || '');
      var content = SpeS.clear($('#content'));
      (children || []).forEach(function (c) { if (c) content.appendChild(typeof c === 'string' ? SpeS.el('p', '', c) : c); });
      panel.hidden = false;
      SpeS.emit('panel.opened', origin || null);
      var focus = panel.querySelector('button, input, textarea, select');
      if (focus) focus.focus({ preventScroll: true });
    },
    close: function () {
      var panel = typeof document.querySelector === 'function' && $('#panel');
      if (!panel || panel.hidden) return;
      panel.hidden = true;
      SpeS.emit('panel.closed');
    }
  };
  // Ad: değer satırı (panel ve kartlarda).
  SpeS.field = function (label, value) {
    var p = SpeS.el('p');
    p.appendChild(SpeS.el('b', '', label));
    p.appendChild(document.createTextNode(value == null || value === '' ? 'Bilinmiyor' : String(value)));
    return p;
  };
  SpeS.confirm = function (title, lines, yes, onYes) {
    var row = SpeS.el('div', 'actions');
    row.appendChild(SpeS.button(yes, function () { SpeS.panel.close(); onYes(); }, 'accent'));
    row.appendChild(SpeS.button('Vazgeç', function () { SpeS.panel.close(); }));
    SpeS.panel.open(title, (lines || []).concat([row]));
  };

  // ---- global Durdur ----
  SpeS.stopAll = function (opts) {
    opts = opts || {};
    epoch += 1;
    SpeS.emit('stop');
    if (typeof document.querySelector === 'function' && $('#directory')) { toggleMenu(false, true); SpeS.panel.close(); }
    var calls = [SpeS.call('chat_cancel', ['']), SpeS.call('cancel_request', []), SpeS.call('desktop_operator_stop', [])];
    // Doğal masaüstü görevi kendi durdurma kimliğiyle durur; kimlik taze okunur.
    calls.push(SpeS.call('desktop_task_status', []).then(function (r) {
      var ref = (r.ok && r.data && r.data.stop_ref) || SpeS.state.desktopStopRef;
      return ref ? SpeS.call('desktop_task_stop', [ref]) : { ok: true };
    }));
    return Promise.all(calls).then(function (results) {
      var confirmed = results.every(function (r) { return r.ok; });
      if (!opts.silent) SpeS.toast(confirmed ? 'Durduruldu. Yeni girdi gönderilmiyor.' : 'Durma doğrulanamadı; durum yeniden okunuyor.');
      if (!opts.silent) SpeS.refresh();
      return { confirmed: confirmed, results: results };
    });
  };

  // ---- tema ve pencere ----
  function applyTheme(theme) {
    var root = document.documentElement;
    var dark = theme === 'dark' || (theme === 'system' && !(window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches));
    root.dataset.theme = dark ? 'dark' : 'light';
  }
  SpeS.applyTheme = applyTheme;
  function toggleTheme() {
    var next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
    SpeS.call('ui_set_preference', ['theme', next]).then(function (r) {
      if (!r.ok) SpeS.toast('Tema kaydedilemedi: ' + r.error);
    });
    SpeS.emit('theme.changed', next);
  }
  var maximized = false;
  function windowCommand(name) {
    if (name === 'toggle_maximize') {
      return SpeS.call('toggle_maximize', [!maximized]).then(function (r) {
        if (r.ok && r.data && typeof r.data.maximized === 'boolean') maximized = r.data.maximized;
        else if (r.ok) maximized = !maximized;
      });
    }
    return SpeS.call(name, []);
  }

  // ---- durum okuma ----
  var statusBusy = false;
  function loadStatus() {
    if (statusBusy) return;
    statusBusy = true;
    SpeS.call('chat_status', []).then(function (r) {
      statusBusy = false;
      if (!r.ok) return;
      SpeS.state.status = r.data || {};
      var current = SpeS.currentProject();
      var project = $('#project');
      if (project) project.textContent = current ? String(current.name || 'Proje') : 'Proje seç';
      SpeS.emit('status', SpeS.state.status);
    });
  }
  SpeS.loadStatus = loadStatus;
  // Etkin konuşmanın projesi; yoksa host'un seçili projesi. Bilinmiyorsa null.
  SpeS.currentProject = function () {
    var status = SpeS.state.status || {}, conv = status.active_conversation || {};
    var list = Array.isArray(status.projects) ? status.projects : [];
    var found = null;
    list.forEach(function (p) { if (!found && conv.project_id && p.id === conv.project_id) found = p; });
    list.forEach(function (p) { if (!found && p.selected) found = p; });
    return found;
  };

  // ---- host kancaları (gui.py evaluate_js) ----
  window.onWakeDetected = function () { SpeS.emit('voice.wake'); SpeS.toast('Dinliyorum…'); };
  window.onWakeTimeout = function () { SpeS.emit('voice.timeout'); SpeS.toast('Komut duyulmadı.'); };
  window.onVoiceResult = function (resp) {
    SpeS.emit('voice.result', resp);
    if (resp && resp.transcript) SpeS.toast('Duyulan: ' + String(resp.transcript).slice(0, 160));
  };
  window.SpeSNotionTools = window.SpeSNotionTools || {
    update: function (payload, context) { SpeS.emit('notion.tools', { payload: payload, context: context || {} }); }
  };

  // ---- açılış ----
  function boot() {
    var prefs = document.documentElement.dataset.theme;
    applyTheme(prefs || 'dark');
    $('#switch').addEventListener('click', function () { toggleMenu($('#directory').hidden); });
    $('#search').addEventListener('input', function (e) { directory(e.target.value); });
    $('#search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { var first = $('#map button'); if (first) first.click(); }
    });
    $('#fold').addEventListener('click', function () { toggleMenu(false); });
    $('#theme').addEventListener('click', toggleTheme);
    $('#close').addEventListener('click', function () { SpeS.panel.close(); });
    $('#stop').addEventListener('click', function () { SpeS.stopAll(); });
    $('#log').addEventListener('click', function () { SpeS.emit('events.requested'); });
    $('.pywebview-drag-region').addEventListener('dblclick', function () { windowCommand('toggle_maximize'); });
    document.addEventListener('click', function (e) {
      var picker = $('#directory');
      if (!picker.hidden && !picker.contains(e.target) && !$('#switch').contains(e.target)) toggleMenu(false, true);
      var b = e.target.closest && e.target.closest('button');
      if (!b) return;
      if (b.dataset.go) SpeS.route(b.dataset.go);
      else if (b.dataset.win) windowCommand(b.dataset.win);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        if (!$('#directory').hidden) toggleMenu(false);
        else SpeS.panel.close();
      }
      if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'k') { e.preventDefault(); toggleMenu($('#directory').hidden); }
    });
    SpeS.emit('boot');
    SpeS.route('tree');
    SpeS.call('window_state', []).then(function (r) {
      if (r.ok && r.data && typeof r.data.maximized === 'boolean') maximized = r.data.maximized;
    });
  }
  SpeS.boot = boot;
  if (typeof document.addEventListener === 'function') {
    document.addEventListener('DOMContentLoaded', function () {
      // pywebview köprüsü hazır olunca ilk durum okunur.
      // Köprü hazır olmadan yapılan okuma "hazır değil" der; hazır olunca açık ekran yeniden okunur.
      if (bridge()) loadStatus();
      else if (typeof window.addEventListener === 'function') window.addEventListener('pywebviewready', function () { SpeS.refresh(); });
      boot();
    });
  }
})();
"""
