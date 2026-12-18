"""Tercih ekranları: Ses, Telefon, Hafıza, Beceriler, Güvenlik, Ücretsiz sohbet, Ayarlar.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js, flows.md 5, CONTRACT.md
voice/mobile/memory/skills/guard/free/settings). Telefon erişim anahtarı ve eşleştirme kodu
ekrana yazılmaz; anahtar yalnız host tarafından panoya kopyalanır. Anahtar kutuları parola
alanıdır ve gönderilir gönderilmez boşaltılır. Güvenlik uyarısının eylemleri yalnız host'un
verdiği listeden gelir. Ücretsiz kanalda her kanalın gönderim ve yedek izni ayrıdır.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var ALERT_ACTIONS = { stop: 'Durdur', quarantine: 'Karantinaya al', remove_autorun: 'Otomatik başlatmayı kaldır',
                        undo: 'Geri al', ignore: 'Yoksay' };

  SpeS.mobileView = function (info) {
    info = info || {};
    return { address: info.local_url ? String(info.local_url) : null,
             tailscale: info.tailscale_command ? String(info.tailscale_command) : null,
             canCopy: !!info.local_url };
  };
  SpeS.alertActions = function (alert) {
    if (!alert || !alert.id || alert.expired || !Array.isArray(alert.actions)) return [];
    return alert.actions.filter(function (a) { return ALERT_ACTIONS[a]; }).map(function (a) { return [a, ALERT_ACTIONS[a]]; });
  };
  SpeS.freeConsent = function (channel, values) {
    var data = { channel: channel };
    if (values && typeof values.send === 'boolean') data.send = values.send;
    if (values && typeof values.backup === 'boolean') data.backup = values.backup;
    return SpeS.call('free_chat', ['consent', data], { write: true });
  };
  SpeS.freeConnect = function (channel, input, consent) {
    var key = String(input.value || '').trim();
    input.value = '';
    consent = consent || {};
    return SpeS.call('free_chat', ['connect', { channel: channel, key: key, send: !!consent.send, backup: !!consent.backup }],
                     { write: true });
  };

  var st = { voice: null, voiceText: '', listening: false, mobile: null, memory: null, skills: null, perms: null,
             free: null, prefs: null, win: null, notice: '' };
  function notice(t) { st.notice = String(t || ''); }
  function noticeLine() { return st.notice ? SpeS.el('p', 'muted', st.notice) : null; }
  function rerender() { ['voice', 'mobile', 'memory', 'skills', 'guard', 'free', 'settings'].forEach(function (k) { SpeS.rerender(k); }); }
  function status() { return SpeS.state.status || {}; }
  function unit(title, sub, control) {
    var row = SpeS.el('div', 'unit'), info = SpeS.el('div');
    info.appendChild(SpeS.el('strong', '', title));
    if (sub) info.appendChild(SpeS.el('p', 'muted', sub));
    row.appendChild(info);
    if (control) row.appendChild(control);
    return row;
  }
  function actions(list) { var r = SpeS.el('div', 'actions'); list.forEach(function (b) { if (b) r.appendChild(b); }); return r; }
  function flip(label, on, onChange, disabled) {
    var b = SpeS.button(on ? 'Açık' : 'Kapalı', function () { onChange(!on); }, 'flip');
    b.setAttribute('role', 'switch');
    b.setAttribute('aria-checked', String(!!on));
    b.setAttribute('aria-label', label);
    b.disabled = !!disabled;
    return b;
  }
  function go(label, key, cls) { var b = SpeS.button(label, null, cls || ''); b.dataset.go = key; return b; }
  function readStatus() { return SpeS.call('chat_status', []).then(function (r) { if (r.ok) SpeS.state.status = r.data || {}; return r; }); }
  function write(name, args, okText) {
    return SpeS.call(name, args, { write: true }).then(function (r) {
      if (!r.ok) notice(r.error); else if (okText) SpeS.toast(okText);
      return r;
    });
  }

  // ---- Ses ----
  function readVoice() { return SpeS.call('voice_status', []).then(function (r) { st.voice = r.ok ? r.data : null; rerender(); }); }
  function talk() {
    if (st.listening) return;
    st.listening = true; st.voiceText = ''; rerender();
    SpeS.call('push_to_talk', [], { write: true }).then(function (r) {
      st.listening = false;
      var raw = r.data || {};
      st.voiceText = r.ok ? 'Duyulan: ' + String((raw && raw.transcript) || '') : r.error;
      rerender();
    });
  }
  function renderVoice(scene) {
    var v = st.voice || {};
    scene.appendChild(!st.voice ? SpeS.signal('loading', 'Ses durumu okunuyor')
      : st.listening ? SpeS.signal('running', 'Dinleniyor… konuş, susunca biter')
      : !v.mic ? SpeS.signal('error', 'Mikrofon bulunamadı') : SpeS.signal('empty', 'Ses hazır'));
    var pair = SpeS.el('div', 'pair');
    var speak = SpeS.button(st.listening ? 'Dinleniyor…' : 'Konuş', talk, 'accent');
    speak.disabled = !v.mic || st.listening;
    pair.appendChild(SpeS.box('Bas-konuş', ['Bir kez dinler; söylediğin klasik asistana gider. Dur her zaman dinlemeyi keser.',
      actions([speak]), st.voiceText ? SpeS.el('p', '', st.voiceText) : null, noticeLine()]));
    pair.appendChild(SpeS.box('Ses ayarları', [
      unit('Sesli yanıt', v.tts ? 'Yanıtlar sesli okunabilir' : 'Ses motoru yok', flip('Sesli yanıt', !!st.tts, function (on) {
        write('set_tts_enabled', [on]).then(function (r) { if (r.ok) st.tts = on; rerender(); });
      }, !v.tts)),
      unit('Uyandırma sözcüğü', 'Sürekli dinler; komutu duyunca çalışır', flip('Uyandırma sözcüğü', !!v.wake, function (on) {
        write('toggle_wake_word', [on]).then(readVoice);
      }, !v.mic))]));
    scene.appendChild(pair);
  }

  // ---- Telefon ----
  function readMobile() {
    return SpeS.call('mobile_access', []).then(function (r) {
      // Anahtar ve eşleştirme kodu burada atılır; görünüm yalnız adresi tutar.
      st.mobile = r.ok ? SpeS.mobileView(r.data) : { error: r.error };
      rerender();
    });
  }
  function renderMobile(scene) {
    var m = st.mobile;
    scene.appendChild(!m ? SpeS.signal('loading', 'Geçit okunuyor') : m.error ? SpeS.signal('error', m.error)
      : SpeS.signal('empty', 'Geçit açık · yerel ağ'));
    var copy = SpeS.button('Erişim anahtarını kopyala', function () {
      write('copy_mobile_token', [], 'Anahtar panoya kopyalandı. Telefonda yapıştır; kimseyle paylaşma.');
    }, 'accent');
    copy.disabled = !m || !m.canCopy;
    scene.appendChild(SpeS.box('Telefon erişimi', [SpeS.field('Yerel adres', m && m.address),
      SpeS.field('Uzaktan (Tailscale)', m && m.tailscale),
      'Anahtar ekranda gösterilmez; SpeS doğrudan panoya kopyalar.', actions([copy, SpeS.button('Yenile', readMobile)]), noticeLine()]));
  }

  // ---- Hafıza ----
  function readMemory() { return SpeS.call('memory_list', []).then(function (r) { st.memory = r.ok && Array.isArray(r.data) ? r.data : []; rerender(); }); }
  function renderMemory(scene) {
    var items = st.memory || [];
    scene.appendChild(!st.memory ? SpeS.signal('loading', 'Notlar okunuyor')
      : SpeS.signal('empty', items.length ? items.length + ' kayıt' : 'Hafıza boş'));
    var rows = items.map(function (item) {
      return unit(item.text, item.created_at ? new Date(item.created_at * 1000).toLocaleDateString('tr-TR') : '',
        SpeS.button('Unut', function () {
          write('memory_forget', [item.id], 'Kayıt unutuldu.').then(function (r) {
            if (r.ok && r.data && Array.isArray(r.data.items)) st.memory = r.data.items; rerender();
          });
        }));
    });
    var clear = SpeS.button('Tümünü temizle', function () {
      SpeS.confirm('Hafıza temizlensin mi?', [SpeS.field(items.length + ' kayıt', 'Kalıcı olarak silinir.')], 'Temizle', function () {
        write('memory_clear', [], 'Hafıza temizlendi.').then(readMemory);
      });
    }, 'risk');
    clear.disabled = !items.length;
    scene.appendChild(SpeS.box('Hatırlananlar', (rows.length ? rows : ['SpeS’in senin hakkında hatırladığı not yok.']).concat([actions([clear]), noticeLine()])));
  }

  // ---- Beceriler ----
  function readSkills() { return SpeS.call('skills_list', []).then(function (r) { st.skills = r.ok && Array.isArray(r.data) ? r.data : []; rerender(); }); }
  function renderSkills(scene) {
    var list = st.skills || [];
    scene.appendChild(!st.skills ? SpeS.signal('loading', 'Beceriler okunuyor') : SpeS.signal('empty', list.length + ' beceri rafta'));
    scene.appendChild(SpeS.box('Görev becerileri', (list.length ? list.map(function (s) {
      return unit(s.name, (s.description || '') + (s.source ? ' · ' + s.source : '') + (s.version ? ' · ' + s.version : ''));
    }) : ['Rafta beceri yok.']).concat(['Ekibin reddettiği bir beceriyi kurmak için sohbetteki mesajda “Yine de kur” seçilir.'])));
  }

  // ---- Güvenlik ----
  function readGuard() {
    return Promise.all([SpeS.call('tool_permissions', []), readStatus()]).then(function (r) {
      st.perms = r[0].ok && Array.isArray(r[0].data) ? r[0].data : []; rerender();
    });
  }
  function renderGuard(scene) {
    var banner = status().security_banner || {};
    scene.appendChild(banner.visible ? SpeS.signal('awaiting_approval', banner.count + ' güvenlik uyarısı bekliyor')
      : SpeS.signal('empty', 'Bekleyen güvenlik uyarısı yok'));
    var pair = SpeS.el('div', 'pair');
    var open = banner.conversation_id ? SpeS.button('Güvenlik sohbetini aç', function () {
      SpeS.emit('conversation.open', banner.conversation_id);
    }, banner.visible ? 'accent' : '') : null;
    pair.appendChild(SpeS.box('İzleyici', ['Uyarıların eylemleri (karantina, yoksay, geri al) güvenlik sohbetinde, her uyarının kendi kartındadır.',
      banner.latest ? SpeS.field('Son uyarı', banner.latest.summary || banner.latest.title || banner.latest.text) : null, actions([open])]));
    var perms = (st.perms || []).map(function (p) {
      var risky = (p.tools || []).filter(function (t) { return t.risk && t.risk !== 'low'; }).length;
      return unit(p.source, (p.tools || []).length + ' araç' + (risky ? ' · ' + risky + ' riskli' : ''), flip(p.source, p.enabled !== false, function (on) {
        write('set_tool_source', [p.source, on]).then(readGuard);
      }));
    });
    var safe = unit('Güvenli mod', 'Riskli araçlar onay ister', flip('Güvenli mod', !!st.safe, function (on) {
      write('set_safe_mode', [on]).then(function (r) { if (r.ok) st.safe = !!(r.data && r.data.enabled); rerender(); });
    }));
    var full = unit('Tam Yetki', 'Ajanlar proje dışında da çalışabilir', flip('Tam Yetki', !!st.full, function (on) {
      var apply = function () { write('set_full_access', [on]).then(function (r) { if (r.ok) st.full = !!(r.data && r.data.enabled); rerender(); }); };
      if (on) SpeS.confirm('Tam Yetki açılsın mı?', ['Ajanlar proje dışındaki dosyalara ve bilgisayara erişebilir. Windows yönetici yetkisi değildir; Durdur her zaman çalışır.'], 'Aç', apply);
      else apply();
    }));
    pair.appendChild(SpeS.box('Erişim sınırı', [safe, full].concat(perms.length ? perms : ['Araç kaynağı yok.']).concat([noticeLine()])));
    scene.appendChild(pair);
  }

  // ---- Ücretsiz sohbet ----
  function readFree() { return SpeS.call('free_chat', ['status', {}]).then(function (r) { st.free = r.ok ? r.data || {} : { error: r.error }; rerender(); }); }
  function renderFree(scene) {
    var f = st.free || {}, channels = Array.isArray(f.channels) ? f.channels : [];
    var connected = channels.filter(function (c) { return c.connected; });
    scene.appendChild(!st.free ? SpeS.signal('loading', 'Sağlayıcılar okunuyor') : f.error ? SpeS.signal('error', f.error)
      : connected.length ? SpeS.signal('empty', connected.length + ' kanal bağlı') : SpeS.signal('empty', 'Bağlantı kurulmadı'));
    var grid = SpeS.el('div', 'pair');
    var rows = channels.map(function (c) {
      var children = [SpeS.el('p', 'muted', (c.persona ? c.persona + ' · ' : '') + (c.privacy || ''))];
      if (c.connected) {
        children.push(unit('Mesaj gönderme izni', 'Bu kanala mesaj gider', flip('Gönderim', !!c.send, function (on) { SpeS.freeConsent(c.id, { send: on }).then(readFree); })));
        children.push(unit('Yedek kanal', 'Diğer kanal yanıt vermezse', flip('Yedek', !!c.backup, function (on) { SpeS.freeConsent(c.id, { backup: on }).then(readFree); })));
        children.push(actions([SpeS.button('Bağlantıyı kes', function () { write('free_chat', ['disconnect', { channel: c.id }]).then(readFree); }, 'risk')]));
      } else if (c.kind === 'account') {
        children.push('Bu kanal hesap girişiyle çalışır ve bu sürümde kapalıdır.');
      } else {
        var input = SpeS.el('input'); input.type = 'password'; input.autocomplete = 'off'; input.placeholder = 'API anahtarı';
        var label = SpeS.el('label', '', 'Anahtar'); label.appendChild(input);
        children.push(label);
        children.push(actions([SpeS.button('Bağla', function () {
          SpeS.freeConnect(c.id, input, { send: false, backup: false }).then(function (r) {
            SpeS.toast(r.ok ? c.label + ' bağlandı. Gönderim iznini ayrıca aç.' : r.error); return readFree();
          });
        }, 'accent')]));
      }
      return SpeS.box(c.label || c.id, children);
    });
    rows.forEach(function (b) { grid.appendChild(b); });
    scene.appendChild(grid);
    scene.appendChild(actions([SpeS.button('Ücretsiz sohbet aç', function () {
      write('free_chat', ['new', {}]).then(function (r) { if (r.ok) { SpeS.route('chat'); SpeS.refresh(); } });
    }, 'accent'), SpeS.button('Yenile', readFree)]));
    scene.appendChild(SpeS.el('p', 'muted', 'Ücretsiz kota sağlayıcının kendi koşullarına bağlıdır; garanti yoktur. Kanal değişince izinler o kanala aittir.'));
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- Ayarlar ----
  function readSettings() {
    return Promise.all([SpeS.call('ui_preferences', []), SpeS.call('window_state', [])]).then(function (r) {
      st.prefs = r[0].ok ? r[0].data || {} : {};
      st.win = r[1].ok ? r[1].data || {} : {};
      rerender();
    });
  }
  function renderSettings(scene) {
    var prefs = st.prefs || {}, win = st.win || {};
    var pair = SpeS.el('div', 'pair');
    // Kâğıt görünüm tercihi ayrı anahtardır (appearance); eski 'theme' anahtarı okunmaz.
    var theme = SpeS.el('select');
    [['system', 'Windows’a uy'], ['light', 'Kâğıt (açık)'], ['dark', 'Kâğıt gece (koyu)']].forEach(function (t) {
      var o = SpeS.el('option', '', t[1]); o.value = t[0]; o.selected = (prefs.appearance || 'system') === t[0]; theme.appendChild(o);
    });
    theme.addEventListener('change', function () {
      SpeS.applyTheme(theme.value);
      write('ui_set_preference', ['appearance', theme.value], 'Görünüm kaydedildi.').then(readSettings);
    });
    var tl = SpeS.el('label', '', 'Görünüm'); tl.appendChild(theme);
    var detail = SpeS.el('select');
    [['short', 'Kısa'], ['normal', 'Normal'], ['technical', 'Teknik']].forEach(function (t) {
      var o = SpeS.el('option', '', t[1]); o.value = t[0];
      o.selected = (((SpeS.state.status || {}).preferences || {}).response_detail || 'short') === t[0]; detail.appendChild(o);
    });
    detail.addEventListener('change', function () { write('chat_response_detail', [detail.value], 'Yanıt ayrıntısı kaydedildi.'); });
    var dl = SpeS.el('label', '', 'Yanıt ayrıntısı'); dl.appendChild(detail);
    pair.appendChild(SpeS.box('Görünüm', [tl, dl,
      unit('Kompakt pencere', 'Küçük, sürüklenebilir sohbet penceresi', flip('Kompakt', !!win.compact, function (on) {
        write('set_compact', [on]).then(readSettings);
      })),
      unit('Pencere', win.maximized ? 'Büyütülmüş' : 'Normal', actions([
        SpeS.button('Küçült', function () { SpeS.call('minimize', []); }),
        SpeS.button(win.maximized ? 'Geri yükle' : 'Büyüt', function () { SpeS.call('toggle_maximize', [!win.maximized]).then(readSettings); }),
        SpeS.button('Kapat', function () { SpeS.confirm('SpeS kapansın mı?', ['Çalışan işler güvenli biçimde durdurulur.'], 'Kapat', function () { SpeS.call('close', []); }); }, 'risk')]))]));
    // Klasik asistan: eski tek ajanlı yol; yeni ekip işi başlatmaz.
    var input = SpeS.el('input'); input.placeholder = 'Klasik asistana yaz…';
    var il = SpeS.el('label', '', 'Klasik asistan'); il.appendChild(input);
    var out = SpeS.el('p', 'muted', '');
    var provider = SpeS.el('select');
    [['nvidia', 'NVIDIA'], ['openai', 'OpenAI'], ['gemini', 'Gemini']].forEach(function (p) { var o = SpeS.el('option', '', p[1]); o.value = p[0]; provider.appendChild(o); });
    var key = SpeS.el('input'); key.type = 'password'; key.autocomplete = 'off'; key.placeholder = 'API anahtarı';
    var kl = SpeS.el('label', '', 'Klasik asistan anahtarı'); kl.appendChild(provider); kl.appendChild(key);
    pair.appendChild(SpeS.box('Klasik kayıtlar', [il, actions([
      SpeS.button('Gönder', function () {
        var text = input.value.trim(); if (!text) return;
        SpeS.call('send_chat', [text], { write: true }).then(function (r) { out.textContent = r.ok ? String((r.data && (r.data.reply || r.data)) || '') : r.error; input.value = ''; });
      }),
      SpeS.button('Sistem bilgisi', function () {
        SpeS.call('quick_action', ['sysinfo'], { write: true }).then(function (r) { out.textContent = r.ok ? String(r.data || '') : r.error; });
      }),
      SpeS.button('İptal', function () { SpeS.call('cancel_request', []); }),
      SpeS.button('Geçmişi temizle', function () {
        SpeS.confirm('Klasik geçmiş silinsin mi?', ['Ekip sohbetleri etkilenmez.'], 'Temizle', function () { write('clear_history', [], 'Klasik geçmiş temizlendi.'); });
      }, 'risk')]), out, kl, actions([SpeS.button('Anahtarı kaydet', function () {
        var value = key.value.trim(); key.value = '';
        if (value.length < 10) { notice('Geçerli bir anahtar gir.'); rerender(); return; }
        write('configure_api', [provider.value, value], 'Klasik asistan anahtarı kaydedildi.');
      })]), noticeLine()]));
    scene.appendChild(pair);
  }
  function renderAbout(scene) {
    var sign = SpeS.el('p', 'muted signature-mark', 'DESIGNED & ENGINEERED BY · CREATED BY ');
    sign.appendChild(SpeS.el('strong', '', 'ALI MEHDI'));
    scene.appendChild(SpeS.box('SpeS', [SpeS.field('Ekip', 'Fides (OpenAI Codex), Eos (Google Antigravity), Fatum (Anthropic Claude)'),
      SpeS.field('Arayüz', 'Kâğıt · sade, tek sütunlu, iki yüzeyli'), sign]));
  }

  SpeS.register('voice', { render: renderVoice, refresh: readVoice });
  SpeS.register('mobile', { render: renderMobile, refresh: readMobile, leave: function () { st.mobile = null; } });
  SpeS.register('memory', { render: renderMemory, refresh: readMemory });
  SpeS.register('skills', { render: renderSkills, refresh: readSkills });
  SpeS.register('guard', { render: renderGuard, refresh: readGuard });
  SpeS.register('free', { render: renderFree, refresh: readFree });
  SpeS.register('settings', { render: renderSettings, refresh: readSettings });
  SpeS.register('about', { render: renderAbout });
  // Bas-konuşta odak kaybı ve Dur dinlemeyi bıraktırır (host tek seferlik dinler, ekran durumu düşer).
  SpeS.on('stop', function () { st.listening = false; });
  if (typeof window.addEventListener === 'function') window.addEventListener('blur', function () { if (st.listening) { st.listening = false; } });
})();
"""
