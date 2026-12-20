"""SpeS çekirdeği: köprü adaptörü, iki yüzeyli gezinme, arama paleti, panel, Durdur.

Kurallar:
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
  SpeS.state = { screen: 'chat', status: null, desktopStopRef: '' };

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
    var timeout = new Promise(function (resolve) { timer = setTimeout(function () { resolve(TIMEOUT); }, opts.timeoutMs || SpeS.timeoutMs); });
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

  // ---- yüzeyler ----
  // Ayarlar bölümleri: [anahtar, ad, başlık]. Konuşma ('chat') ana yüzeydir, burada yok.
  // [anahtar, ad, bölümün tek satırlık açıklaması]
  var SECTIONS = [
    ['Ekip', [['team', 'Ekip ve modeller', 'Lider ve modeller. Lider yeni alt işleri açar; liderlik yetki yükseltmez.'],
              ['limits', 'Limitler', 'Ajanların kalan kullanım hakkı; yerel kayıtlardan okunur.'],
              ['jobs', 'İş defteri', 'Uzun işler ve arka plan görevleri.']]],
    ['Hesaplar', [['accounts', 'Bağlantılar', 'Her ajan ayrı bağlanır; biri yeterli.'],
                  ['free', 'Ücretsiz sohbet', 'Kendi API anahtarınla, iş başlatmayan sohbet kanalı.'],
                  ['setup', 'Kurulum', 'SpeS’in kendi araçlarını hazırlar. Hesap girişi Bağlantılar’da yapılır.']]],
    ['Çalışma', [['projects', 'Projeler', 'Ekibin çalıştığı klasörler. Dosyalar bilgisayarında kalır.'],
                 ['preview', 'Önizleme', 'İşin ürettiği dosyalar ve yerel sayfalar.']]],
    ['Araçlar', [['desktop', 'Masaüstü', 'Bir ajanın tek bir pencereyi kontrol etmesi; her seferinde izin ister.'],
                 ['inspect', 'Tanılama', 'SpeS’in kendisini inceler; dosya değiştirmez.'],
                 ['repair', 'Onarım', 'Bozulan uygulama dosyalarını sağlam pakete göre geri yükler.'],
                 ['voice', 'Ses', 'Bas-konuş ve sesli yanıt.'],
                 ['mobile', 'Telefon', 'SpeS’e telefondan yerel ağ üzerinden erişim.']]],
    ['Güvenlik', [['guard', 'Erişim ve izleyici', 'Araç izinleri, güvenli mod ve Tam Yetki.'],
                  ['memory', 'Hafıza', 'SpeS’in senin hakkında hatırladıkları.'],
                  ['skills', 'Beceriler', 'Ekibin kullanabileceği hazır görev becerileri.'],
                  ['inbox', 'İstekler', 'Kararını bekleyen izinler.']]],
    ['Uygulama', [['settings', 'Görünüm', 'Tema, yanıt ayrıntısı ve pencere.'],
                  ['health', 'Ortam sağlığı', 'Python, Git, proje klasörü ve ajan araçlarının durumu.'],
                  ['about', 'Hakkında', '']]]
  ];
  var screens = Object.create(null);
  screens.chat = { key: 'chat', label: 'Konuşma', group: '' };
  SECTIONS.forEach(function (g) { g[1].forEach(function (s) { screens[s[0]] = { key: s[0], label: s[1], lead: s[2] || '', group: g[0] }; }); });
  SpeS.sections = SECTIONS;
  SpeS.catalog = SECTIONS.reduce(function (all, g) { return all.concat(g[1].map(function (s) { return [s[0], s[1], s[1], g[0]]; })); }, []);
  // Bir yüzey modülü kendini kaydeder: {render(scene), refresh(), leave()}.
  SpeS.register = function (key, impl) {
    if (!screens[key]) throw new Error('Bilinmeyen ekran: ' + key);
    Object.keys(impl).forEach(function (k) { screens[key][k] = impl[k]; });
  };

  var PHASES = { empty: 'tone0', loading: 'tone1', running: 'tone2', awaiting_approval: 'tone3', limited: 'tone4',
                 error: 'tone5', stopped: 'tone6', verified: 'tone7' };
  // Durum satırı: phase sekiz durumdan biri; proof yalnız host kanıtıyla verilir.
  SpeS.signal = function (phase, text, proof) {
    var row = SpeS.el('div', 'signal ' + (PHASES[phase] || 'tone0'));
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

  function renderNav() {
    var nav = $('#settingsNav'), keep = nav.scrollTop, current = null;
    SpeS.clear(nav);
    SECTIONS.forEach(function (g) {
      nav.appendChild(SpeS.el('h2', '', g[0]));
      g[1].forEach(function (s) {
        var b = SpeS.button(s[1], null);
        b.dataset.go = s[0];
        if (s[0] === SpeS.state.screen) { b.setAttribute('aria-current', 'true'); current = b; }
        nav.appendChild(b);
      });
    });
    nav.scrollTop = keep;
    if (current && current.scrollIntoView) current.scrollIntoView({ block: 'nearest' });
  }
  // Ayarlar listesi parçaları: satır (ad, açıklama, sağda tek kontrol), başlıklı grup, katlanır alan.
  SpeS.item = function (title, sub, control) {
    var row = SpeS.el('div', 'item'), text = SpeS.el('div', 'item-text');
    if (title && title.nodeType) text.appendChild(title); else text.appendChild(SpeS.el('strong', '', title));
    if (sub) text.appendChild(sub.nodeType ? sub : SpeS.el('small', '', sub));
    row.appendChild(text);
    if (control) row.appendChild(control);
    return row;
  };
  SpeS.group = function (title, rows) {
    var wrap = SpeS.el('section', 'group-wrap');
    if (title) wrap.appendChild(SpeS.el('h2', 'group-title', title));
    var group = SpeS.el('div', 'group');
    (rows || []).forEach(function (r) { if (r) group.appendChild(typeof r === 'string' ? SpeS.el('p', 'item-note', r) : r); });
    wrap.appendChild(group);
    return wrap;
  };
  // Katlı alanların açıklığı yeniden çizimde korunur (anahtar: başlık).
  var openFolds = Object.create(null);
  SpeS.more = function (summary, children, open) {
    var d = SpeS.el('details', 'more');
    d.open = !!(open || openFolds[summary]);
    d.addEventListener('toggle', function () { openFolds[summary] = d.open; });
    d.appendChild(SpeS.el('summary', '', summary));
    var body = SpeS.el('div', 'more-body');
    (children || []).forEach(function (c) { if (c) body.appendChild(typeof c === 'string' ? SpeS.el('p', 'muted', c) : c); });
    d.appendChild(body);
    return d;
  };
  SpeS.tag = function (text, tone) { return SpeS.el('span', 'tag ' + (tone || 'muted'), text); };
  function renderDesk(meta) {
    var scene = SpeS.clear($('#scene'));
    $('#screenTitle').textContent = meta.label;
    $('#screenLead').textContent = meta.lead || '';
    $('#screenLead').hidden = !meta.lead;
    if (typeof meta.render === 'function') meta.render(scene);
    else scene.appendChild(SpeS.box(meta.label, ['Bu bölüm henüz hazır değil.']));
  }
  // 'chat' ana yüzey; diğer her anahtar bir Ayarlar bölümü. Bilinmeyen anahtar konuşmaya döner.
  SpeS.route = function (key, params) {
    if (!screens[key]) key = 'chat';
    SpeS.state.params = params || null;
    var previous = screens[SpeS.state.screen];
    if (previous && previous.key !== key && typeof previous.leave === 'function') previous.leave();
    SpeS.state.screen = key;
    closePalette(true);
    SpeS.panel.close();
    document.body.classList.remove('side-open');
    var onChat = key === 'chat';
    $('#conv').hidden = !onChat;
    $('#settingsView').hidden = onChat;
    $('#toast').hidden = true;
    document.title = onChat ? 'SpeS' : 'SpeS · ' + screens[key].label;
    if (!onChat) $('#title').textContent = 'Ayarlar';
    if (onChat) {
      SpeS.emit('chat.shown');
    } else {
      SpeS.emit('chat.hidden');
      renderNav();
      renderDesk(screens[key]);
      $('#settingsBody').scrollTop = 0;
      $('#screenTitle').focus({ preventScroll: true });
    }
    if (typeof screens[key].refresh === 'function') screens[key].refresh();
  };
  SpeS.refresh = function () {
    var meta = screens[SpeS.state.screen];
    loadStatus();
    if (meta && typeof meta.refresh === 'function') meta.refresh();
  };
  SpeS.rerender = function (key) {
    if (SpeS.state.screen === key && key !== 'chat') renderDesk(screens[key]);
  };

  // ---- arama paleti (Ctrl+K): konuşmalar ve ayarlar ----
  function palette(query) {
    var map = SpeS.clear($('#map'));
    var needle = String(query || '').trim().toLocaleLowerCase('tr');
    var match = function (text) { return String(text || '').toLocaleLowerCase('tr').indexOf(needle) !== -1; };
    var convs = ((SpeS.state.status || {}).conversations || []).filter(function (c) { return match(c.title); }).slice(0, 8);
    var any = false;
    if (convs.length) {
      any = true;
      map.appendChild(SpeS.el('h2', '', 'Konuşmalar'));
      convs.forEach(function (c) {
        var b = SpeS.button(c.title || 'Sohbet', function () { closePalette(true); SpeS.emit('conversation.open', c.id); });
        b.appendChild(SpeS.el('span', '', c.space === 'work' ? 'İş' : 'Sohbet'));
        map.appendChild(b);
      });
    }
    var sections = SpeS.catalog.filter(function (r) { return match(r[1] + ' ' + r[3]); });
    if (sections.length) {
      any = true;
      map.appendChild(SpeS.el('h2', '', 'Ayarlar'));
      sections.forEach(function (r) {
        var b = SpeS.button(r[1], null, r[0] === SpeS.state.screen ? 'here' : '');
        b.dataset.go = r[0];
        b.appendChild(SpeS.el('span', '', r[3]));
        map.appendChild(b);
      });
    }
    if (!any) map.appendChild(SpeS.el('p', '', 'Eşleşme yok.'));
  }
  function openPalette() {
    SpeS.panel.close();
    $('#directory').hidden = false;
    $('#scrim').hidden = false;
    $('#search').value = '';
    palette('');
    $('#search').focus();
  }
  function closePalette(quiet) {
    var d = typeof document.querySelector === 'function' && $('#directory');
    if (!d || d.hidden) return;
    d.hidden = true;
    if ($('#panel').hidden) $('#scrim').hidden = true;
    if (!quiet) $('#searchBtn').focus({ preventScroll: true });
  }
  SpeS.openPalette = openPalette;

  // ---- bilgi notu ve panel ----
  var toastTimer = 0;
  SpeS.toast = function (text) {
    var t = $('#toast');
    if (!t) return;
    clearTimeout(toastTimer);
    t.textContent = String(text || '');
    t.hidden = false;
    toastTimer = setTimeout(function () { t.hidden = true; }, 3200);
  };
  var returnFocus = null;
  // origin: {center:true} ortada diyalog (sis perdeli); yoksa üst çubuğun altında açılır liste.
  SpeS.panel = {
    open: function (title, children, origin) {
      var panel = $('#panel');
      closePalette(true);
      returnFocus = document.activeElement;
      $('#caption').textContent = String(title || '');
      var content = SpeS.clear($('#content'));
      (children || []).forEach(function (c) { if (c) content.appendChild(typeof c === 'string' ? SpeS.el('p', '', c) : c); });
      var center = !!(origin && origin.center);
      panel.classList.toggle('center', center);
      $('#scrim').hidden = !center;
      panel.hidden = false;
      SpeS.emit('panel.opened', origin || null);
      var focus = content.querySelector('button, input, textarea, select') || $('#close');
      if (focus) focus.focus({ preventScroll: true });
    },
    close: function () {
      var panel = typeof document.querySelector === 'function' && $('#panel');
      if (!panel || panel.hidden) return;
      panel.hidden = true;
      if ($('#directory').hidden) $('#scrim').hidden = true;
      SpeS.emit('panel.closed');
      if (returnFocus && returnFocus.isConnected) returnFocus.focus({ preventScroll: true });
      returnFocus = null;
    }
  };
  // Ad: değer satırı (panel ve bölümlerde).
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
    SpeS.panel.open(title, (lines || []).concat([row]), { center: true });
  };

  // ---- global Durdur ----
  SpeS.stopAll = function (opts) {
    opts = opts || {};
    epoch += 1;
    SpeS.emit('stop');
    if (typeof document.querySelector === 'function' && $('#directory')) { closePalette(true); SpeS.panel.close(); }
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
  // Bir şey çalışırken Durdur kırmızı olur; her zaman tıklanabilir kalır.
  SpeS.setLive = function (live) {
    var stop = typeof document.querySelector === 'function' && $('#stop');
    if (stop) stop.classList.toggle('live', !!live);
  };

  // ---- görünüm ve pencere ----
  // 'system' korunur: CSS Windows temasını kendisi izler, açıkken tema değişirse de geçer.
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme === 'light' || theme === 'dark' ? theme : 'system';
  }
  SpeS.applyTheme = applyTheme;
  // Masaüstü camı açıksa (Windows kabul etti) pencerenin cam tonu yeni görünüme göre yenilenir.
  SpeS.refreshGlass = function () {
    if (document.documentElement.dataset.desktopGlass !== 'on') return Promise.resolve(null);
    return SpeS.call('refresh_window_glass', []);
  };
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

  // ---- seçili yazıyı kopyalama ----
  // Penceredeki hazır sağ tık menüsü kapalı; seçim varken farenin yanında "Kopyala" çıkar.
  function bindCopy() {
    var btn = $('#copyBtn'), hide = function () { btn.hidden = true; };
    document.addEventListener('contextmenu', function (e) {
      hide();
      if (!String(window.getSelection())) return;
      e.preventDefault();
      btn.hidden = false;
      btn.style.left = Math.max(4, Math.min(e.clientX, window.innerWidth - btn.offsetWidth - 4)) + 'px';
      btn.style.top = Math.max(4, Math.min(e.clientY, window.innerHeight - btn.offsetHeight - 4)) + 'px';
    });
    document.addEventListener('mousedown', function (e) {
      if (e.target === btn) e.preventDefault(); else hide(); // düğmeye basınca seçim kaybolmasın
    });
    document.addEventListener('keydown', hide);
    document.addEventListener('wheel', hide, { passive: true }); // 'scroll' değil: ekip yazarken sohbet kendi kayar
    btn.addEventListener('click', function () {
      var ok = document.execCommand('copy');
      hide();
      SpeS.toast(ok ? 'Kopyalandı.' : 'Kopyalanamadı; Ctrl+C dene.');
    });
  }

  // ---- açılış ----
  function boot() {
    bindCopy();
    applyTheme(document.documentElement.dataset.theme || 'system');
    // Windows açık/koyu değişirse sayfa CSS ile kendisi geçer; cam tonu da ona uysun.
    var scheme = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)');
    if (scheme && typeof scheme.addEventListener === 'function') scheme.addEventListener('change', function () { SpeS.refreshGlass(); });
    $('#searchBtn').addEventListener('click', openPalette);
    $('#settingsBtn').addEventListener('click', function () { SpeS.route('team'); });
    $('#back').addEventListener('click', function () { SpeS.route('chat'); });
    $('#menuBtn').addEventListener('click', function () { document.body.classList.toggle('side-open'); });
    $('#search').addEventListener('input', function (e) { palette(e.target.value); });
    $('#search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { var first = $('#map button'); if (first) first.click(); }
    });
    $('#fold').addEventListener('click', function () { closePalette(); });
    $('#scrim').addEventListener('click', function () { closePalette(); SpeS.panel.close(); });
    $('#close').addEventListener('click', function () { SpeS.panel.close(); });
    $('#stop').addEventListener('click', function () { SpeS.stopAll(); });
    $('.pywebview-drag-region').addEventListener('dblclick', function () { windowCommand('toggle_maximize'); });
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('button');
      if (!b) return;
      if (b.dataset.go) SpeS.route(b.dataset.go);
      else if (b.dataset.win) windowCommand(b.dataset.win);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        if (!$('#directory').hidden) closePalette();
        else if (!$('#panel').hidden) SpeS.panel.close();
        else if (SpeS.state.screen !== 'chat') SpeS.route('chat');
      }
      if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if ($('#directory').hidden) openPalette(); else closePalette();
      }
    });
    SpeS.emit('boot');
    SpeS.route('chat');
    SpeS.call('window_state', []).then(function (r) {
      if (r.ok && r.data && typeof r.data.maximized === 'boolean') maximized = r.data.maximized;
    });
  }
  SpeS.boot = boot;
  if (typeof document.addEventListener === 'function') {
    document.addEventListener('DOMContentLoaded', function () {
      // Köprü hazır olmadan yapılan okuma "hazır değil" der; hazır olunca açık yüzey yeniden okunur.
      if (bridge()) loadStatus();
      else if (typeof window.addEventListener === 'function') window.addEventListener('pywebviewready', function () { SpeS.refresh(); });
      boot();
    });
  }
})();
"""
