"""Sohbet ekranı: konuşmalar, mesajlar, ekler, yanıtı kes ve devam et.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js chat, CONTRACT.md chat).
Sohbet yalnız konuşur: ``coordination_route`` çağırmaz, her mesaj salt okuma iznindedir.
İş başlatmak için taslak Yeni iş ekranına taşınır. Bütün metinler textContent ile yerleşir.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var SENDERS = { user: 'Sen', codex: 'Fides', antigravity: 'Eos', claude: 'Fatum', spes: 'SpeS', system: 'SpeS',
                  collaboration: 'Ekip' };
  var RECIPIENTS = [['collaboration', 'Ekip'], ['claude', 'Fatum'], ['codex', 'Fides'], ['antigravity', 'Eos']];
  var DETAIL = [['short', 'Kısa'], ['normal', 'Normal'], ['technical', 'Teknik']];
  var MAX_SHOWN = 200;

  SpeS.messageView = function (m) {
    m = m || {};
    var status = m.status || (m.metadata && m.metadata.status) || '';
    var user = m.role === 'user';
    var sender = String(m.sender || (user ? 'user' : 'spes')).toLowerCase();
    var internal = m.metadata && m.metadata.job_internal;
    if (internal && !user) {
      var step = /(?:ŞU ANKİ TAŞ|TAŞ):\s*([^\n]+)/.exec(String(m.content || ''));
      return { id: String(m.id || ''), kind: 'internal', name: 'SpeS', text: String(m.content || ''),
               summary: (internal === 'review' ? 'Kabul denetimi istendi' : 'Kilometre taşı görevi verildi') +
                        (step ? ': ' + step[1].trim().slice(0, 120) : '') };
    }
    return { id: String(m.id || ''), kind: user ? 'user' : status === 'failed' ? 'err' : 'bot',
             name: user ? 'Sen' : (SENDERS[sender] || sender),
             text: m.content ? String(m.content) : (status === 'running' || status === 'starting' ? '…' : '') };
  };
  // Aynı taslak için aynı istek kimliği: başarısız gönderim tekrarlanırsa host tek etki uygular.
  SpeS.draftId = function () {
    var text = null, id = '';
    return {
      idFor: function (t) { if (t !== text || !id) { text = t; id = SpeS.requestId('chat_send'); } return id; },
      sent: function () { text = null; id = ''; }
    };
  };

  var st = { busy: false, staged: [], draft: SpeS.draftId(), poll: 0, active: false, progress: '', messages: null,
             pinned: true, notice: '', draftText: '' };
  var ui = {};
  function status() { return SpeS.state.status || {}; }
  function conv() { return status().active_conversation || {}; }
  function list() { return Array.isArray(status().conversations) ? status().conversations : []; }
  function space() {
    var c = conv(), found = null;
    list().forEach(function (x) { if (x.id === c.id) found = x; });
    return (found && found.space) || c.space || 'chat';
  }
  function select(options, value, label) {
    var wrap = SpeS.el('label', '', label), sel = SpeS.el('select');
    options.forEach(function (o) {
      var opt = SpeS.el('option', '', o[1]);
      opt.value = o[0];
      if (o[0] === value) opt.selected = true;
      sel.appendChild(opt);
    });
    wrap.appendChild(sel);
    return { wrap: wrap, select: sel };
  }
  function notice(text) { st.notice = String(text || ''); if (ui.notice) ui.notice.textContent = st.notice; }

  function readStatus() {
    return SpeS.call('chat_status', []).then(function (r) {
      if (r.ok) { SpeS.state.status = r.data || {}; SpeS.emit('status.read', SpeS.state.status); }
      else notice('Durum okunamadı: ' + r.error);
      return r;
    });
  }

  // ---- mesajlar ----
  function renderMessages() {
    var box = ui.dialogue;
    if (!box) return;
    var near = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
    var msgs = (st.messages || conv().messages || []).filter(function (m) { return m && m.id; });
    SpeS.clear(box);
    if (!msgs.length) {
      box.appendChild(SpeS.el('p', 'muted', space() === 'work'
        ? 'Bu iş konuşmasında henüz mesaj yok.' : 'İlk mesajını yaz. Burada yanıt alırsın; dosya işlemi başlamaz.'));
    }
    msgs.slice(-MAX_SHOWN).forEach(function (m) {
      var v = SpeS.messageView(m);
      if (v.kind === 'user') {
        box.appendChild(SpeS.el('div', 'bubble', v.text));
        return;
      }
      if (v.kind === 'internal') {
        // SpeS'in uzun işte ekibe verdiği kendi talimatı: tek katlanmış satır.
        var fold = SpeS.el('details', 'muted');
        fold.appendChild(SpeS.el('summary', '', v.summary));
        var body = SpeS.el('pre', '', v.text);
        body.style.whiteSpace = 'pre-wrap';
        fold.appendChild(body);
        box.appendChild(fold);
        return;
      }
      var who = SpeS.el('div', 'name', v.name);
      box.appendChild(who);
      box.appendChild(SpeS.el('p', v.kind === 'err' ? 'no' : '', v.text || 'Yanıt yok.'));
      if (v.kind === 'err') box.appendChild(SpeS.button('Devam taslağı hazırla', function () { prepareResume(v.id); }));
      var meta = m.metadata || {};
      var alertActs = SpeS.alertActions ? SpeS.alertActions(meta.security_alert) : [];
      if (alertActs.length) {
        var row = SpeS.el('div', 'actions');
        alertActs.forEach(function (a) {
          row.appendChild(SpeS.button(a[1], function () {
            SpeS.confirm(a[1] + '?', [SpeS.field('Uyarı', meta.security_alert.title || meta.security_alert.summary || meta.security_alert.id)],
              a[1], function () {
                SpeS.call('security_act', [String(meta.security_alert.id), a[0]], { write: true }).then(function (r) {
                  SpeS.toast(r.ok ? 'İşlem uygulandı.' : r.error); return readStatus().then(rerender);
                });
              });
          }, a[0] === 'ignore' || a[0] === 'undo' ? '' : 'risk'));
        });
        box.appendChild(row);
      }
      if (meta.skill_override && meta.skill_override.id) {
        box.appendChild(SpeS.button('Yine de kur', function () {
          SpeS.call('skill_override', [conv().id || '', String(meta.skill_override.id)], { write: true }).then(function (r) {
            SpeS.toast(r.ok ? 'Beceri kuruluyor.' : r.error);
          });
        }));
      }
    });
    if (near || st.pinned) box.scrollTop = box.scrollHeight;
    st.pinned = false;
  }
  function renderSignal() {
    if (!ui.signal) return;
    var receipt = st.receipt;
    var next = receipt && (receipt.status === 'pending' || receipt.status === 'failed')
      ? SpeS.signal('stopped', receipt.status === 'failed' ? 'Durdurma doğrulanamadı; yeniden Durdur’a bas.' : 'Durdurma doğrulanıyor…')
      : st.active ? SpeS.signal('running', st.progress || 'Ekip yanıtlıyor…')
      : SpeS.signal('empty', space() === 'work' ? 'İş konuşması · yanıtlar burada' : 'Sohbet · işlem başlatmaz');
    ui.signal.replaceWith(next);
    ui.signal = next;
    if (ui.cancel) ui.cancel.disabled = !st.active;
  }
  function renderChips() {
    var box = ui.chips;
    if (!box) return;
    SpeS.clear(box);
    st.staged.forEach(function (item) {
      var row = SpeS.el('div', 'unit');
      var info = SpeS.el('div');
      info.appendChild(SpeS.el('strong', '', item.name));
      info.appendChild(SpeS.el('p', 'muted', 'Ek · ' + Math.max(1, Math.round((item.size || 0) / 1024)) + ' KB'));
      row.appendChild(info);
      row.appendChild(SpeS.button('Kaldır', function () {
        SpeS.call('chat_attach_remove', [conv().id, item.id], { write: true }).then(function (r) {
          if (r.ok && r.data && Array.isArray(r.data.items)) st.staged = r.data.items;
          else if (!r.ok) notice(r.error);
          renderChips();
        });
      }));
      box.appendChild(row);
    });
  }
  function loadAttachments() {
    var cid = conv().id;
    if (!cid || conv().free) return;
    SpeS.call('chat_attach_list', [cid]).then(function (r) {
      if (r.ok && r.data && Array.isArray(r.data.items)) { st.staged = r.data.items; renderChips(); }
    });
  }

  // Yarım kalan yanıttan yeni iş taslağı: gönderilmez, Yeni iş ekranında salt okuma ile açılır.
  function prepareResume(messageId) {
    SpeS.call('chat_prepare_resume', [conv().id, messageId]).then(function (r) {
      if (!r.ok || !r.data) { notice(r.error || 'Taslak hazırlanamadı'); return; }
      if (r.data.warning) SpeS.toast(r.data.warning);
      SpeS.route('start', { text: String(r.data.draft || '') });
    });
  }

  // ---- yanıt yoklama ----
  function stopPolling() { clearInterval(st.poll); st.poll = 0; }
  function pollOnce() {
    return SpeS.call('chat_poll', []).then(function (r) {
      if (!r.ok || !r.data) return;
      var d = r.data;
      if (d.conversation_id && d.conversation_id === conv().id && Array.isArray(d.messages) && d.messages.length) {
        st.messages = d.messages;
        renderMessages();
      }
      st.active = !!d.active;
      st.receipt = d.stop_receipt || null;
      var meta = d.metadata || {};
      st.progress = d.queued_instructions ? d.queued_instructions + ' ek talimat sırada; mevcut adım sürüyor…'
        : meta.progress_step || (Array.isArray(meta.progress) && meta.progress.length ? meta.progress[meta.progress.length - 1] : '');
      renderSignal();
      var cleanup = st.receipt && (st.receipt.status === 'pending' || st.receipt.status === 'failed');
      if (st.active || cleanup) { if (!st.poll) st.poll = setInterval(pollOnce, 500); }
      else if (st.poll) { stopPolling(); st.messages = null; readStatus().then(rerender); }
    });
  }

  // ---- eylemler ----
  function send() {
    var text = ui.draft.value.trim();
    if (!text && st.staged.length) text = 'Eklediğim dosyaları inceleyin.';
    var c = conv();
    if (!text || st.busy || !c.id) return;
    var agent = ui.recipient.value, id = st.draft.idFor(text);
    st.busy = true;
    ui.send.disabled = true;
    SpeS.call('chat_send', [text, agent, c.id, false, false, 'read-only', null, id],
              { write: true, reread: readStatus }).then(function (r) {
      st.busy = false;
      ui.send.disabled = false;
      if (!r.ok) { notice(r.error); return; }
      st.draft.sent();
      if (ui.draft.value.trim() === text) { ui.draft.value = ''; st.draftText = ''; }
      st.staged = [];
      renderChips();
      notice(r.duplicate ? 'Bu mesaj zaten iletilmişti.' : (r.data && r.data.queued ? 'Ek talimat sıraya alındı.' : ''));
      st.pinned = true;
      st.active = true;
      renderSignal();
      pollOnce();
    });
  }
  function setRecipient(agent) {
    var c = conv();
    if (!c.id) return;
    SpeS.call('chat_set_agent', [c.id, agent], { write: true, reread: readStatus }).then(function (r) {
      if (!r.ok) notice(r.error);
      return readStatus();
    });
  }
  function openSpace(target) {
    if (target === space() || st.active) return;
    SpeS.call('chat_open_space', [target], { write: true, reread: readStatus }).then(function (r) {
      if (!r.ok) notice('Alan değiştirilemedi: ' + r.error);
      st.messages = null;
      st.pinned = true;
      return readStatus().then(rerender);
    });
  }
  function openConversation(id) {
    if (st.active) { notice('Yanıt sürerken konuşma değiştirilemez. Önce yanıtı kes.'); return; }
    SpeS.call('chat_select', [id], { write: true, reread: readStatus }).then(function (r) {
      if (!r.ok) notice(r.error);
      st.messages = null;
      st.pinned = true;
      return readStatus().then(function () { loadAttachments(); rerender(); });
    });
  }
  function newConversation() {
    var work = space() === 'work', project = SpeS.currentProject();
    SpeS.call('chat_new', [work ? 'Yeni Görev' : 'Yeni Sohbet', 'collaboration', work && project ? project.id : '', space()],
              { write: true, reread: readStatus }).then(function (r) {
      if (!r.ok) notice(r.error);
      st.messages = null;
      return readStatus().then(rerender);
    });
  }
  function deleteConversation(item) {
    SpeS.confirm('Konuşma silinsin mi?', [SpeS.field(item.title, 'Mesajları kalıcı olarak silinir. Proje dosyalarına dokunulmaz.')],
      'Sil', function () {
        SpeS.call('chat_delete', [item.id, true], { write: true, reread: readStatus }).then(function (r) {
          if (!r.ok) notice(r.error); else SpeS.toast('Konuşma silindi.');
          st.messages = null;
          return readStatus().then(rerender);
        });
      });
  }
  function purgeSpace() {
    var target = space(), ids = list().filter(function (x) { return x.space === target && !x.free; })
      .map(function (x) { return x.id; });
    if (!ids.length) return;
    SpeS.confirm(target === 'work' ? 'Bütün iş konuşmaları silinsin mi?' : 'Bütün sohbetler silinsin mi?',
      [SpeS.field(ids.length + ' konuşma', 'Mesajlar kalıcı olarak silinir. Proje dosyalarına dokunulmaz.')], 'Hepsini sil',
      function () {
        SpeS.call('chat_delete_space', [target, ids, true], { write: true, reread: readStatus }).then(function (r) {
          if (!r.ok) notice(r.error); else SpeS.toast('Alan temizlendi.');
          st.messages = null;
          return readStatus().then(rerender);
        });
      });
  }
  // Yapıştırılan veya bırakılan dosyalar: host boyut ve tür sınırını uygular (14 MB).
  function addFiles(list) {
    var cid = conv().id;
    Array.prototype.slice.call(list, 0, 10).forEach(function (file) {
      if (file.size > 10 * 1024 * 1024) { notice(file.name + ' çok büyük; Dosya seç düğmesini kullan.'); return; }
      var reader = new FileReader();
      reader.onload = function () {
        var data = String(reader.result || '').split(',')[1] || '';
        SpeS.call('chat_attach_data', [cid, file.name, data], { write: true }).then(function (r) {
          if (r.ok && r.data && Array.isArray(r.data.items)) st.staged = r.data.items; else if (!r.ok) notice(r.error);
          renderChips();
        });
      };
      reader.readAsDataURL(file);
    });
  }
  function pickFiles() {
    var cid = conv().id;
    if (!cid) return;
    SpeS.call('chat_attach_pick', [cid], { write: true }).then(function (r) {
      if (r.ok && r.data && Array.isArray(r.data.items)) st.staged = r.data.items;
      else if (!r.ok) notice(r.error);
      renderChips();
    });
  }
  function cancel() {
    var cid = conv().id;
    SpeS.call('chat_cancel', [cid || '']).then(function (r) {
      if (!r.ok) notice('Yanıt kesilemedi: ' + r.error);
      st.receipt = r.ok && r.data ? r.data.stop_receipt || null : null;
      pollOnce();
    });
  }
  function resume() {
    var cid = conv().id;
    if (!cid || st.active) return;
    SpeS.call('chat_continue', [cid], { write: true, reread: readStatus }).then(function (r) {
      if (!r.ok) { notice(r.error); return; }
      st.active = true;
      renderSignal();
      pollOnce();
    });
  }
  function applyDetail(level) {
    SpeS.call('chat_response_detail', [level], { write: true }).then(function (r) {
      SpeS.toast(r.ok ? 'Yanıt ayrıntısı kaydedildi.' : 'Kaydedilemedi: ' + r.error);
      return readStatus();
    });
  }

  // ---- çizim ----
  function conversationsBox() {
    var target = space();
    var tabs = SpeS.el('div', 'actions');
    [['chat', 'Sohbetler'], ['work', 'İşler']].forEach(function (s) {
      var b = SpeS.button(s[1], function () { openSpace(s[0]); }, s[0] === target ? 'accent' : '');
      b.setAttribute('aria-pressed', String(s[0] === target));
      tabs.appendChild(b);
    });
    var head = SpeS.el('div', 'actions');
    head.appendChild(SpeS.button(target === 'work' ? 'Yeni iş konuşması' : 'Yeni sohbet', newConversation));
    var items = list().filter(function (x) { return x.space === target; });
    var rows = items.slice(0, 40).map(function (item) {
      var row = SpeS.el('div', 'unit'), info = SpeS.el('div');
      info.appendChild(SpeS.el('strong', '', (item.title || 'Sohbet') + (item.free ? ' · ücretsiz' : '')));
      info.appendChild(SpeS.el('p', 'muted', (item.message_count || 0) + ' mesaj' + (item.is_active ? ' · açık' : '')));
      row.appendChild(info);
      var acts = SpeS.el('div', 'actions');
      if (!item.is_active) acts.appendChild(SpeS.button('Aç', function () { openConversation(item.id); }));
      acts.appendChild(SpeS.button('Sil', function () { deleteConversation(item); }));
      row.appendChild(acts);
      return row;
    });
    var detail = select(DETAIL, (status().preferences || {}).response_detail || 'short', 'Yanıt ayrıntısı');
    var tail = SpeS.el('div', 'actions');
    tail.appendChild(SpeS.button('Uygula', function () { applyDetail(detail.select.value); }));
    tail.appendChild(SpeS.button(target === 'work' ? 'İş alanını temizle' : 'Sohbet alanını temizle', purgeSpace, 'risk'));
    return SpeS.box('Konuşmalar', [tabs, head].concat(rows.length ? rows : ['Bu alanda konuşma yok.'])
      .concat([detail.wrap, tail]));
  }
  function talkBox() {
    var c = conv(), work = space() === 'work';
    ui.signal = SpeS.el('div');
    ui.dialogue = SpeS.el('div', 'dialogue');
    ui.dialogue.setAttribute('aria-live', 'polite');
    var recipient = select(RECIPIENTS, c.agent || 'collaboration', 'Kime');
    ui.recipient = recipient.select;
    ui.recipient.addEventListener('change', function () { setRecipient(ui.recipient.value); });
    var draftLabel = SpeS.el('label', '', work ? 'Ekibe yaz' : 'Mesaj');
    ui.draft = SpeS.el('textarea');
    ui.draft.rows = 3;
    ui.draft.maxLength = 20000;
    ui.draft.placeholder = work ? 'Ekibe bir not veya soru yaz…' : 'Ekiple sohbet et…';
    ui.draft.value = st.draftText || '';
    ui.draft.addEventListener('input', function () { st.draftText = ui.draft.value; });
    ui.draft.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); send(); } });
    if (!c.free) {
      ui.draft.addEventListener('paste', function (e) {
        var files = e.clipboardData && e.clipboardData.files;
        if (files && files.length) { e.preventDefault(); addFiles(files); }
      });
      ui.draft.addEventListener('dragover', function (e) { e.preventDefault(); });
      ui.draft.addEventListener('drop', function (e) {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) { e.preventDefault(); addFiles(e.dataTransfer.files); }
      });
    }
    draftLabel.appendChild(ui.draft);
    var acts = SpeS.el('div', 'actions');
    ui.send = SpeS.button('Gönder', send, 'accent');
    acts.appendChild(ui.send);
    if (!c.free) acts.appendChild(SpeS.button('Dosya seç', pickFiles));
    if (c.free) { var fb = SpeS.button('Kanallar', null); fb.dataset.go = 'free'; acts.appendChild(fb); }
    else if (!work) acts.appendChild(SpeS.button('İş olarak aç', function () { SpeS.route('start', { text: ui.draft.value }); }));
    else { var tree = SpeS.button('İş ağacı', null); tree.dataset.go = 'tree'; acts.appendChild(tree); }
    ui.chips = SpeS.el('div');
    var turn = SpeS.el('div', 'actions');
    ui.cancel = SpeS.button('Yanıtı kes', cancel);
    turn.appendChild(ui.cancel);
    turn.appendChild(SpeS.button('Devam et', resume));
    ui.notice = SpeS.el('p', 'muted', st.notice);
    ui.notice.setAttribute('role', 'status');
    var title = c.title || (work ? 'İş konuşması' : 'Sohbet');
    if (c.free) recipient.wrap.hidden = true;
    return SpeS.box(title, [ui.signal, c.free ? 'Ücretsiz sohbet · kendi anahtarınla, işlem başlatmaz.' : work ? 'İş konuşması. Yeni iş Yeni iş ekranından başlar; buradaki mesajlar salt okuma iznindedir.'
      : 'Burada yanıt alırsın. Dosya işlemi veya masaüstü görevi başlamaz.', ui.dialogue, recipient.wrap, draftLabel, acts,
      ui.chips, turn, ui.notice]);
  }
  function render(scene) {
    var c = conv();
    var pair = SpeS.el('div', 'pair');
    pair.appendChild(talkBox());
    pair.appendChild(conversationsBox());
    scene.appendChild(pair);
    renderSignal();
    renderMessages();
    renderChips();
  }
  function rerender() { SpeS.rerender('chat'); }

  SpeS.register('chat', {
    render: render,
    refresh: function () {
      st.pinned = true;
      return readStatus().then(function () { rerender(); loadAttachments(); return pollOnce(); });
    },
    leave: function () { stopPolling(); }
  });
  SpeS.on('stop', function () { if (SpeS.state.screen === 'chat') pollOnce(); });
})();
"""
