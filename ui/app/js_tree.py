"""İş ağacı: ortak SpeS merkezi, üç ajan kartı, alt işler ve ekip eylemleri.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (demo.js davranışı, CONTRACT.md
durum eşlemesi). Örnek veriler yerine host verisi: ``chat_status`` (ekip, lider, sürüm)
ve ``job_list`` (görevler, teslimler, ayrılma durumu). Yeşil "Doğrulandı" yalnız SpeS'in
kendi testiyle; ajan raporu ve denetçi kabulü tek başına sayacı artırmaz.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  // Kart sırası tasarımdaki renklerle eşleşir: 0 Fides, 1 Eos, 2 Fatum.
  var AGENTS = ['codex', 'antigravity', 'claude'];
  var NAMES = { codex: 'Fides', antigravity: 'Eos', claude: 'Fatum' };
  var PROVIDERS = { codex: 'OpenAI · Codex', antigravity: 'Google · Antigravity', claude: 'Anthropic · Claude' };
  var TEAM_ORDER = ['claude', 'codex', 'antigravity'];  // core.conversation_store.TEAM_AGENTS
  var TASK_LABEL = { pending: 'Bekliyor', running: 'Çalışıyor', needs_user: 'Karar gerekiyor', paused: 'Duraklatıldı',
                     skipped: 'Atlandı', expired: 'Süresi doldu', stopped: 'Durdu', failed: 'Hata' };
  var PERMISSION = { 'read-only': 'Salt okuma', project: 'Proje', full: 'Tam yetki' };
  var OPEN = { pending: 1, running: 1 };
  SpeS.agentName = function (agent) { return NAMES[agent] || String(agent || 'Bilinmiyor'); };

  // ---- görünüm modeli (saf; Node'da sınanır) ----
  function leaderOf(conv) {
    var passive = conv.team_passive || [];
    if (!Object.prototype.hasOwnProperty.call(conv, 'team_lead')) return TEAM_ORDER[0];
    var lead = conv.team_lead;
    return TEAM_ORDER.indexOf(lead) !== -1 && passive.indexOf(lead) === -1 ? lead : null;
  }
  function pickJob(jobs, cid) {
    var mine = (jobs || []).filter(function (j) { return j && j.conversation_id === cid; });
    var live = mine.filter(function (j) { return ['running', 'paused', 'needs_user'].indexOf(j.status) !== -1; });
    return live[0] || mine[0] || null;
  }
  function treeOrder(milestones) {
    var byId = Object.create(null), kids = Object.create(null), out = [], seen = Object.create(null);
    milestones.forEach(function (m) { byId[m.id] = m; });
    var roots = [];
    milestones.forEach(function (m) {
      if (m.parent && byId[m.parent] && m.parent !== m.id) (kids[m.parent] = kids[m.parent] || []).push(m);
      else roots.push({ m: m, orphan: !!m.parent });
    });
    function walk(m, depth, orphan) {
      if (seen[m.id]) return;  // döngü: ikinci kez çizilmez
      seen[m.id] = true;
      out.push({ m: m, depth: depth, orphan: orphan });
      (kids[m.id] || []).forEach(function (k) { walk(k, depth + 1, false); });
    }
    roots.forEach(function (r) { walk(r.m, 0, r.orphan); });
    // Döngüdeki görevler köke ulaşmaz: kararsız olarak sona eklenir, ağaç uydurulmaz.
    milestones.forEach(function (m) { if (!seen[m.id]) { seen[m.id] = true; out.push({ m: m, depth: 0, orphan: true }); } });
    return out;
  }
  function firstLine(text) { return String(text || '').split('\n')[0].slice(0, 160); }
  function taskView(entry, job) {
    var m = entry.m, detached = job.detached || [];
    var view = { id: m.id, title: m.title || m.id, parent: m.parent || null, depth: entry.depth, orphan: entry.orphan,
                 status: m.status, owner: m.owner || null, writer: m.writer || null, permission: m.permission || 'read-only',
                 attempts: m.attempts || 0, commit: m.commit || '', source_head: m.source_head || '',
                 reviewer: m.reviewer || null, evidence: m.evidence || null, acceptance: m.acceptance || '',
                 last_failure: m.last_failure || '', verified: false, unassigned: false };
    var responsible = view.owner || view.writer;
    if (m.status === 'done') {
      var hostTest = m.verified === true && (m.evidence === 'test' || m.evidence === 'test+denetim');
      if (hostTest) {
        view.verified = true; view.label = 'Doğrulandı'; view.tone = 'yes';
        view.proof = '✓ ' + (m.evidence === 'test+denetim' ? 'SpeS testi geçti · denetçi kabul etti' : 'SpeS testi geçti');
      } else {
        view.label = 'Rapor geldi'; view.tone = 'warn';
        view.proof = m.evidence === 'denetim' ? 'Denetçi kabul etti · SpeS testi yok' : 'Ajan bitirdi · SpeS doğrulamadı';
      }
    } else if (OPEN[m.status] && responsible && detached.indexOf(responsible) !== -1) {
      view.unassigned = true; view.label = 'Atanmadı'; view.tone = 'warn'; view.proof = 'Yeni sorumlu bekleniyor';
    } else if (m.status === 'failed') {
      view.label = TASK_LABEL.failed; view.tone = 'no'; view.proof = firstLine(m.last_failure) || 'Başarı doğrulanmadı';
    } else if (m.status === 'needs_user') {
      view.label = TASK_LABEL.needs_user; view.tone = 'warn'; view.proof = 'Kararın gerekiyor';
    } else {
      view.label = TASK_LABEL[m.status] || 'Bilinmiyor'; view.tone = '';
      view.proof = m.status === 'running' ? 'Çalışıyor' : m.status === 'pending' ? 'Önceki adım bekleniyor'
                 : (m.status === 'stopped' || m.status === 'expired') ? 'Yeni işlem yapılmaz' : view.label;
    }
    if (view.orphan) view.proof += ' · üst bağ okunamadı';
    return view;
  }
  SpeS.treeModel = function (status, jobs) {
    var conv = (status && status.active_conversation) || {};
    var cid = conv.id || null, passive = conv.team_passive || [];
    var leader = leaderOf(conv), job = pickJob(jobs, cid);
    var tasks = job ? treeOrder(job.milestones || []).map(function (e) { return taskView(e, job); }) : [];
    var deliveries = job ? (job.deliveries || []) : [];
    var members = AGENTS.map(function (agent, i) {
      var attached = passive.indexOf(agent) === -1;
      var leaving = !!(job && (job.pending_detach || []).indexOf(agent) !== -1);
      var current = null;
      tasks.forEach(function (t) {
        if (current) return;
        if (t.status === 'running' && t.writer === agent) current = t;
      });
      if (!current) tasks.forEach(function (t) { if (!current && OPEN[t.status] && t.owner === agent) current = t; });
      var writing = !!(job && job.status === 'running' && job.writer === agent);
      var state = leaving ? 'Yazı bitiyor' : !attached ? 'Serbest' : current ? current.label : 'Boşta';
      var line = leaving ? 'Güvenli sonu bekliyor' : !attached ? 'Ajan ayrıntıları' : current ? current.title : 'Ajan ayrıntıları';
      return { agent: agent, index: i, name: NAMES[agent], provider: PROVIDERS[agent], attached: attached,
               free: !attached && !leaving, pending: leaving ? 'leave' : '', leader: leader === agent,
               current: current, busy: !!(current && current.status === 'running') || writing, writing: writing,
               state: state, line: line };
    });
    var verified = tasks.filter(function (t) { return t.verified; }).length;
    return { conversationId: cid, version: Number(conv.team_version || 0), leader: leader, canSpawn: leader !== null,
             job: job, title: job ? (job.goal || 'İş') : (conv.title || 'İş ağacı'), tasks: tasks, deliveries: deliveries,
             members: members, counts: { verified: verified, total: tasks.length },
             events: (conv.team_events || []).map(function (e) { return { kind: e.kind, agent: e.agent, at: e.at }; }),
             jobEvents: job ? (job.events || []) : [] };
  };

  // ---- ekran ----
  var model = null, orbit = null, halted = false, haltedAt = 0, loading = true, pollTimer = 0, statusError = false;
  function $(s) { return SpeS.$(s); }
  function member(i) { return (model && model.members[i]) || { free: false, pending: '' }; }
  function say(text) { var n = $('#notice'); if (n) n.textContent = String(text || ''); }

  function deliveryOf(taskId) {
    var list = (model && model.deliveries) || [];
    for (var i = list.length - 1; i >= 0; i--) if (list[i].task === taskId) return list[i];
    return null;
  }
  function taskFields(t) {
    var d = deliveryOf(t.id);
    var who = t.unassigned ? 'Atama bekliyor' : SpeS.agentName(t.writer || t.owner);
    return [
      SpeS.field('Sorumlu', t.writer || t.owner ? who : 'Herhangi bir ekip üyesi'),
      SpeS.field('Durum · yetki · kaynak', t.label + ' · ' + (PERMISSION[t.permission] || t.permission) + ' · ' +
                 (t.source_head ? t.source_head.slice(0, 8) : 'Bilinmiyor')),
      SpeS.field('Adım ve teslim', t.id + (t.parent ? ' · Üst ' + t.parent : '') + ' · Deneme ' + t.attempts + ' · ' +
                 (d ? (d.status === 'delivered' ? 'Teslim edildi' : 'Teslim bekliyor') : 'Sonuç yok')),
      SpeS.field('Yazıcı / inceleyen', (t.writer ? SpeS.agentName(t.writer) : 'Yazma yok') + ' / ' +
                 (t.reviewer ? SpeS.agentName(t.reviewer) : 'SpeS')),
      SpeS.field('Beklenen kanıt', t.acceptance || null),
      SpeS.field('Ajan raporu', d && d.report ? d.report : 'Son rapor yok.'),
      SpeS.field('SpeS doğrulaması', t.verified ? t.proof.replace(/^✓ /, '') + (t.commit ? ' · commit ' + t.commit.slice(0, 8) : '')
                 : t.status === 'failed' ? (t.last_failure || 'Başarı doğrulanmadı.') : (d && d.check ? d.check : 'Başarı doğrulanmadı.'))
    ];
  }

  function renderSeats() {
    model.members.forEach(function (m, i) {
      var el = $('.seat[data-index="' + i + '"]');
      if (!el) return;
      SpeS.clear(el);
      var bar = SpeS.el('span', 'bar'), who = SpeS.el('span', 'who', m.name);
      if (m.leader) who.appendChild(SpeS.el('span', 'chief', 'Lider'));
      bar.appendChild(who);
      bar.appendChild(SpeS.el('span', 'state', m.state));
      el.appendChild(bar);
      el.appendChild(SpeS.el('span', 'provider', m.provider));
      el.appendChild(SpeS.el('span', 'line', m.line));
      el.disabled = loading;
      el.classList.toggle('active', !!(m.current && m.current.status === 'running') && m.attached);
      el.classList.toggle('free', m.free);
      el.setAttribute('aria-label', m.name + (m.leader ? ', lider' : '') + ', ' + m.state + ', ' + m.line);
    });
  }
  function renderTasks() {
    var box = SpeS.clear($('#tasks'));
    var c = model.counts;
    $('#count').textContent = c.total ? c.verified + ' / ' + c.total + ' doğrulandı' : '';
    if (!model.tasks.length) {
      box.appendChild(SpeS.el('span', 'sub', loading ? 'Defter okunuyor. İşlem yapılamaz.' :
        'Henüz iş yok. Yeni iş ekranından bir istek başlat.'));
      return;
    }
    model.tasks.forEach(function (t) {
      var row = SpeS.button('', function () { openTask(t.id); }, 'row');
      row.dataset.job = t.id;
      if (t.depth) row.style.marginLeft = Math.min(3, t.depth) * 14 + 'px';
      row.appendChild(SpeS.el('b', '', t.title));
      row.appendChild(SpeS.el('span', 'person', t.unassigned ? 'Atanmadı' :
        (t.writer || t.owner) ? SpeS.agentName(t.writer || t.owner) : 'Ekip'));
      row.appendChild(SpeS.el('span', 'proof ' + (t.tone || ''), t.proof));
      box.appendChild(row);
    });
  }
  function render() {
    if (!model) return;
    $('#title').textContent = loading ? 'İş ağacı yükleniyor' : model.title;
    $('#treeEyebrow').textContent = model.job ? 'SpeS / İŞ ' + String(model.job.id || '').slice(-6).toUpperCase() : 'SpeS / İŞ AĞACI';
    $('#role').textContent = halted ? 'Durdu' : model.leader === null ? 'Lider seç' : 'SpeS';
    var leader = $('#leader');
    leader.disabled = loading;
    leader.classList.toggle('vacant', model.leader === null);
    leader.setAttribute('aria-label', model.leader === null ? 'SpeS · Yeni lider seç'
      : 'SpeS · Lider ' + SpeS.agentName(model.leader) + '. Lideri değiştir');
    renderTasks();
    renderSeats();
    var off = halted || loading || !model.conversationId;
    $('#guideText').disabled = $('#guideSend').disabled = off;
    $('#mode').disabled = true;
    $('#mode').title = 'Kuyruk ve hemen gönder seçenekleri bu sürümde yok; not sohbete gider.';
    $('#guideText').placeholder = model.job ? 'Ekibe bir not yaz…' : 'Sohbete bir not yaz…';
    if (orbit) orbit.sync(false);
  }

  function refresh() {
    return Promise.all([SpeS.call('chat_status', []), SpeS.call('job_list', [])]).then(function (r) {
      if (r[0].ok) SpeS.state.status = r[0].data || {};
      var jobs = r[1].ok && Array.isArray(r[1].data) ? r[1].data : (model && model.job ? [model.job] : []);
      loading = !r[0].ok && !SpeS.state.status;
      // Durdur sonrası ekran host'un gerçek durumunu gösterir; eski iş kendiliğinden sürmez.
      if (halted && Date.now() - haltedAt > 2500) halted = false;
      model = SpeS.treeModel(SpeS.state.status || {}, jobs);
      render();
      if (!r[0].ok && !r[1].ok) { say('Durum okunamadı: ' + r[0].error); statusError = true; }
      else if (statusError) { say(''); statusError = false; }
    });
  }

  // ---- ekip eylemleri (host karar verir; görsel kopuş yalnız istektir) ----
  function teamWrite(name, args, done) {
    return SpeS.call(name, args, { write: true, reread: refresh }).then(function (r) {
      if (!r.ok) { say(r.error); SpeS.toast(r.error); }
      return refresh().then(function () { if (r.ok && done) done(r.data || {}); return r; });
    });
  }
  function doLeave(i) {
    var m = member(i);
    SpeS.panel.close();
    teamWrite('chat_set_team_member', [model.conversationId, m.agent, false], function (data) {
      if (data.membership === 'deferred') say(m.name + ' yazma turunu güvenle bitirince ayrılacak.');
      else say(model.leader === null ? 'Yeni alt işler durakladı. SpeS merkezinden lider seç.'
        : m.name + ' serbest. Ayrıntılar için ajana tıkla.');
    });
  }
  function requestLeave(i) {
    var m = member(i);
    if (halted || !m.attached || m.pending) { if (orbit) orbit.sync(true); return; }
    if (!m.busy && !m.leader) { doLeave(i); return; }
    var lines = [];
    if (m.leader) lines.push(SpeS.field('Lider değişecek', 'Yeni lider seçilene dek yeni alt iş açılamaz.'));
    lines.push(SpeS.field(m.current ? m.current.title : m.name, m.writing
      ? m.name + ' şu anda dosya yazıyor. Tur güvenle kapanınca ayrılır, iş yeni sorumlu bekler.'
      : m.busy ? 'Bu alt iş yeni sorumlu bekleyecek.' : 'Geçmiş kayıtları korunur.'));
    var row = SpeS.el('div', 'actions');
    row.appendChild(SpeS.button(m.writing ? 'Yazım bitince ayır' : 'Görevi bırak ve ayır', function () { doLeave(i); }, 'risk'));
    row.appendChild(SpeS.button('Vazgeç', function () { SpeS.panel.close(); if (orbit) orbit.sync(true); }));
    lines.push(row);
    openNear(i, m.leader ? 'Lider ekipten ayrılsın mı?' : 'Görevi bırakıp ayrılsın mı?', lines);
  }
  function requestJoin(i) {
    var m = member(i);
    if (halted || m.attached) return;
    var seat = $('.seat[data-index="' + i + '"]');
    if (seat && !SpeS.reducedMotion()) seat.classList.add('returning');
    teamWrite('chat_set_team_member', [model.conversationId, m.agent, true], function () {
      say(m.name + ' ekibe döndü. Önceki işleri yeniden başlatılmadı.');
    });
  }
  function elect(i) {
    var m = member(i);
    if (halted || !m.attached) return;
    SpeS.panel.close();
    teamWrite('chat_set_team_lead', [model.conversationId, m.agent, model.version], function () {
      say('Lider seçildi · ' + m.name);
    });
  }

  // ---- panel ----
  var panelOrigin = null;
  function openNear(i, title, lines) { panelOrigin = i; SpeS.panel.open(title, lines, { seat: i }); }
  function openSeat(i) {
    var m = member(i);
    if (!model) return;
    if (halted) { openNear(i, m.name, [SpeS.field('Durduruldu', 'Yeni işlem yapılmaz.')]); return; }
    var lines = [], row = SpeS.el('div', 'actions');
    if (!m.attached && !m.pending) {
      lines.push(SpeS.field(m.provider, 'Ekipten ayrı. Ekibin projesine yazmaz.'));
      lines.push(SpeS.field('Ayrı görev', 'Ayrı konuşma ve ayrı proje bu sürümde henüz açılamıyor.'));
      row.appendChild(SpeS.button('Ekibe geri kat', function () { SpeS.panel.close(); requestJoin(i); }, 'accent'));
      lines.push(row);
      openNear(i, m.name + ' · Serbest', lines);
      return;
    }
    if (m.current) lines = lines.concat(taskFields(m.current));
    else lines.push(SpeS.field(m.provider, 'Şu anda atanmış açık iş yok.'));
    if (m.pending === 'leave') {
      lines.push(SpeS.field('Ayrılma bekliyor', 'Yazma turu güvenli biçimde sona ermeden ekip değişmez.'));
      row.appendChild(SpeS.button('İsteği geri çek', function () { SpeS.panel.close(); requestJoin(i); }));
    } else {
      if (!m.leader) row.appendChild(SpeS.button('Lider yap', function () { elect(i); }));
      row.appendChild(SpeS.button('Ekipten ayır', function () { requestLeave(i); }, 'risk'));
    }
    lines.push(row);
    openNear(i, m.name + ' · Ekipte', lines);
  }
  function openTask(id) {
    var t = null;
    model.tasks.forEach(function (x) { if (x.id === id) t = x; });
    if (!t) return;
    var lines = taskFields(t);
    if (t.status === 'needs_user') {
      var row = SpeS.el('div', 'actions');
      row.appendChild(SpeS.button('İsteklere git', function () { SpeS.route('inbox'); }, 'accent'));
      lines.push(row);
    }
    panelOrigin = null;
    SpeS.panel.open(t.title, lines);
  }
  function openLeader() {
    if (!model) return;
    var lines = [SpeS.field('Lider', model.leader === null ? 'Seçilmedi. Yeni alt işler bekliyor.' : SpeS.agentName(model.leader))];
    var row = SpeS.el('div', 'actions');
    model.members.forEach(function (m, i) {
      if (!m.attached || m.pending || m.leader || halted) return;
      row.appendChild(SpeS.button(m.name + ' lider olsun', function () { elect(i); }));
    });
    if (row.firstChild) lines.push(row);
    if (model.job) {
      lines.push(SpeS.field('İstek', model.job.goal));
      lines.push(SpeS.field('İş durumu', model.job.status));
      lines.push(SpeS.field('Yetki', PERMISSION[model.job.permission_level] || model.job.permission_level));
    } else {
      lines.push(SpeS.field('İş', 'Bu konuşmada çalışan iş yok.'));
    }
    panelOrigin = null;
    SpeS.panel.open('SpeS · Ortak merkez', lines);
  }
  function openEvents() {
    var lines = [];
    (model ? model.events : []).forEach(function (e) {
      var verb = { lead: 'lider seçildi', detached: 'ekipten ayrıldı', joined: 'ekibe döndü' }[e.kind] || e.kind;
      lines.push(SpeS.field(e.at ? new Date(e.at * 1000).toLocaleTimeString('tr-TR') : 'Ekip', SpeS.agentName(e.agent) + ' ' + verb));
    });
    (model ? model.jobEvents : []).forEach(function (e) {
      var at = e && e.at ? new Date(e.at * 1000).toLocaleTimeString('tr-TR') : 'İş';
      lines.push(SpeS.field(at, e && (e.text || e.message) ? (e.text || e.message) : String(e)));
    });
    panelOrigin = null;
    SpeS.panel.open('Ekip olayları', lines.length ? lines : ['Henüz olay yok.']);
  }
  function openHelp() {
    panelOrigin = null;
    SpeS.panel.open('Yörüngeyi kullan', [
      SpeS.field('1 · Ayır', 'Ajanı dışa veya yana çek. Sarı uyarıdan sonra ip kopar; bırakınca ayrılma istenir. Esc ile vazgeç.'),
      SpeS.field('2 · Ayrıntı', 'Ajana tıkla veya Enter’a bas: görevini, kanıtını ve eylemleri görürsün.'),
      SpeS.field('3 · Geri bağla', 'Serbest ajanda sağ tuşu basılı tutup ipi SpeS merkezine bırak. Dar ekranda ajan menüsünü kullan.'),
      SpeS.field('Lider', 'Merkeze tıklayıp lider seç. Liderlik izin yükseltmez.')
    ]);
  }

  // ---- kurulum ----
  SpeS.reducedMotion = function () {
    return !!(window.matchMedia && (matchMedia('(prefers-reduced-motion:reduce)').matches || matchMedia('(max-width:760px)').matches));
  };
  function readMotion() {
    var style = getComputedStyle(document.documentElement), P = {};
    SpeS.motionKeys.forEach(function (k) { P[k] = Number(style.getPropertyValue('--motion-' + k)); });
    return P;
  }
  function buildRings() {
    var rings = $('#rings');
    if (!rings || rings.firstChild) return;
    for (var i = 0; i < 46; i++) {
      var oval = document.createElementNS('http://www.w3.org/2000/svg', 'ellipse');
      oval.setAttribute('rx', 125); oval.setAttribute('ry', 72 + 21 * Math.sin(i * Math.PI / 23));
      oval.setAttribute('transform', 'rotate(' + (i * 180 / 46) + ')');
      oval.setAttribute('opacity', 0.39 + 0.27 * Math.sin(i * Math.PI / 23));
      rings.appendChild(oval);
    }
  }
  function setup() {
    buildRings();
    var slots = $('#slots'), space = $('#space'), leader = $('#leader'), wire = $('#wire'), ctx = wire.getContext('2d');
    var small = matchMedia('(max-width:760px)'), quiet = matchMedia('(prefers-reduced-motion:reduce)');
    AGENTS.forEach(function (agent, i) {
      var seat = SpeS.el('button', 'seat');
      seat.type = 'button';
      seat.dataset.index = String(i);
      seat.dataset.agent = agent;
      slots.appendChild(seat);
    });
    model = SpeS.treeModel({}, []);
    render();
    var actors = Array.prototype.map.call(document.querySelectorAll('.seat'), function (el) { return { el: el }; });
    orbit = SpeS.createOrbit({
      P: readMotion(), actors: actors, ctx: ctx, panel: $('#panel'),
      hidden: function () { return !!space.closest('[hidden]'); },
      measure: function () {
        var r = space.getBoundingClientRect(), c = leader.getBoundingClientRect();
        return { width: r.width, height: r.height, dpr: Math.min(window.devicePixelRatio || 1, 2),
                 hub: { x: c.left - r.left + c.width / 2, y: c.top - r.top + c.height / 2 }, radius: c.width / 2 };
      },
      resize: function (w, h, dpr) {
        wire.width = Math.round(w * dpr); wire.height = Math.round(h * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      },
      raf: function (fn) { return requestAnimationFrame(fn); },
      caf: function (id) { cancelAnimationFrame(id); },
      now: function () { return performance.now(); },
      small: function () { return small.matches; },
      quiet: function () { return quiet.matches; },
      light: function () { return document.documentElement.dataset.theme === 'light'; },
      color: function (a) { return getComputedStyle(a.el).getPropertyValue('--tone').trim(); },
      onLinkStart: function () { space.classList.add('linking'); leader.classList.add('target'); },
      onLinkOver: function (hit) { leader.classList.toggle('over', hit); },
      onLinkEnd: function () { leader.classList.remove('over', 'target'); space.classList.remove('linking'); },
      hooks: {
        member: member,
        stopped: function () { return halted; },
        loading: function () { return loading; },
        panelOpen: function () { return !$('#panel').hidden; },
        say: say,
        needsConfirm: function (i) { var m = member(i); return m.busy || m.leader; },
        requestLeave: requestLeave,
        requestJoin: requestJoin,
        openSeat: openSeat,
        closePanel: function () { SpeS.panel.close(); },
        onDraw: function (now, ms) { SpeS.emit('orbit.draw', { at: now, ms: ms }); }
      }
    });
    orbit.bind(function () { return space.getBoundingClientRect(); });
    leader.addEventListener('click', openLeader);
    $('#help').addEventListener('click', openHelp);
    $('#guide').addEventListener('submit', function (e) {
      e.preventDefault();
      var input = $('#guideText'), text = input.value.trim();
      if (halted || !text || !model || !model.conversationId) return;
      if (model.job && model.leader === null) { say('Önce SpeS merkezinden bir lider seç.'); return; }
      var id = SpeS.requestId('chat_send');
      $('#guideSend').disabled = true;
      SpeS.call('chat_send', [text, '', model.conversationId, false, false, 'read-only', null, id],
                { write: true, reread: refresh }).then(function (r) {
        $('#guideSend').disabled = false;
        if (r.ok) { input.value = ''; say(r.duplicate ? 'Bu not zaten iletilmişti.' : 'Not iletildi.'); }
        else say(r.error);
      });
    });
    window.addEventListener('blur', orbit.abortPull);
    document.addEventListener('visibilitychange', function () { if (document.hidden) orbit.abortPull(); });
    window.addEventListener('scroll', orbit.abortPull, { passive: true });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && orbit.holding()) orbit.abortPull(); });
    quiet.addEventListener('change', orbit.layout);
    new ResizeObserver(function () { orbit.layout(); }).observe(space);
    orbit.layout();
  }

  // Kart panelleri karttan çıkar; diğer paneller yerinde açılır.
  SpeS.on('panel.opened', function (origin) {
    var panel = $('#panel');
    panel.style.left = panel.style.right = panel.style.top = panel.style.transform = '';
    if (!origin || origin.seat === undefined || !orbit) return;
    var el = $('.seat[data-index="' + origin.seat + '"]'), rect = el && el.getBoundingClientRect();
    if (!rect) return;
    var h = panel.offsetHeight, w = panel.offsetWidth, narrow = matchMedia('(max-width:760px)').matches;
    var left = Math.min(Math.max(rect.left + rect.width / 2 - w / 2, 8), innerWidth - w - 8);
    var top = Math.min(Math.max(rect.top + rect.height / 2 - h / 2, narrow ? 60 : 74), innerHeight - h - 8);
    panel.style.left = left + 'px'; panel.style.right = 'auto'; panel.style.top = top + 'px';
    orbit.popPanel(origin.seat, rect);
  });
  SpeS.on('panel.closed', function () {
    var panel = $('#panel');
    panel.style.left = panel.style.right = panel.style.top = panel.style.transform = '';
    if (orbit) orbit.sync(false);
  });
  SpeS.on('boot', setup);
  SpeS.on('status', function () { if (SpeS.state.screen === 'tree') refresh(); });
  SpeS.on('events.requested', openEvents);
  SpeS.on('theme.changed', function () { if (orbit) { orbit.palette(); orbit.tick(); } });
  SpeS.on('menu.opened', function () { if (orbit) orbit.abortPull(); });
  SpeS.on('stop', function () {
    halted = true; haltedAt = Date.now();
    if (orbit) { orbit.abortPull(); orbit.freeze(); }
    say('Durduruldu. Bekleyen ekip istekleri geçersiz.');
    if (model) render();
  });
  SpeS.on('tree.hidden', function () {
    clearInterval(pollTimer); pollTimer = 0;
    if (orbit) { orbit.abortPull(); orbit.freeze(); }
  });
  SpeS.on('tree.shown', function () {
    halted = false;
    if (orbit) orbit.layout();
    if (!pollTimer) pollTimer = setInterval(function () { if (!document.hidden) refresh(); }, 4000);
  });
  SpeS.register('tree', { refresh: refresh });
})();
"""
