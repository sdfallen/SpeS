"""Konuşma yüzeyi: kenar çubuğu, mesajlar, yazma kutusu, iş ve izin kartları, ekip ve bildirimler.

Tasarım: docs/superpowers/specs/2026-12-18-kagit-ui-design.md.
- Sohbet alanında gönderim her zaman salt okumadır; iş yönlendirmesi çağrılmaz.
- İş alanında gönderim ``SpeS.startWork`` (js_start) üzerinden gider; yazma onay ister.
- İzin yalnız bekleyen isteğin kimliğiyle ve kullanıcının tıklamasıyla verilir.
- Ekipten ayırma lider ya da yazmakta olan ajan için onay ister.
Bütün metinler textContent ile yerleşir.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var SENDERS = { user: 'Sen', codex: 'Fides', antigravity: 'Eos', claude: 'Fatum', spes: 'SpeS', system: 'SpeS',
                  collaboration: 'Ekip' };
  var RECIPIENTS = [['collaboration', 'Ekip'], ['claude', 'Fatum'], ['codex', 'Fides'], ['antigravity', 'Eos']];
  var LEVELS = [['read-only', 'Salt okuma'], ['project', 'Proje'], ['full', 'Tam Yetki']];
  var JOB_LABEL = { running: 'Sürüyor', paused: 'Duraklatıldı', needs_user: 'Kararın gerekiyor', waiting_limit: 'Limit bekliyor',
                    done: 'Bitti', stopped: 'Durduruldu', failed: 'Hata', expired: 'Süresi doldu' };
  var MAX_SHOWN = 200, LIVE_SHOWN = 5;

  SpeS.messageView = function (m) {
    m = m || {};
    var status = m.status || (m.metadata && m.metadata.status) || '';
    var user = m.role === 'user';
    var internal = m.metadata && m.metadata.job_internal;
    // SpeS'in uzun iş talimatları (taş görevi, kabul denetimi) kullanıcı rolüyle kaydedilir;
    // kullanıcının kendi mesajı değildir, "Sen" diye çizilmez (20 Ara: istek tekrar gidiyor sanıldı).
    if (internal) {
      var step = /(?:ŞU ANKİ TAŞ|TAŞ):\s*([^\n]+)/.exec(String(m.content || ''));
      return { id: String(m.id || ''), kind: 'internal', name: 'SpeS', text: String(m.content || ''),
               summary: (internal === 'review' ? 'Kabul denetimi istendi' : 'Kilometre taşı görevi verildi') +
                        (step ? ': ' + step[1].trim().slice(0, 120) : '') };
    }
    var sender = String(m.sender || (user ? 'user' : 'spes')).toLowerCase();
    // Hostun teknik ek işareti (core.response_style.DETAIL_MARKER): asıl metnin altında katlı durur.
    var parts = user ? [String(m.content || '')] : String(m.content || '').split('---TEKNIK_AYRINTILAR---');
    return { id: String(m.id || ''), kind: user ? 'user' : status === 'failed' ? 'err' : 'bot',
             name: user ? 'Sen' : (SENDERS[sender] || sender),
             text: m.content ? (parts.length > 1 ? parts[0].trim() : parts[0]) : (status === 'running' || status === 'starting' ? '…' : ''),
             detail: parts.slice(1).join('\n').trim() };
  };
  // Geçmeyen adımda duran iş (20 Ara, Ali): sade neden, öneri ve seçenekler. Teknik metin "Ayrıntı"da katlı.
  SpeS.blockedView = function (job) {
    var b = job && job.status === 'needs_user' && !job.stopped && job.blocked;
    if (!b) return null;
    var suggest = ['retry', 'other_way'].indexOf(b.suggest) !== -1 ? b.suggest : 'other_way';
    var choices = [['retry', 'Tekrar dene'], ['other_way', 'Başka yolla dene'], ['skip_step', 'Bu adımı atla']]
      .map(function (c) { return { action: c[0], label: c[1], primary: c[0] === suggest }; });
    var tries = Number(b.attempts || 0);
    return { title: (b.step ? b.step + '. adım geçmedi' : 'Adım geçmedi') + (tries > 1 ? ' (' + tries + ' deneme)' : ''),
             step: String(b.title || ''), reason: String(b.reason || 'Bu adım geçmedi.'),
             hint: String(b.hint || ''), detail: String(b.detail || '').trim(),
             note: 'İş burada durdu; sıradaki adıma geçmedi. Nasıl denenmesini istediğini aşağıya da yazabilirsin.',
             key: String(b.milestone || '') + '@' + String(b.at || ''),
             choices: choices };
  };
  // Ajanın canlı adımları (chat_poll agent_progress): biten adımlar, şu anki satır, geçen süre.
  // Yalnız gösterimdir; kanıt ya da başarı iddiası değildir.
  SpeS.liveView = function (entry, startedAt, now) {
    entry = entry || {};
    var steps = Array.isArray(entry.activity_steps) ? entry.activity_steps : [];
    var done = entry.activity_step_live ? steps.slice(0, -1) : steps;
    var secs = startedAt ? Math.max(0, Math.floor(now - startedAt)) : 0;
    return { done: done.map(function (s) { return { text: String(s.done || ''), at: s.at || 0 }; }),
             now: String(entry.activity_now || entry.step || 'Başlıyor…').replace(/\.\.\.$/, '…'),
             time: Math.floor(secs / 60) + ':' + ('0' + secs % 60).slice(-2) };
  };
  // "Dur" yazan kullanıcı durdurmak ister; ekibe talimat olarak gitmez.
  SpeS.isStopText = function (text) {
    // Türkçe büyük İ ("İptal") JS'nin /i eşlemesinde i sayılmaz (19 Ara incelemesi).
    return /^(dur|durun|durdur|durdurun|stop|iptal)[\s.!]*$/i.test(String(text || '').trim().replace(/İ/g, 'i'));
  };
  // "Dur" Durdur düğmesiyle aynıdır: çalışan tur, yolda olan gönderim ya da hiçbir şey yokken de durdurur,
  // asla ekibe talimat ya da yeni istek olarak gitmez. Tek istisna: sohbeti dinleyen duraklatılmış uzun iş;
  // ona metin olarak gider ve iş orada durur (core.job_intent).
  SpeS.stopIntent = function (text, s) {
    s = s || {};
    if (!SpeS.isStopText(text)) return 'send';
    if (s.active || s.busy) return 'stop';
    return s.jobOwnsChat ? 'send' : 'stop';
  };
  // Yoklanan mesajlar yalnız kendi konuşmalarında çizilir: konuşma değişirken gelen eski yanıt
  // yeni konuşmanın yerine geçmez (19 Ara incelemesi).
  SpeS.messagesFor = function (messages, messagesCid, c) {
    c = c || {};
    return messages && messagesCid === c.id ? messages : c.messages;
  };
  // Proje taraması: biri sürerken yenisi başlamaz; iş yokken aynı konuşma ve son mesaj için bir kez yeter.
  SpeS.shotDue = function (busy, lastKey, key, running) {
    if (busy) return false;
    return !!running || lastKey !== key;
  };
  // Sohbet en altı izlesin mi? Yukarı her hareket izlemeyi hemen bırakır; yalnız en alta dönünce yeniden başlar.
  SpeS.followBottom = function (follow, lastTop, top, gap) {
    if (gap <= 2) return true;
    return top < lastTop - 1 ? false : follow;
  };
  // Başarısız yanıttan önceki kullanıcı isteği ("Yeniden dene" kutuya bunu yazar; kendiliğinden göndermez).
  SpeS.requestBefore = function (messages, id) {
    var found = '';
    for (var i = 0; i < (messages || []).length; i++) {
      if (String(messages[i].id) === String(id)) return found;
      if (messages[i].role === 'user') found = String(messages[i].content || '');
    }
    return '';
  };
  // Aynı taslak için aynı istek kimliği: başarısız gönderim tekrarlanırsa host tek etki uygular.
  SpeS.draftId = function () {
    var text = null, id = '';
    return {
      idFor: function (t) { if (t !== text || !id) { text = t; id = SpeS.requestId('chat_send'); } return id; },
      sent: function () { text = null; id = ''; }
    };
  };
  // Kenar çubuğu grupları: Bugün, Bu hafta, Daha eski (updated_at saniye).
  SpeS.groupConversations = function (list, space, now) {
    var day = 86400, groups = [['Bugün', []], ['Bu hafta', []], ['Daha eski', []]];
    (list || []).filter(function (c) { return (c.space || 'chat') === space; }).forEach(function (c) {
      var age = now - Number(c.updated_at || c.created_at || 0);
      groups[age < day ? 0 : age < 7 * day ? 1 : 2][1].push(c);
    });
    return groups.filter(function (g) { return g[1].length; });
  };
  // Başka bir yerde bekleyen ve bu ekrandan görülmesi gereken durumlar.
  SpeS.pendingItems = function (status, natural, currentCid) {
    var out = [];
    status = status || {};
    var pending = natural && natural.pending;
    if (pending && pending.id) out.push({ kind: 'approval', text: 'Masaüstü izni bekliyor', cid: pending.conversation_id || '',
                                          here: pending.conversation_id === currentCid });
    if (status.writer_recovery && status.writer_recovery.blocked) out.push({ kind: 'writer', text: 'Yazıcı kilidi incelenmeli', go: 'jobs' });
    var card = status.resume_card;
    if (card && card.status === 'needs_user') out.push({ kind: 'job', text: 'Bir iş kararını bekliyor: ' + SpeS.jobTitle(card.goal), cid: card.conversation_id || '' });
    var sec = status.security_banner;
    if (sec && sec.visible) out.push({ kind: 'security', text: (sec.count || 1) + ' güvenlik uyarısı', cid: sec.conversation_id || '' });
    return out;
  };

  var st = { busy: false, staged: [], draft: SpeS.draftId(), poll: 0, timer: 0, active: false, progress: '', messages: null,
             receipt: null, jobs: [], natural: null, collapsed: false, notice: '', noticeErr: false, pinned: true };
  function $(s) { return SpeS.$(s); }
  function status() { return SpeS.state.status || {}; }
  function conv() { return status().active_conversation || {}; }
  function list() { return Array.isArray(status().conversations) ? status().conversations : []; }
  function space() {
    var c = conv(), found = null;
    list().forEach(function (x) { if (x.id === c.id) found = x; });
    return (found && found.space) || c.space || 'chat';
  }
  function notice(text, err) {
    st.notice = String(text || ''); st.noticeErr = !!err;
    var n = $('#note'); if (n) { n.textContent = st.notice; n.classList.toggle('err', st.noticeErr); }
  }
  function svgMark(size) {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('width', size); s.setAttribute('height', size); s.setAttribute('aria-hidden', 'true'); s.setAttribute('class', 'mark');
    var u = document.createElementNS('http://www.w3.org/2000/svg', 'use'); u.setAttribute('href', '#spes-mark'); s.appendChild(u);
    return s;
  }

  // ---- okuma ----
  function readAll() {
    return Promise.all([SpeS.call('chat_status', []), SpeS.call('job_list', []), SpeS.call('natural_status', [])]).then(function (r) {
      // Köprü hazır olmadan yapılan ilk okumanın uyarısı, başarılı okumada kalkar.
      if (r[0].ok) { SpeS.state.status = r[0].data || {}; SpeS.emit('status.read', SpeS.state.status); if (st.statusErr) { st.statusErr = false; notice(''); } }
      else { st.statusErr = true; notice('Durum okunamadı: ' + r[0].error, true); }
      if (r[1].ok && Array.isArray(r[1].data)) st.jobs = r[1].data;
      st.natural = r[2].ok ? r[2].data || {} : st.natural;
      renderAll();
      return r;
    });
  }
  function readStatus() { return readAll(); }
  // Çalışan tur açık konuşmanın mı? Başka konuşmadayken iş arkada sürer, gezinme serbesttir.
  function here() { return !!st.active && (!st.turnCid || st.turnCid === conv().id); }
  function turnTitle() {
    var c = list().filter(function (x) { return x.id === st.turnCid; })[0];
    return c && c.title || 'Başka bir konuşma';
  }

  // ---- kenar çubuğu ----
  function renderSide() {
    var sp = space();
    document.querySelectorAll('#space button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.space === sp)); });
    $('#newBtn span').textContent = sp === 'work' ? 'Yeni iş' : 'Yeni sohbet';
    var nav = SpeS.clear($('#convList')), cid = conv().id;
    var groups = SpeS.groupConversations(list(), sp, Date.now() / 1000);
    if (!groups.length) nav.appendChild(SpeS.el('p', 'side-empty', sp === 'work' ? 'Henüz iş yok.' : 'Henüz sohbet yok.'));
    groups.forEach(function (g) {
      nav.appendChild(SpeS.el('div', 'h', g[0]));
      g[1].forEach(function (c) {
        var row = SpeS.el('div', 'conv');
        if (c.id === cid) row.setAttribute('aria-current', 'true');
        if (st.active && c.id === st.turnCid) { var dot = SpeS.el('i', 'run'); dot.title = 'Ajanlar burada çalışıyor'; row.appendChild(dot); }
        var open = SpeS.button((c.title || 'Sohbet') + (c.free ? ' · ücretsiz' : ''), function () { openConversation(c.id); }, 'open');
        open.title = c.title || '';
        var more = SpeS.button('⋯', function () { convMenu(c); }, 'more');
        more.setAttribute('aria-label', (c.title || 'Sohbet') + ' için seçenekler');
        row.appendChild(open); row.appendChild(more);
        nav.appendChild(row);
      });
    });
  }
  function convMenu(c) {
    var menu = SpeS.el('div', 'menu');
    menu.appendChild(SpeS.button('Sil', function () { deleteConversation(c); }));
    menu.appendChild(SpeS.button(space() === 'work' ? 'Bütün işleri sil' : 'Bütün sohbetleri sil', purgeSpace));
    SpeS.panel.open(c.title || 'Sohbet', [menu]);
  }

  // ---- üst çubuk: başlık, ekip, bildirimler ----
  function renderBar() {
    var c = conv();
    if (SpeS.state.screen === 'chat') $('#title').textContent = c.title || 'SpeS';
    var model = SpeS.treeModel(status(), st.jobs);
    var faces = SpeS.clear($('#faces'));
    model.members.forEach(function (m) {
      var f = SpeS.el('i', 'face' + (m.leader ? ' lead' : '') + (m.attached ? '' : ' off'), m.name.slice(0, m.name === 'Fatum' ? 2 : 1));
      f.title = m.name + (m.leader ? ' · lider' : '') + ' · ' + m.state;
      faces.appendChild(f);
    });
    var live = st.live || {}, working = model.members.filter(function (m) { return m.busy || (live[m.agent] && live[m.agent].status === 'running'); }).length;
    $('#teamText').textContent = model.leader === null ? 'Lider seç' : working ? working + ' ajan çalışıyor' : st.active ? 'Ekip çalışıyor' : 'Ekip hazır';
    var items = SpeS.pendingItems(status(), st.natural, c.id).filter(function (x) { return !x.here; });
    $('#alerts').hidden = !items.length;
    $('#alertCount').textContent = String(items.length);
    var job = model.job;
    SpeS.setLive(st.active || !!(job && job.status === 'running') || !!(st.natural && st.natural.active));
  }
  function openTeam() {
    var model = SpeS.treeModel(status(), st.jobs), cid = conv().id;
    var lines = [];
    model.members.forEach(function (m) {
      var row = SpeS.el('div', 'member');
      row.appendChild(SpeS.el('i', 'face' + (m.leader ? ' lead' : '') + (m.attached ? '' : ' off'), m.name.slice(0, m.name === 'Fatum' ? 2 : 1)));
      var info = SpeS.el('div');
      info.appendChild(SpeS.el('strong', '', m.name + (m.leader ? ' · lider' : '')));
      info.appendChild(SpeS.el('small', '', m.provider + ' · ' + m.state));
      row.appendChild(info);
      var acts = SpeS.el('div', 'actions');
      if (m.attached && !m.leader && !m.pending) acts.appendChild(SpeS.button('Lider yap', function () { teamWrite('chat_set_team_lead', [cid, m.agent, model.version]); }));
      if (m.attached && !m.pending) acts.appendChild(SpeS.button('Ayır', function () { leave(m); }, 'risk'));
      if (!m.attached || m.pending) acts.appendChild(SpeS.button(m.pending ? 'Geri çek' : 'Ekibe kat', function () { teamWrite('chat_set_team_member', [cid, m.agent, true]); }));
      row.appendChild(acts);
      lines.push(row);
    });
    if (model.leader === null) lines.push(SpeS.el('p', 'muted', 'Lider yokken yeni alt iş açılamaz. Bir ajanı lider yap.'));
    var link = SpeS.button('Ekip ve model ayarları', null, 'link'); link.dataset.go = 'team';
    lines.push(link);
    SpeS.panel.open('Ekip', lines);
  }
  // Lideri ya da çalışan/yazan bir ajanı ayırmak onay ister (sohbet rozeti ve Ayarlar › Ekip ortak kullanır).
  SpeS.leaveMember = function (m, go) {
    if (!m.leader && !m.busy) { go(); return; }
    SpeS.confirm(m.leader ? 'Lider ekipten ayrılsın mı?' : m.name + ' görevini bırakıp ayrılsın mı?', [
      m.leader ? SpeS.field('Lider değişecek', 'Yeni lider seçilene dek yeni alt iş açılamaz.') : null,
      SpeS.field(m.current ? m.current.title : m.name, m.writing ? 'Şu anda dosya yazıyor. Tur güvenle kapanınca ayrılır.' : 'Bu alt iş yeni sorumlu bekleyecek.')],
      m.writing ? 'Yazım bitince ayır' : 'Ayır', go);
  };
  function leave(m) {
    var cid = conv().id;
    SpeS.leaveMember(m, function () { teamWrite('chat_set_team_member', [cid, m.agent, false]); });
  }
  function teamWrite(name, args) {
    SpeS.panel.close();
    return SpeS.call(name, args, { write: true, reread: readAll }).then(function (r) {
      if (!r.ok) SpeS.toast(r.error);
      else if (r.data && r.data.membership === 'deferred') SpeS.toast('Yazma turu güvenle bitince ayrılacak.');
      return readAll();
    });
  }
  function openAlerts() {
    var items = SpeS.pendingItems(status(), st.natural, conv().id);
    var menu = SpeS.el('div', 'menu');
    items.forEach(function (it) {
      var b = SpeS.button(it.text, function () {
        SpeS.panel.close();
        if (it.go) SpeS.route(it.go);
        else if (it.cid) openConversation(it.cid);
      });
      b.appendChild(SpeS.el('small', '', it.go ? 'Ayarlar' : 'Aç'));
      menu.appendChild(b);
    });
    SpeS.panel.open('Bekleyenler', items.length ? [menu] : ['Bekleyen bir şey yok.']);
  }

  // ---- mesajlar ----
  function trackScroll() {
    var t = $('#thread'), top = t.scrollTop;
    st.follow = SpeS.followBottom(st.follow !== false, st.lastTop || 0, top, t.scrollHeight - top - t.clientHeight);
    st.lastTop = top;
  }
  function toBottom() { var t = $('#thread'); t.scrollTop = t.scrollHeight; st.lastTop = t.scrollTop; st.follow = true; }
  function stepList(steps) {
    var ul = SpeS.el('ul', 'did');
    steps.forEach(function (s) {
      var li = SpeS.el('li', '', s.text);
      if (s.at) li.appendChild(SpeS.el('small', '', new Date(s.at * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })));
      ul.appendChild(li);
    });
    return ul;
  }
  // Yalnız canlı bölüm yenilenir; sohbet yeniden çizilmez (kaydırma ve seçim bozulmaz).
  function renderLive() {
    document.querySelectorAll('#messages .live').forEach(function (slot) {
      var entry = null, live = st.live || {};
      Object.keys(live).forEach(function (a) { if (String(live[a].message_id) === slot.dataset.id) entry = live[a]; });
      var v = SpeS.liveView(entry, Number(slot.dataset.at), Date.now() / 1000);
      SpeS.clear(slot);
      var early = v.done.length - LIVE_SHOWN;
      if (early > 0) slot.appendChild(SpeS.el('p', 'muted', early + ' önceki adım'));
      if (v.done.length) slot.appendChild(stepList(v.done.slice(-LIVE_SHOWN)));
      var line = SpeS.el('div', 'doing');
      line.appendChild(SpeS.el('i')); line.appendChild(SpeS.el('span', '', v.now)); line.appendChild(SpeS.el('small', '', 'toplam ' + v.time));
      slot.appendChild(line);
    });
  }
  // Alt satır: yukarı kaydırılmışken de kimin ne yaptığı görünsün.
  SpeS.liveNote = function (live) {
    return Object.keys(live || {}).filter(function (a) { return live[a].status === 'running'; }).map(function (a) {
      return SpeS.agentName(a) + ': ' + SpeS.liveView(live[a], 0, 0).now;
    }).join(' · ');
  };
  function renderMessages() {
    var box = $('#messages'), thread = $('#thread');
    trackScroll();
    var msgs = (SpeS.messagesFor(st.messages, st.messagesCid, conv()) || []).filter(function (m) { return m && m.id; });
    if (!msgs.length) { st.drawn = ''; SpeS.clear(box).appendChild(emptyState()); return; }
    var shown = msgs.slice(-MAX_SHOWN), lastId = shown.length ? shown[shown.length - 1].id : '';
    // Değişmeyen sohbet yeniden çizilmez: kaydırma, metin seçimi ve açık katlar bozulmaz.
    var key = JSON.stringify([conv().id, here(), shown]);
    if (key === st.drawn) { renderLive(); if (st.pinned || st.follow) toBottom(); st.pinned = false; return; }
    st.drawn = key;
    var open = {}, keep = thread.scrollTop;
    box.querySelectorAll('details[open]').forEach(function (d) { open[d.dataset.key] = 1; });
    SpeS.clear(box);
    shown.forEach(function (m) {
      var v = SpeS.messageView(m), meta = m.metadata || {};
      var mstatus = m.status || meta.status || '';
      if (v.kind === 'user') { box.appendChild(SpeS.el('div', 'me', v.text)); return; }
      if (v.kind === 'internal') {
        var fold = SpeS.el('details', 'fold'); fold.dataset.key = v.id; fold.open = !!open[v.id];
        fold.appendChild(SpeS.el('summary', '', v.summary));
        fold.appendChild(SpeS.el('pre', '', v.text));
        box.appendChild(fold);
        return;
      }
      var reply = SpeS.el('div', 'reply' + (v.kind === 'err' ? ' err' : ''));
      var who = SpeS.el('div', 'who'); who.appendChild(SpeS.el('i')); who.appendChild(document.createTextNode(v.name));
      reply.appendChild(who);
      var busy = mstatus === 'running' || mstatus === 'starting';
      if (v.text !== '…') reply.appendChild(SpeS.el('div', 'body', v.text || 'Yanıt yok.'));
      if (busy) {
        var slot = SpeS.el('div', 'live'); slot.dataset.id = v.id; slot.dataset.at = m.created_at || m.timestamp || 0;
        reply.appendChild(slot);
      } else if (Array.isArray(meta.steps) && meta.steps.length) {
        var did = SpeS.el('details', 'fold'), dk = v.id + ':steps'; did.dataset.key = dk; did.open = !!open[dk];
        did.appendChild(SpeS.el('summary', '', meta.steps.length + ' adımda yaptı'));
        did.appendChild(stepList(meta.steps));
        reply.appendChild(did);
      }
      if (v.detail) {
        var tech = SpeS.el('details', 'fold'); tech.dataset.key = v.id; tech.open = !!open[v.id];
        tech.appendChild(SpeS.el('summary', '', 'Teknik ayrıntı'));
        tech.appendChild(SpeS.el('pre', '', v.detail));
        reply.appendChild(tech);
      }
      var acts = SpeS.el('div', 'actions');
      // Host devam taslağını yalnız kesilmiş (interrupted) yanıt için verir; başarısız istek yeniden yazılır.
      var again = v.kind === 'err' ? SpeS.requestBefore(msgs, m.id) : '';
      if (again) acts.appendChild(SpeS.button('Yeniden dene', function () { $('#draft').value = again; $('#draft').focus(); }));
      if (mstatus === 'interrupted') acts.appendChild(SpeS.button('Devam taslağı hazırla', function () { prepareResume(v.id); }));
      // Kesilen son yanıt: aynı turu sürdür (chat_continue).
      // Başka konuşmada iş sürerken resume() bir şey yapmaz; düğme de çıkmaz.
      if (m.id === lastId && !st.active && (mstatus === 'cancelled' || mstatus === 'interrupted')) acts.appendChild(SpeS.button('Devam et', resume, 'accent'));
      (SpeS.alertActions ? SpeS.alertActions(meta.security_alert) : []).forEach(function (a) {
        acts.appendChild(SpeS.button(a[1], function () {
          SpeS.confirm(a[1] + '?', [SpeS.field('Uyarı', meta.security_alert.title || meta.security_alert.summary || meta.security_alert.id)], a[1], function () {
            SpeS.call('security_act', [String(meta.security_alert.id), a[0]], { write: true }).then(function (r) {
              SpeS.toast(r.ok ? 'İşlem uygulandı.' : r.error); return readAll();
            });
          });
        }, a[0] === 'ignore' || a[0] === 'undo' ? '' : 'risk'));
      });
      if (meta.skill_override && meta.skill_override.id) acts.appendChild(SpeS.button('Yine de kur', function () {
        SpeS.call('skill_override', [conv().id || '', String(meta.skill_override.id)], { write: true }).then(function (r) {
          SpeS.toast(r.ok ? 'Beceri kuruluyor.' : r.error);
        });
      }));
      if (acts.firstChild) reply.appendChild(acts);
      box.appendChild(reply);
    });
    renderLive();
    if (st.follow || st.pinned) toBottom(); else { thread.scrollTop = keep; st.lastTop = thread.scrollTop; }
    st.pinned = false;
  }
  function emptyState() {
    var work = space() === 'work', wrap = SpeS.el('div', 'empty');
    wrap.appendChild(svgMark(88));
    wrap.appendChild(SpeS.el('h2', '', work ? 'Ekibe ne yaptıralım?' : 'Ne konuşalım?'));
    wrap.appendChild(SpeS.el('p', '', work ? 'İşi bir cümleyle yaz. Dosya yazan işlerde önce onayın alınır.'
      : 'Burada yalnız konuşulur; dosya işlemi başlamaz. Bir işi ekibe vermek için soldan İş alanına geç.'));
    var sugg = SpeS.el('div', 'actions');
    (work ? ['Projeyi incele ve kısaca özetle', 'Testleri çalıştır ve sonucu söyle', 'Yeni bir özellik ekle: ']
          : ['Bir fikri konuşalım', 'Bu projede neler var?', 'Bugün ne üzerinde çalışalım?']).forEach(function (s) {
      sugg.appendChild(SpeS.button(s, function () { $('#draft').value = s; st.draftText = s; $('#draft').focus(); }));
    });
    wrap.appendChild(sugg);
    var agents = status().agents || {};
    if (agents.codex && agents.antigravity && !agents.codex.ready && !agents.antigravity.ready) {
      var link = SpeS.button('Ajanlar bağlı görünmüyor · Bağlantılar', null, 'link'); link.dataset.go = 'accounts';
      wrap.appendChild(link);
    }
    return wrap;
  }

  // ---- iş ve izin kartları ----
  function renderDocks() {
    var docks = SpeS.clear($('#docks'));
    var model = SpeS.treeModel(status(), st.jobs), job = model.job;
    if (job) docks.appendChild(jobCard(model));
    var view = SpeS.approvalView(st.natural && st.natural.pending, Date.now() / 1000, st.natural && st.natural.job);
    if (view && view.conversationId === conv().id) docks.appendChild(approvalCard(view));
  }
  function jobCard(model) {
    var job = model.job, card = SpeS.el('section', 'card');
    var head = SpeS.el('div', 'card-head');
    var toggle = SpeS.button(st.collapsed ? '▸' : '▾', function () { st.collapsed = !st.collapsed; renderDocks(); });
    toggle.setAttribute('aria-label', st.collapsed ? 'İş adımlarını göster' : 'İş adımlarını gizle');
    head.appendChild(toggle);
    head.appendChild(SpeS.el('span', 'grow', SpeS.jobTitle(job.goal) || 'İş'));
    var tone = job.status === 'running' ? 'warn' : job.status === 'done' ? 'ok' : job.status === 'failed' ? 'no' : 'muted';
    head.appendChild(SpeS.el('span', 'tag ' + tone, JOB_LABEL[job.status] || job.status));
    if (model.counts.total) head.appendChild(SpeS.el('small', '', model.counts.verified + ' / ' + model.counts.total + ' doğrulandı'));
    card.appendChild(head);
    if (!st.collapsed) {
      var ul = SpeS.el('ul', 'steps');
      model.tasks.slice(0, 12).forEach(function (t) {
        var li = SpeS.el('li', t.depth ? 'child' : '');
        li.appendChild(SpeS.el('span', t.tone === 'yes' ? 'ok' : t.tone === 'no' ? 'no' : t.tone === 'warn' ? 'warn' : 'muted',
          t.verified ? '✓' : t.status === 'running' ? '●' : t.status === 'failed' ? '✕' : t.status === 'needs_user' ? '!' : '○'));
        var title = SpeS.el('span', 't', t.title); title.title = t.proof;
        li.appendChild(title);
        li.appendChild(SpeS.el('small', '', (t.unassigned ? 'Atanmadı' : (t.writer || t.owner) ? SpeS.agentName(t.writer || t.owner) + ' · ' : '') + t.label));
        ul.appendChild(li);
      });
      card.appendChild(ul);
      var blocked = SpeS.blockedView(job);
      if (blocked) card.appendChild(blockedBox(job, blocked));
      var acts = SpeS.el('div', 'actions');
      (SpeS.jobActions ? SpeS.jobActions(job) : []).forEach(function (a) {
        if (a === 'open_folder' || a === 'retry' || a === 'other_way' || a === 'skip_step') return;
        var label = { pause: 'Duraklat', resume: 'Sürdür', stop: 'İşi durdur' }[a];
        acts.appendChild(SpeS.button(label, function () { jobControl(job, a); }, a === 'stop' ? 'risk' : ''));
      });
      var ledger = SpeS.button('İş defteri', null, 'link'); ledger.dataset.go = 'jobs';
      acts.appendChild(ledger);
      card.appendChild(acts);
    }
    return card;
  }
  function blockedBox(job, view) {
    // Kart her yoklamada yeniden çizilir; kayma yalnız durma ilk göründüğünde oynar (hızlı, gösterişsiz).
    var key = String(job.id) + ':' + view.key;
    var box = SpeS.el('div', key === st.blockedSeen ? 'blocked' : 'blocked enter');
    st.blockedSeen = key;
    box.setAttribute('role', 'alert');
    box.appendChild(SpeS.el('strong', '', view.title + (view.step ? ': ' + view.step : '')));
    box.appendChild(SpeS.el('p', '', 'Neden: ' + view.reason));
    if (view.hint) box.appendChild(SpeS.el('p', 'muted', 'Önerim: ' + view.hint));
    box.appendChild(SpeS.el('p', 'muted', view.note));
    if (view.detail) {
      var more = SpeS.el('details');
      more.appendChild(SpeS.el('summary', '', 'Ayrıntı'));
      more.appendChild(SpeS.el('pre', 'muted', view.detail));
      box.appendChild(more);
    }
    var acts = SpeS.el('div', 'actions');
    view.choices.forEach(function (c) {
      var b = SpeS.button(c.label, function () {
        Array.prototype.forEach.call(acts.querySelectorAll('button'), function (x) { x.disabled = true; });
        jobControl(job, c.action);
      }, c.primary ? 'accent' : '');
      acts.appendChild(b);
    });
    box.appendChild(acts);
    return box;
  }
  function jobControl(job, action) {
    var go = function () {
      SpeS.call('job_control', [job.id, action], { write: true, reread: readAll }).then(function (r) {
        if (!r.ok) SpeS.toast(r.error); return readAll();
      });
    };
    if (action === 'stop') SpeS.confirm('İş durdurulsun mu?', [SpeS.field(SpeS.jobTitle(job.goal) || job.id, 'Kalıcı olarak durur; biten adımların kanıtı kalır.')], 'İşi durdur', go);
    else go();
  }
  function approvalCard(view) {
    var card = SpeS.el('section', 'card'), head = SpeS.el('div', 'card-head');
    head.appendChild(SpeS.el('span', 'grow', view.expired ? 'İzin süresi doldu' : view.kind === 'elevation' ? 'Windows yönetici onayı' : 'Uygulama izni'));
    head.appendChild(SpeS.el('span', 'tag warn', view.expired ? 'Yeniden hazırla' : 'Kararın bekleniyor'));
    card.appendChild(head);
    card.appendChild(SpeS.el('div', 'meta', [view.reason, view.targets.length ? 'Kapsam: ' + view.targets.join(', ') : '',
      view.expiresAt ? 'Süre: ' + new Date(view.expiresAt * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }) + "'e kadar" : '']
      .filter(Boolean).join(' · ')));
    if (view.cleanupPending) card.appendChild(SpeS.el('div', 'meta', 'Önceki ajan turu kapatılıyor; onay sonra açılır.'));
    var acts = SpeS.el('div', 'actions');
    if (view.canRefresh) {
      acts.appendChild(SpeS.button('Yeniden hazırla', function () {
        SpeS.call('natural_refresh_permission', [view.id, view.conversationId, true], { write: true }).then(function (r) {
          if (!r.ok) SpeS.toast(r.error); return readAll();
        });
      }, 'accent'));
    } else {
      var yes = SpeS.button(view.kind === 'elevation' ? 'Windows onayını aç' : 'Bir kez izin ver', function () { decide(view, true); }, 'accent');
      yes.disabled = !view.canApprove;
      acts.appendChild(yes);
      acts.appendChild(SpeS.button('Reddet', function () { decide(view, false); }));
    }
    card.appendChild(acts);
    return card;
  }
  function decide(view, accept) {
    var call = accept ? SpeS.call('natural_approve', [view.id, true], { write: true, reread: readAll })
                      : SpeS.call('natural_deny', [view.id], { write: true, reread: readAll });
    call.then(function (r) { SpeS.toast(r.ok ? (accept ? 'Bir kez izin verildi.' : 'İstek reddedildi.') : r.error); return readAll(); });
  }

  // ---- yazma kutusu ----
  function renderComposer() {
    var c = conv(), work = space() === 'work';
    var rec = $('#recipient');
    if (!rec.options.length) RECIPIENTS.forEach(function (r) { var o = SpeS.el('option', '', r[1]); o.value = r[0]; rec.appendChild(o); });
    rec.value = c.agent && RECIPIENTS.some(function (r) { return r[0] === c.agent; }) ? c.agent : 'collaboration';
    rec.closest('.chip').hidden = !!c.free;
    var perm = $('#perm');
    if (!perm.options.length) LEVELS.forEach(function (l) { var o = SpeS.el('option', '', l[1]); o.value = l[0]; perm.appendChild(o); });
    // Seçim konuşmada saklanır (chat_set_permission); kayıtlı seçim yoksa Proje. Gönderim yine ayrı onay ister.
    perm.value = permissionOf(c);
    $('#permChip').hidden = !work || !!c.free;
    $('#attach').hidden = !!c.free;
    $('#draft').placeholder = c.free ? 'Ücretsiz kanala yaz…' : work ? 'Ekibe bir iş ver…' : 'Ekiple sohbet et…';
    renderFiles();
  }
  function permissionOf(c) {
    var level = c && c.permission_level;
    return LEVELS.some(function (l) { return l[0] === level; }) ? level : 'project';
  }
  function savePermission(c, level) {
    if (!c || !c.id) return Promise.resolve();
    c.permission_level = level;  // yoklama yanıtı gelmeden seçici geri dönmesin
    return SpeS.call('chat_set_permission', [c.id, level], { write: true }).then(function (r) {
      if (!r.ok) { notice(r.error, true); return readAll(); }
    });
  }
  function renderFiles() {
    var box = SpeS.clear($('#files'));
    st.staged.forEach(function (item) {
      var chip = SpeS.el('span', 'file', item.name);
      var x = SpeS.button('×', function () {
        SpeS.call('chat_attach_remove', [conv().id, item.id], { write: true }).then(function (r) {
          if (r.ok && r.data && Array.isArray(r.data.items)) st.staged = r.data.items; else if (!r.ok) notice(r.error, true);
          renderFiles();
        });
      });
      x.setAttribute('aria-label', item.name + ' ekini kaldır');
      chip.appendChild(x);
      box.appendChild(chip);
    });
  }
  function send() {
    var input = $('#draft'), text = input.value.trim(), c = conv();
    var owned = (st.jobs || []).some(function (j) { return j && j.chat_owned && (!j.conversation_id || j.conversation_id === c.id); });
    if (SpeS.stopIntent(text, { active: st.active, busy: st.busy, jobOwnsChat: owned }) === 'stop') {
      // Yolda olan gönderim başlattığı turu da durdurur (Dur, Enter'a basılırken iş henüz başlamamış olabilir).
      if (st.busy) st.stopAfterSend = true;
      input.value = ''; SpeS.stopAll(); return;
    }
    if (!text && st.staged.length) text = 'Eklediğim dosyaları inceleyin.';
    if (!text || st.busy || !c.id) return;
    if (st.active && !here()) { SpeS.toast('“' + turnTitle() + '” hâlâ çalışıyor. Mesajın kutuda duruyor; iş bitince gönder ya da önce Durdur’a bas.'); return; }
    var work = space() === 'work' && !c.free;
    var id = st.draft.idFor(text);
    var done = function (r) {
      st.busy = false; $('#send').disabled = false;
      var stopNow = st.stopAfterSend; st.stopAfterSend = false;
      if (stopNow && r.ok) SpeS.stopAll({ silent: true });
      if (!r.ok) { notice(r.error, true); return; }
      st.draft.sent();
      if (input.value.trim() === text) input.value = '';
      st.staged = []; renderFiles();
      var out = r.outcome || {};
      if (out.screen) { SpeS.toast(out.text); SpeS.route(out.screen); return; }
      notice(out.text && !out.send ? out.text : r.duplicate ? 'Bu mesaj zaten iletilmişti.' : '');
      st.pinned = true; st.active = true; st.turnCid = c.id; renderBar();
      pollOnce();
    };
    var run = function () {
      st.busy = true; $('#send').disabled = true; notice('');
      if (work) {
        // İş alanı: host yönlendirmesi ve seçili izin (js_start).
        SpeS.startWork({ text: text, level: $('#perm').value, projectId: (SpeS.currentProject() || {}).id || '',
                         models: c.models || {}, conversationId: c.id, requestId: id }).then(done);
      } else {
        SpeS.call('chat_send', [text, $('#recipient').value, c.id, false, false, 'read-only', null, id],
                  { write: true, reread: readAll }).then(done);
      }
    };
    if (work) {
      var plan = SpeS.startPlan($('#perm').value);
      if (plan.write && !SpeS.currentProject()) { notice('Dosya yazan bir iş için önce bir proje seç (Ayarlar › Projeler).', true); return; }
      if (plan.confirm) { SpeS.confirm('Yetki onayı', [plan.confirm], 'Yetki ver ve gönder', run); return; }
    }
    run();
  }
  function prepareResume(messageId) {
    SpeS.call('chat_prepare_resume', [conv().id, messageId]).then(function (r) {
      if (!r.ok || !r.data) { notice(r.error || 'Taslak hazırlanamadı', true); return; }
      if (r.data.warning) SpeS.toast(r.data.warning);
      openWorkDraft(String(r.data.draft || ''));
    });
  }
  // Yarım kalan yanıttan yeni iş taslağı: gönderilmez, İş alanında salt okuma iznindeki kutuya yazılır.
  function openWorkDraft(text) {
    var project = SpeS.currentProject();
    SpeS.call('chat_new', ['Devam taslağı', 'collaboration', project ? project.id : '', 'work'], { write: true }).then(function (r) {
      if (!r.ok) { notice(r.error, true); return; }
      st.messages = null;
      return readAll().then(function () {
        $('#draft').value = text; $('#perm').value = 'read-only'; savePermission(conv(), 'read-only'); $('#draft').focus();
      });
    });
  }
  function addFiles(files) {
    var cid = conv().id;
    Array.prototype.slice.call(files, 0, 20).forEach(function (file) {
      if (file.size > 25 * 1024 * 1024) { notice(file.name + ' 25 MB’tan büyük; ataç düğmesini kullan.', true); return; }
      var reader = new FileReader();
      reader.onload = function () {
        var data = String(reader.result || '').split(',')[1] || '';
        SpeS.call('chat_attach_data', [cid, file.name, data], { write: true, timeoutMs: 120000 }).then(function (r) {
          if (r.ok && r.data && Array.isArray(r.data.items)) st.staged = r.data.items; else if (!r.ok) notice(r.error, true);
          renderFiles();
        });
      };
      reader.readAsDataURL(file);
    });
  }
  function pickFiles() {
    var cid = conv().id;
    if (!cid) return;
    // Seçim penceresi açık kaldığı sürece ve büyük dosyalar kopyalanırken beklenir.
    SpeS.call('chat_attach_pick', [cid], { write: true, timeoutMs: 1800000 }).then(function (r) {
      if (r.ok && r.data && Array.isArray(r.data.items)) { st.staged = r.data.items; renderFiles(); return; }
      if (!r.ok) notice(r.error, true);
      loadAttachments();  // bir dosya reddedilse de eklenenler görünür
    });
  }
  function loadAttachments() {
    var c = conv();
    if (!c.id || c.free) { st.staged = []; renderFiles(); return; }
    SpeS.call('chat_attach_list', [c.id]).then(function (r) {
      st.staged = r.ok && r.data && Array.isArray(r.data.items) ? r.data.items : [];
      renderFiles();
    });
  }

  // ---- konuşma eylemleri ----
  function openConversation(id) {
    SpeS.route('chat');
    if (id === conv().id) return;
    SpeS.call('chat_select', [id], { write: true, reread: readAll }).then(function (r) {
      if (!r.ok) notice(r.error, true);
      st.messages = null; st.pinned = true;
      // Ücretsiz tur seçili konuşmaya göre yoklanır: geri dönünce yoklama yeniden başlar.
      return readAll().then(loadAttachments).then(pollOnce);
    });
  }
  function openSpace(target) {
    if (target === space()) { SpeS.route('chat'); return; }
    SpeS.route('chat');
    SpeS.call('chat_open_space', [target], { write: true, reread: readAll }).then(function (r) {
      if (!r.ok) notice('Alan değiştirilemedi: ' + r.error, true);
      st.messages = null; st.pinned = true;
      // Ücretsiz tur seçili konuşmaya göre yoklanır: geri dönünce yoklama yeniden başlar.
      return readAll().then(loadAttachments).then(pollOnce);
    });
  }
  function newConversation() {
    var work = space() === 'work', project = SpeS.currentProject();
    SpeS.route('chat');
    SpeS.call('chat_new', [work ? 'Yeni iş' : 'Yeni sohbet', 'collaboration', work && project ? project.id : '', space()],
              { write: true, reread: readAll }).then(function (r) {
      if (!r.ok) notice(r.error, true);
      st.messages = null; st.staged = [];
      return readAll().then(function () { $('#draft').focus(); });
    });
  }
  function deleteConversation(c) {
    SpeS.confirm('Konuşma silinsin mi?', [SpeS.field(c.title || 'Sohbet', 'Mesajları kalıcı olarak silinir. Proje dosyalarına dokunulmaz.')], 'Sil', function () {
      SpeS.call('chat_delete', [c.id, true], { write: true, reread: readAll }).then(function (r) {
        SpeS.toast(r.ok ? 'Konuşma silindi.' : r.error); st.messages = null; return readAll();
      });
    });
  }
  function purgeSpace() {
    var target = space(), ids = list().filter(function (x) { return (x.space || 'chat') === target; }).map(function (x) { return x.id; });
    if (!ids.length) return;
    SpeS.confirm(target === 'work' ? 'Bütün işler silinsin mi?' : 'Bütün sohbetler silinsin mi?',
      [SpeS.field(ids.length + ' konuşma', 'Mesajlar kalıcı olarak silinir. Proje dosyalarına dokunulmaz.')], 'Hepsini sil', function () {
        SpeS.call('chat_delete_space', [target, ids, true], { write: true, reread: readAll }).then(function (r) {
          SpeS.toast(r.ok ? 'Alan temizlendi.' : r.error); st.messages = null; return readAll();
        });
      });
  }
  function resume() {
    var cid = conv().id;
    if (!cid || st.active) return;
    SpeS.call('chat_continue', [cid], { write: true, reread: readAll }).then(function (r) {
      if (!r.ok) { notice(r.error, true); return; }
      st.active = true; st.turnCid = cid; renderBar(); pollOnce();
    });
  }

  // ---- yanıt yoklama ----
  function stopPolling() { clearInterval(st.poll); st.poll = 0; }
  function pollOnce() {
    return SpeS.call('chat_poll', []).then(function (r) {
      if (!r.ok || !r.data) return;
      var d = r.data;
      var was = st.active ? st.turnCid : '';
      st.live = d.active ? d.agent_progress || {} : {};
      st.turnCid = d.active ? d.conversation_id || '' : '';
      if (d.conversation_id && d.conversation_id === conv().id && Array.isArray(d.messages) && d.messages.length) {
        st.messages = d.messages; st.messagesCid = d.conversation_id; renderMessages();
      }
      st.active = !!d.active;
      if (was !== (st.active ? st.turnCid : '')) renderSide();
      st.receipt = d.stop_receipt || null;
      var meta = d.metadata || {};
      st.progress = d.queued_instructions ? d.queued_instructions + ' ek talimat sırada…'
        : meta.progress_step || (Array.isArray(meta.progress) && meta.progress.length ? meta.progress[meta.progress.length - 1] : '');
      var cleanup = st.receipt && (st.receipt.status === 'pending' || st.receipt.status === 'failed');
      if (cleanup) notice(st.receipt.status === 'failed' ? 'Durma doğrulanamadı; Durdur’a yeniden bas.' : 'Durdurma doğrulanıyor…', st.receipt.status === 'failed');
      else if (here()) notice(SpeS.liveNote(st.live) || st.progress || 'Ekip yanıtlıyor…');
      else if (st.active) notice('“' + turnTitle() + '” arkada çalışıyor.');
      renderBar();
      if (st.active || cleanup) { if (!st.poll) st.poll = setInterval(pollOnce, 500); }
      else if (st.poll) { stopPolling(); st.messages = null; notice(''); readAll(); }
    });
  }

  // ---- işin şu anki görüntüsü: son istekten beri projede değişenler ----
  function readShot() {
    var cid = conv().id, msgs = conv().messages || [];
    if (!cid || space() !== 'work' || conv().free) { drawShot(null); return Promise.resolve(); }
    var key = cid + ':' + ((msgs[msgs.length - 1] || {}).id || '') + ':' + here();
    if (!SpeS.shotDue(st.shotBusy, st.shotKey, key, here())) return Promise.resolve();
    st.shotBusy = true; st.shotKey = key;
    var free = function () { st.shotBusy = false; };
    return SpeS.call('panel_live', [cid]).then(function (r) {
      if (cid !== conv().id) return;
      var d = r.ok ? r.data || {} : {}, img = (d.images || [])[0];
      if (!d.count) { drawShot(null); return; }
      var key = img ? cid + img.path + img.at : '';
      if (!img || (st.shot && st.shot.key === key)) { drawShot(d, img ? st.shot : null); return; }
      return SpeS.call('panel_read', [cid, 'live', img.path]).then(function (f) {
        if (cid !== conv().id) return;
        var src = f.ok ? SpeS.safeImage(f.data) : null;
        st.shot = src ? { key: key, src: src, path: img.path, at: img.at } : null;
        drawShot(d, st.shot);
      });
    }).then(free, free);
  }
  function drawShot(d, shot) {
    var box = $('#shot'), sign = d ? JSON.stringify([d.count, d.files, shot && shot.key, here()]) : '';
    if (!box || sign === st.shotSign) return;
    st.shotSign = sign; trackScroll();
    SpeS.clear(box); box.hidden = !d;
    if (d) {
      var head = SpeS.el('div', 'shot-head');
      head.appendChild(SpeS.el('strong', '', here() ? 'Şu anki durum' : 'Son durum'));
      head.appendChild(SpeS.el('small', '', d.count + ' dosya değişti'));
      var go = SpeS.button('Dosyalar', null, 'link'); go.dataset.go = 'preview'; head.appendChild(go);
      box.appendChild(head);
      if (shot) {
        var img = SpeS.el('img'); img.alt = 'Projenin son görüntüsü: ' + shot.path; img.src = shot.src;
        img.addEventListener('load', function () { if (st.follow) toBottom(); });
        var open = SpeS.button('', function () {
          var big = SpeS.el('img', 'shot-big'); big.alt = img.alt; big.src = shot.src; SpeS.panel.open(shot.path, [big], { center: true });
        }, 'shot-img');
        open.setAttribute('aria-label', 'Görüntüyü büyüt'); open.appendChild(img); box.appendChild(open);
        box.appendChild(SpeS.el('small', '', shot.path + ' · ' + new Date(shot.at * 1000).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })));
      } else box.appendChild(SpeS.el('small', '', (d.files || []).join(' · ')));
    }
    if (st.follow) toBottom();
  }
  function renderAll() {
    if (SpeS.state.screen !== 'chat') { renderBar(); return; }
    readShot();
    renderSide(); renderBar(); renderMessages(); renderDocks(); renderComposer();
  }

  // ---- bağlama ----
  SpeS.on('boot', function () {
    $('#newBtn').addEventListener('click', newConversation);
    document.querySelectorAll('#space button').forEach(function (b) { b.addEventListener('click', function () { openSpace(b.dataset.space); }); });
    $('#send').addEventListener('click', send);
    $('#attach').addEventListener('click', pickFiles);
    $('#teamPill').addEventListener('click', openTeam);
    $('#alerts').addEventListener('click', openAlerts);
    $('#recipient').addEventListener('change', function () {
      var c = conv(); if (!c.id) return;
      SpeS.call('chat_set_agent', [c.id, $('#recipient').value], { write: true, reread: readAll }).then(function (r) { if (!r.ok) notice(r.error, true); });
    });
    $('#perm').addEventListener('change', function () { savePermission(conv(), $('#perm').value); });
    $('#thread').addEventListener('scroll', trackScroll, { passive: true });
    var draft = $('#draft');
    draft.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } });
    draft.addEventListener('input', function () { draft.style.height = 'auto'; draft.style.height = Math.min(draft.scrollHeight, window.innerHeight * 0.3) + 'px'; });
    draft.addEventListener('paste', function (e) {
      var files = e.clipboardData && e.clipboardData.files;
      if (files && files.length && !conv().free) { e.preventDefault(); addFiles(files); }
    });
    draft.addEventListener('dragover', function (e) { e.preventDefault(); });
    draft.addEventListener('drop', function (e) {
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length && !conv().free) { e.preventDefault(); addFiles(e.dataTransfer.files); }
    });
  });
  SpeS.on('conversation.open', openConversation);
  SpeS.on('chat.shown', function () {
    st.pinned = true;
    if (!st.timer) st.timer = setInterval(function () { if (document.hidden) return; if (!here()) readAll(); else readShot(); }, 4000);
  });
  SpeS.on('chat.hidden', function () { clearInterval(st.timer); st.timer = 0; });
  SpeS.on('status', function () { if (SpeS.state.screen === 'chat') renderAll(); });
  // Durdur yolunda okuma yok; Durdur bitince core yenilemesi yanıt durumunu okur.
  SpeS.resumeTurn = resume;
  SpeS.register('chat', {
    refresh: function () { return readAll().then(function () { loadAttachments(); return pollOnce(); }); },
    leave: function () { stopPolling(); }
  });
})();
"""
