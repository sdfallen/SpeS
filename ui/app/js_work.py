"""İş yönetimi ekranları: İş defteri, İstekler, Limitler, Ekip.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js jobs/inbox/limits/team,
CONTRACT.md jobs/inbox/limits/team). Onay yalnız kullanıcının tıklamasıyla, bekleyen tek
isteğin kimliği ve sürümüyle verilir; süresi dolan istek onay değildir, yalnız yeniden
hazırlanabilir. Yazıcı kilidi inceleme ve açık teyit olmadan kaldırılmaz. Ekipten
doğrudan görev salt okuma iznindedir.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var AGENTS = [['codex', 'Fides', 'OpenAI · Codex'], ['antigravity', 'Eos', 'Google · Antigravity'],
                ['claude', 'Fatum', 'Anthropic · Claude']];
  var JOB_LABEL = { running: 'Çalışıyor', paused: 'Duraklatıldı', needs_user: 'Kararın gerekiyor', waiting_limit: 'Limit bekliyor',
                    done: 'Bitti', stopped: 'Durduruldu', failed: 'Hata', expired: 'Süresi doldu' };
  var ACTION_LABEL = { pause: 'Duraklat', resume: 'Sürdür', stop: 'Durdur', open_folder: 'Klasörü aç', open_page: 'Sayfayı aç',
                      retry: 'Tekrar dene', other_way: 'Başka yolla dene', skip_step: 'Bu adımı atla' };

  SpeS.jobActions = function (job) {
    var s = job && job.status, out = [];
    if (!job) return out;
    if (!job.stopped) {
      // 20 Ara: geçmeyen adımda duran iş sıradaki adıma kendi geçmez; seçim kullanıcınındır.
      if (s === 'needs_user' && job.blocked) out.push('retry', 'other_way', 'skip_step');
      if (s === 'running') out.push('pause');
      if (s === 'paused' || s === 'waiting_limit') out.push('resume');
      if (s === 'running' || s === 'paused' || s === 'needs_user' || s === 'waiting_limit') out.push('stop');
    }
    out.push('open_folder');
    return out;
  };
  SpeS.approvalView = function (pending, now, job) {
    if (!pending || !pending.id) return null;
    var expired = !!pending.expired || (typeof pending.expires_at === 'number' && pending.expires_at <= now);
    var pause = job && job.pause;
    var cleanup = !pause || pause.cleanup_confirmed !== false;
    return { id: String(pending.id), generation: pending.generation == null ? null : pending.generation, kind: pending.kind || 'scope',
             expired: expired, canApprove: !expired && cleanup && !(pending.kind === 'elevation' && (!pending.launch || pending.phase === 'prompting')),
             canRefresh: expired, cleanupPending: !cleanup, conversationId: pending.conversation_id || '',
             reason: String(pending.reason || ''), operator: pending.operator || '',
             targets: (pending.targets || []).map(function (t) { return String((t && (t.title || t.label)) || 'Pencere'); }),
             logs: (pending.logs || []).map(String), expiresAt: pending.expires_at || null };
  };
  SpeS.limitRows = function (snap) {
    snap = snap || {};
    return AGENTS.map(function (a) {
      var e = snap[a[0]] || {};
      var left = function (used) { return typeof used === 'number' ? Math.max(0, Math.round(100 - used)) : null; };
      return { agent: a[0], name: a[1], vendor: a[2], state: e.state || 'unknown', fiveLeft: left(e.five_hour),
               weekLeft: left(e.week), resetsAt: e.resets_at || null, weekResetsAt: e.week_resets_at || null,
               observedAt: e.observed_at || null, source: e.source || '' };
    });
  };
  SpeS.recoveryGate = function () {
    var seen = false, ticked = false;
    return { inspected: function (v) { seen = !!v; }, checked: function (v) { ticked = !!v; },
             canAck: function () { return seen && ticked; } };
  };

  var st = { jobs: [], tasks: [], natural: null, limits: null, center: null, notice: '', poll: 0 };
  function notice(text) { st.notice = String(text || ''); }
  function noticeLine() { return st.notice ? SpeS.el('p', 'muted', st.notice) : null; }
  function status() { return SpeS.state.status || {}; }
  function rerender() { ['jobs', 'inbox', 'limits', 'team'].forEach(function (k) { SpeS.rerender(k); }); }
  function when(sec) {
    if (!sec) return 'Bilinmiyor';
    var d = new Date((sec > 1e12 ? sec : sec * 1000));
    return d.toLocaleString('tr-TR', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
  }
  function readStatus() {
    return SpeS.call('chat_status', []).then(function (r) { if (r.ok) SpeS.state.status = r.data || {}; return r; });
  }
  function write(name, args, okText) {
    return SpeS.call(name, args, { write: true }).then(function (r) {
      if (!r.ok) notice(r.error); else if (okText) SpeS.toast(okText);
      return r;
    });
  }

  // ---- İş defteri ----
  function readJobs() {
    return Promise.all([SpeS.call('job_list', []), SpeS.call('tasks', []), readStatus()]).then(function (r) {
      if (r[0].ok && Array.isArray(r[0].data)) st.jobs = r[0].data; else if (!r[0].ok) notice(r[0].error);
      st.tasks = r[1].ok && Array.isArray(r[1].data) ? r[1].data : [];
      rerender();
    });
  }
  function jobControl(job, action) {
    var go = function () {
      write('job_control', [job.id, action], action === 'stop' ? 'İş durduruldu; kendiliğinden devam etmez.' : null).then(readJobs);
    };
    if (action === 'stop') {
      SpeS.confirm('İş durdurulsun mu?', [SpeS.field(job.goal || job.id, 'Kalıcı olarak durur; kendiliğinden devam etmez. Biten adımların kanıtı kalır.')], 'Durdur', go);
    } else go();
  }
  function openJob(job) {
    var model = SpeS.treeModel({ active_conversation: { id: job.conversation_id } }, [job]);
    var lines = [SpeS.el('div', 'goal', String(job.goal || '')),
                 SpeS.field('Durum', (JOB_LABEL[job.status] || job.status) + ' · yetki: ' + (job.permission_level || 'bilinmiyor'))];
    model.tasks.forEach(function (t) { lines.push(SpeS.field(t.title, t.label + ' · ' + t.proof)); });
    var acts = SpeS.el('div', 'actions');
    if (job.conversation_id) acts.appendChild(SpeS.button('Konuşmasını aç', function () {
      SpeS.panel.close(); SpeS.emit('conversation.open', job.conversation_id);
    }, 'accent'));
    SpeS.jobActions(job).forEach(function (a) {
      acts.appendChild(SpeS.button(ACTION_LABEL[a], function () { SpeS.panel.close(); jobControl(job, a); }, a === 'stop' ? 'risk' : ''));
    });
    lines.push(acts);
    SpeS.panel.open(SpeS.jobTitle(job.goal) || 'İş', lines, { center: true });
  }
  function resumeCard(card) {
    if (!card) return null;
    var acts = SpeS.el('div', 'actions');
    var resume = SpeS.button('Kaldığım yerden devam et', function () {
      write('job_control', [card.job_id, 'resume'], 'İş sürdürülüyor.').then(readJobs);
    }, 'accent');
    resume.disabled = !card.can_resume;
    acts.appendChild(resume);
    return SpeS.box('Yarım kalan iş', [
      SpeS.field(card.goal || card.conversation_title, (JOB_LABEL[card.status] || card.status) + ' · ' + card.done_count + ' / ' + card.total_count + ' adım'),
      SpeS.field('Son doğrulanan adım', card.last_verified_step ? card.last_verified_step.title : null),
      SpeS.field('Sıradaki adım', card.next_step ? card.next_step.title : null),
      card.can_resume ? null : 'Bu iş şu an sürdürülemez; kararın gerekiyorsa iş konuşmasını aç.', acts]);
  }
  function recoveryBox(rec) {
    if (!rec || !rec.blocked) return null;
    var children = ['Önceki bir yazıcı kapanışı doğrulanmadı. Yeni yazma işi bu kayıt kaldırılana kadar bekler.'];
    if (rec.error) children.push('Kayıt okunamıyor: ' + rec.error);
    (rec.claims || []).forEach(function (claim) {
      var gate = SpeS.recoveryGate();
      var details = SpeS.el('pre', 'muted');
      details.style.whiteSpace = 'pre-wrap';
      var check = SpeS.el('input'); check.type = 'checkbox';
      var label = SpeS.el('label', 'check');
      label.appendChild(check);
      label.appendChild(document.createTextNode(' Harici süreçleri ve dosya durumunu kontrol ettim.'));
      var ack = SpeS.button('Engeli kaldır', function () {
        if (!gate.canAck()) return;
        SpeS.confirm('Yazıcı engeli kaldırılsın mı?', ['Eski görev yeniden çalıştırılmaz; izin verilmez. Yalnız engel kaydı kalkar.'],
          'Engeli kaldır', function () {
            write('writer_recovery_acknowledge', [claim.id, true, true], 'Yazıcı engeli kaldırıldı.').then(readJobs);
          });
      }, 'risk');
      ack.disabled = true;
      check.addEventListener('change', function () { gate.checked(check.checked); ack.disabled = !gate.canAck(); });
      var inspect = SpeS.button('Süreç durumunu incele', function () {
        SpeS.call('writer_recovery_inspect', [claim.id]).then(function (r) {
          gate.inspected(r.ok);
          details.textContent = r.ok ? JSON.stringify(r.data, null, 2) : r.error;
          ack.disabled = !gate.canAck();
        });
      });
      var acts = SpeS.el('div', 'actions');
      acts.appendChild(inspect); acts.appendChild(ack);
      children.push(SpeS.field((claim.provider || 'Ajan') + ' · ' + (claim.project || ''), claim.stage || ''));
      children.push(acts); children.push(label); children.push(details);
    });
    return SpeS.box('Yazıcı kilidi', children, 'warnbox');
  }
  function renderJobs(scene) {
    var rec = recoveryBox(status().writer_recovery);
    if (rec) scene.appendChild(rec);
    var card = resumeCard(status().resume_card);
    if (card) scene.appendChild(card);
    var tone = { running: 'warn', done: 'ok', failed: 'no', needs_user: 'warn' };
    var rows = st.jobs.map(function (job) {
      var done = (job.milestones || []).filter(function (m) { return m.status === 'done'; }).length;
      var acts = SpeS.el('div', 'actions');
      acts.appendChild(SpeS.tag(JOB_LABEL[job.status] || job.status, tone[job.status] || 'muted'));
      acts.appendChild(SpeS.button('Aç', function () { openJob(job); }));
      return SpeS.item(SpeS.jobTitle(job.goal) || job.id, done + ' / ' + (job.milestones || []).length + ' adım' + (job.deadline ? ' · son ' + when(job.deadline) : ''), acts);
    });
    scene.appendChild(SpeS.group('Uzun işler', rows.length ? rows : ['Henüz uzun iş yok. Sol taraftaki İş alanından bir iş ver.']));
    var classic = st.tasks.map(function (t) {
      var cancel = SpeS.button('İptal et', function () { write('cancel_task', [t.id], 'Görev iptal edildi.').then(readJobs); });
      cancel.disabled = !(t.status === 'running' || t.status === 'pending');
      return SpeS.item(t.title || t.name || t.id, t.status || '', cancel);
    });
    if (classic.length) scene.appendChild(SpeS.group('Arka plan görevleri', classic));
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- İstekler ----
  function readInbox() {
    return Promise.all([SpeS.call('natural_status', []), readStatus()]).then(function (r) {
      st.natural = r[0].ok ? r[0].data || {} : null;
      if (!r[0].ok) notice(r[0].error);
      rerender();
    });
  }
  function decide(view, accept) {
    var call = accept ? write('natural_approve', [view.id, true], 'Bir kez izin verildi.') : write('natural_deny', [view.id], 'İstek reddedildi.');
    return call.then(readInbox);
  }
  function renderInbox(scene) {
    var natural = st.natural || {};
    var view = SpeS.approvalView(natural.pending, Date.now() / 1000, natural.job);
    var waiting = [];
    if (view) {
      var acts = SpeS.el('div', 'actions');
      if (view.canRefresh) {
        acts.appendChild(SpeS.button('Yeniden onay hazırla', function () {
          write('natural_refresh_permission', [view.id, view.conversationId, true], 'Yeni onay isteği hazırlandı.').then(readInbox);
        }, 'accent'));
      } else {
        var yes = SpeS.button(view.kind === 'elevation' ? 'Windows UAC isteğini aç' : 'Bir kez izin ver', function () { decide(view, true); }, 'accent');
        yes.disabled = !view.canApprove;
        acts.appendChild(yes);
        acts.appendChild(SpeS.button('Reddet', function () { decide(view, false); }));
      }
      var title = view.expired ? 'İzin süresi doldu' : view.kind === 'elevation' ? 'Windows yönetici onayı'
        : view.kind === 'warband' ? 'Korunan proje için görev izni' : 'Uygulama izni';
      waiting.push(SpeS.box(title, [
        SpeS.field('Neden', view.reason || null),
        SpeS.field('Ajan', SpeS.agentName ? SpeS.agentName(view.operator === 'gemini' ? 'antigravity' : view.operator) : view.operator),
        SpeS.field('Kapsam', view.targets.length ? view.targets.join(', ') : 'Yalnız onaylı günlükler'),
        view.logs.length ? SpeS.field('Salt okunur günlükler', view.logs.join(', ')) : null,
        SpeS.field('Süre', view.expiresAt ? when(view.expiresAt) + ' tarihine kadar' : null),
        view.cleanupPending ? 'Önceki ajan turu kapatılıyor; onay, temizlik doğrulanınca açılır.' : null,
        view.expired ? 'Bu kart artık izin vermez. Yeniden hazırlamak onay değildir; yeni isteği ayrıca onaylarsın.' : 'İzin yalnız bu isteğe ve bu kapsama geçerli.',
        acts]));
    }
    var card = status().resume_card;
    if (card && !card.can_resume && card.status === 'needs_user') {
      var b = SpeS.button('İş konuşmasını aç', function () {
        SpeS.emit('conversation.open', card.conversation_id);
      }, 'accent');
      waiting.push(SpeS.box('İş kararını bekliyor', [SpeS.field(card.goal, 'Ekip devam etmeden önce senin yanıtını bekliyor.'), b]));
    }
    var rec = status().writer_recovery;
    if (rec && rec.blocked) {
      var go = SpeS.button('İş defterinde incele', null); go.dataset.go = 'jobs';
      waiting.push(SpeS.box('Yazıcı kilidi', ['Yeni yazma işleri bekliyor.', go]));
    }
    scene.appendChild(waiting.length ? SpeS.signal('awaiting_approval', waiting.length + ' istek kararını bekliyor')
      : SpeS.signal('empty', 'Bekleyen istek yok'));
    if (!waiting.length) scene.appendChild(SpeS.box('İstekler', ['Ajanlar bir izin istediğinde burada görünür. Dosya, komut ve masaüstü izinleri birbirinin yerine geçmez.']));
    waiting.forEach(function (w) { scene.appendChild(w); });
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  // ---- Limitler ----
  function readLimits() {
    return SpeS.call('agent_limits', []).then(function (r) {
      st.limits = r.ok ? r.data || {} : null;
      if (!r.ok) notice(r.error);
      rerender();
    });
  }
  function bars(r) {
    var box = SpeS.el('div', 'bars');
    [['5 saat', r.fiveLeft, r.resetsAt], ['Hafta', r.weekLeft, r.weekResetsAt]].forEach(function (b) {
      box.appendChild(SpeS.el('span', '', b[0] + ' · ' + (b[1] == null ? 'bilinmiyor' : '%' + b[1] + ' kaldı') + (b[2] ? ' · ' + when(b[2]) + ' yenilenir' : '')));
      var bar = SpeS.el('progress'); bar.max = 100; bar.value = b[1] == null ? 0 : b[1];
      box.appendChild(bar);
    });
    return box;
  }
  function renderLimits(scene) {
    if (!st.limits) { scene.appendChild(SpeS.signal('loading', 'Haklar okunuyor')); return; }
    var word = { full: ['Doldu', 'no'], warn: ['Az kaldı', 'warn'], ok: ['Yeterli', 'ok'] };
    scene.appendChild(SpeS.group('', SpeS.limitRows(st.limits).map(function (r) {
      var text = SpeS.el('div', 'item-text');
      text.appendChild(SpeS.el('strong', '', r.name));
      text.appendChild(SpeS.el('small', '', r.vendor + (r.source === 'unavailable' || r.source === 'none' ? ' · yerel hak kaydı yok' : '')));
      if (r.fiveLeft != null || r.weekLeft != null) text.appendChild(bars(r));
      var row = SpeS.el('div', 'item'); row.appendChild(text);
      row.appendChild(SpeS.tag((word[r.state] || ['Bilinmiyor'])[0], (word[r.state] || [0, 'muted'])[1]));
      return row;
    })));
    var acts = SpeS.el('div', 'actions'); acts.appendChild(SpeS.button('Yenile', readLimits)); scene.appendChild(acts);
  }

  // ---- Ekip ----
  function readTeam() {
    // İş listesi de okunur: çalışan/yazan ajanı ayırmadan önce onay sorulabilsin.
    return Promise.all([readStatus(), SpeS.call('job_list', [])]).then(function (r) {
      if (r[1].ok && Array.isArray(r[1].data)) st.jobs = r[1].data;
      var project = SpeS.currentProject();
      return SpeS.call('agent_center_status', [project ? project.id : '']);
    }).then(function (r) { st.center = r.ok ? r.data || {} : null; rerender(); });
  }
  function teamWrite(name, args) { return write(name, args).then(readTeam); }
  // Modelin kendi düzeyleri katalogdan gelir; "…-high" gibi adlar düzeyi zaten belirler.
  SpeS.modelEfforts = function (catalog, modelId) {
    var m = ((catalog && catalog.models) || []).filter(function (x) { return x.id === modelId; })[0];
    if (m && Array.isArray(m.efforts) && m.efforts.length) return m.efforts.slice();
    return ((catalog && catalog.efforts) || []).slice();
  };
  function modelPicker(agent, conv) {
    var catalog = (status().models || {})[agent];
    var chosen = (conv.models || {})[agent] || {};
    if (!catalog) return [SpeS.field('Model', chosen.model || null)];
    var models = (catalog.models || []).map(function (m) { return [m.id, m.label || m.id]; });
    var current = chosen.model || catalog.default_model;
    if (current && !models.some(function (m) { return m[0] === current; })) models.unshift([current, current]);
    var mLabel = SpeS.el('label', '', 'Model'), mSel = SpeS.el('select');
    models.forEach(function (m) { var o = SpeS.el('option', '', m[1]); o.value = m[0]; o.selected = m[0] === current; mSel.appendChild(o); });
    mLabel.appendChild(mSel);
    var eLabel = SpeS.el('label', '', 'Düşünme düzeyi'), eSel = SpeS.el('select');
    var effort = chosen.effort || catalog.default_effort;
    function fillEfforts() {
      var list = SpeS.modelEfforts(catalog, mSel.value), want = eSel.value || effort;
      SpeS.clear(eSel);
      list.forEach(function (e) { var o = SpeS.el('option', '', e); o.value = e; o.selected = e === want; eSel.appendChild(o); });
      eSel.disabled = list.length < 2;
    }
    fillEfforts();
    mSel.addEventListener('change', fillEfforts);
    eLabel.appendChild(eSel);
    var apply = SpeS.button('Modeli uygula', function () {
      if (!conv.id) return;
      SpeS.panel.close();
      write('chat_set_model', [conv.id, agent, mSel.value, eSel.value], 'Model kaydedildi.').then(readTeam);
    }, 'accent');
    return [mLabel, eLabel, apply];
  }
  function openModel(m, conv) {
    SpeS.panel.open(m.name + ' · model', modelPicker(m.agent, conv), { center: true });
  }
  function renderTeam(scene) {
    var conv = status().active_conversation || {}, model = SpeS.treeModel(status(), st.jobs);
    if (model.leader === null) scene.appendChild(SpeS.signal('awaiting_approval', 'Lider seçilmedi · yeni alt iş açılamaz'));
    var chosenModels = conv.models || {};
    scene.appendChild(SpeS.group('', model.members.map(function (m) {
      var chosen = chosenModels[m.agent] || {}, catalog = (status().models || {})[m.agent] || {};
      var modelName = chosen.model || catalog.default_model;
      var acts = SpeS.el('div', 'actions');
      if (m.leader) acts.appendChild(SpeS.tag('Lider', 'ok'));
      else if (m.attached && !m.pending) acts.appendChild(SpeS.button('Lider yap', function () { teamWrite('chat_set_team_lead', [conv.id, m.agent, model.version]); }));
      acts.appendChild(SpeS.button('Model', function () { openModel(m, conv); }));
      if (m.attached && !m.pending) acts.appendChild(SpeS.button('Ayır', function () {
        SpeS.leaveMember(m, function () { teamWrite('chat_set_team_member', [conv.id, m.agent, false]); });
      }, 'risk'));
      else acts.appendChild(SpeS.button(m.pending ? 'Geri çek' : 'Ekibe kat', function () { teamWrite('chat_set_team_member', [conv.id, m.agent, true]); }));
      var sub = m.provider + ' · ' + (modelName ? modelName + (chosen.effort ? ' · ' + chosen.effort : '') : 'varsayılan model') +
                ' · ' + m.state;
      return SpeS.item(m.name, sub, acts);
    })));
    // Eski ajan merkezi: tek ajana doğrudan, salt okuma görevi (seyrek kullanılır).
    var center = st.center || {}, runs = Array.isArray(center.runs) ? center.runs.slice(0, 8) : [];
    var prompt = SpeS.el('textarea'); prompt.rows = 2; prompt.maxLength = 4000; prompt.placeholder = 'Tek ajana salt okuma görevi…';
    var pLabel = SpeS.el('label', '', 'Görev'); pLabel.appendChild(prompt);
    var who = SpeS.el('select');
    [['codex', 'Fides'], ['antigravity', 'Eos'], ['claude', 'Fatum']].forEach(function (a) { var o = SpeS.el('option', '', a[1]); o.value = a[0]; who.appendChild(o); });
    var wLabel = SpeS.el('label', '', 'Ajan'); wLabel.appendChild(who);
    var send = SpeS.button('Gönder', function () {
      var text = prompt.value.trim(), project = SpeS.currentProject();
      if (!text) return;
      var projectId = project ? project.id : '';
      SpeS.call('agent_center_dispatch', [text, '', projectId, false, false, who.value, null, conv.id || ''], { write: true })
        .then(function (r) { if (r.ok) { prompt.value = ''; SpeS.toast('Görev gönderildi (salt okuma).'); } else notice(r.error); return readTeam(); });
    });
    var runRows = runs.map(function (run) {
      var cancel = SpeS.button('Durdur', function () { teamWrite('agent_center_cancel', [run.id]); });
      cancel.disabled = !(run.status === 'running' || run.status === 'queued');
      return SpeS.item((run.title || run.prompt || run.id).slice(0, 80), SpeS.agentName(run.provider) + ' · ' + (run.status || ''), cancel);
    });
    var live = runs.some(function (run) { return run.status === 'running' || run.status === 'queued'; });
    scene.appendChild(SpeS.more('Gelişmiş: tek ajana doğrudan görev', [pLabel, wLabel, send].concat(runRows), live));
    var n = noticeLine(); if (n) scene.appendChild(n);
  }

  function stopPoll() { clearInterval(st.poll); st.poll = 0; }
  SpeS.register('jobs', { render: renderJobs, refresh: readJobs });
  SpeS.register('inbox', {
    render: renderInbox,
    refresh: function () { stopPoll(); st.poll = setInterval(function () { if (!document.hidden) readInbox(); }, 2000); return readInbox(); },
    leave: stopPoll
  });
  SpeS.register('limits', { render: renderLimits, refresh: readLimits });
  SpeS.register('team', { render: renderTeam, refresh: readTeam });
})();
"""
