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
  var ACTION_LABEL = { pause: 'Duraklat', resume: 'Sürdür', stop: 'Durdur', open_folder: 'Klasörü aç', open_page: 'Sayfayı aç' };

  SpeS.jobActions = function (job) {
    var s = job && job.status, out = [];
    if (!job) return out;
    if (!job.stopped) {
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
  function unit(title, sub, control) {
    var row = SpeS.el('div', 'unit'), info = SpeS.el('div');
    info.appendChild(SpeS.el('strong', '', title));
    if (sub) info.appendChild(SpeS.el('p', 'muted', sub));
    row.appendChild(info);
    if (control) row.appendChild(control);
    return row;
  }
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
    var lines = [SpeS.field('Durum', JOB_LABEL[job.status] || job.status), SpeS.field('Yetki', job.permission_level)];
    model.tasks.forEach(function (t) { lines.push(SpeS.field(t.id + ' · ' + t.title, t.label + ' · ' + t.proof)); });
    var acts = SpeS.el('div', 'actions');
    if (job.conversation_id) acts.appendChild(SpeS.button('İş ağacında aç', function () {
      SpeS.call('chat_select', [job.conversation_id], { write: true }).then(function () { SpeS.route('tree'); });
    }, 'accent'));
    lines.push(acts);
    SpeS.panel.open(job.goal || 'İş', lines);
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
      var label = SpeS.el('label', '');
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
    var running = st.jobs.filter(function (j) { return j.status === 'running'; }).length;
    scene.appendChild(st.jobs.length ? SpeS.signal(running ? 'running' : 'empty', running ? running + ' iş çalışıyor' : st.jobs.length + ' iş kayıtlı')
      : SpeS.signal('empty', 'Defter boş'));
    var rec = recoveryBox(status().writer_recovery);
    if (rec) scene.appendChild(rec);
    var pair = SpeS.el('div', 'pair');
    var rows = st.jobs.map(function (job) {
      var done = (job.milestones || []).filter(function (m) { return m.status === 'done'; }).length;
      var acts = SpeS.el('div', 'actions');
      acts.appendChild(SpeS.button('Ayrıntı', function () { openJob(job); }));
      SpeS.jobActions(job).forEach(function (a) {
        acts.appendChild(SpeS.button(ACTION_LABEL[a], function () { jobControl(job, a); }, a === 'stop' ? 'risk' : ''));
      });
      return unit(job.goal || job.id, (JOB_LABEL[job.status] || job.status) + ' · ' + done + ' / ' + (job.milestones || []).length +
        ' adım' + (job.deadline ? ' · son ' + when(job.deadline) : ''), acts);
    });
    pair.appendChild(SpeS.box('Uzun işler', (rows.length ? rows : ['Henüz uzun iş yok. Yeni iş ekranından başlat.']).concat([noticeLine()])));
    var side = [];
    var card = resumeCard(status().resume_card);
    if (card) side.push(card);
    var classic = st.tasks.map(function (t) {
      var cancel = SpeS.button('İptal et', function () { write('cancel_task', [t.id], 'Görev iptal edildi.').then(readJobs); });
      cancel.disabled = !(t.status === 'running' || t.status === 'pending');
      return unit(t.title || t.name || t.id, t.status || '', cancel);
    });
    side.push(SpeS.box('Arka plan görevleri', classic.length ? classic : ['Arka planda görev yok.']));
    var col = SpeS.el('div', 'box-stack');
    side.forEach(function (b) { col.appendChild(b); });
    pair.appendChild(col);
    scene.appendChild(pair);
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
        SpeS.call('chat_select', [card.conversation_id], { write: true }).then(function () { SpeS.route('chat'); });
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
  function meter(label, left, reset) {
    var wrap = SpeS.el('div', 'meter');
    wrap.appendChild(SpeS.el('span', 'muted', label + ' · ' + (left == null ? 'Bilinmiyor' : '%' + left + ' kaldı') +
      (reset ? ' · ' + when(reset) + ' yenilenir' : '')));
    var bar = SpeS.el('progress');
    bar.max = 100; bar.value = left == null ? 0 : left;
    wrap.appendChild(bar);
    return wrap;
  }
  function renderLimits(scene) {
    var rows = SpeS.limitRows(st.limits);
    var full = rows.filter(function (r) { return r.state === 'full'; });
    scene.appendChild(!st.limits ? SpeS.signal('loading', 'Haklar okunuyor')
      : full.length ? SpeS.signal('limited', full.map(function (r) { return r.name; }).join(', ') + ' · limit doldu')
      : SpeS.signal('empty', 'Haklar yerel kayıtlardan okunur'));
    var grid = SpeS.el('div', 'triplet');
    rows.forEach(function (r, i) {
      grid.appendChild(SpeS.box(r.name, [SpeS.el('p', 'muted', r.vendor),
        meter('5 saat', r.fiveLeft, r.resetsAt), meter('Hafta', r.weekLeft, r.weekResetsAt),
        r.source === 'unavailable' || r.source === 'none' ? 'Bu sağlayıcı için yerel hak kaydı yok.' : null], 'vendor v' + i));
    });
    scene.appendChild(grid);
    var acts = SpeS.el('div', 'actions');
    acts.appendChild(SpeS.button('Yenile', readLimits));
    scene.appendChild(acts);
  }

  // ---- Ekip ----
  function readTeam() {
    return readStatus().then(function () {
      var project = SpeS.currentProject();
      return SpeS.call('agent_center_status', [project ? project.id : '']);
    }).then(function (r) { st.center = r.ok ? r.data || {} : null; rerender(); });
  }
  function teamWrite(name, args) { return write(name, args).then(readTeam); }
  function modelPicker(agent, conv) {
    var catalog = (status().models || {})[agent];
    var chosen = (conv.models || {})[agent] || {};
    if (!catalog) return [SpeS.field('Model', chosen.model || null)];
    var models = (catalog.models || []).map(function (m) { return [m.id, m.label || m.id]; });
    var current = chosen.model || catalog.default_model;
    if (current && !models.some(function (m) { return m[0] === current; })) models.unshift([current, current]);
    var efforts = (catalog.efforts || []).map(function (e) { return [e, e]; });
    var mLabel = SpeS.el('label', '', 'Model'), mSel = SpeS.el('select');
    models.forEach(function (m) { var o = SpeS.el('option', '', m[1]); o.value = m[0]; o.selected = m[0] === current; mSel.appendChild(o); });
    mLabel.appendChild(mSel);
    var eLabel = SpeS.el('label', '', 'Düşünme düzeyi'), eSel = SpeS.el('select');
    var effort = chosen.effort || catalog.default_effort;
    efforts.forEach(function (e) { var o = SpeS.el('option', '', e[1]); o.value = e[0]; o.selected = e[0] === effort; eSel.appendChild(o); });
    eLabel.appendChild(eSel);
    var apply = SpeS.button('Modeli uygula', function () {
      if (!conv.id) return;
      write('chat_set_model', [conv.id, agent, mSel.value, eSel.value], 'Model kaydedildi.').then(readTeam);
    });
    return [mLabel, eLabel, apply];
  }
  function renderTeam(scene) {
    var conv = status().active_conversation || {}, model = SpeS.treeModel(status(), []);
    scene.appendChild(SpeS.signal('empty', model.leader ? 'Lider · ' + SpeS.agentName(model.leader) + ' · ekip sürümü ' + model.version
      : 'Lider seçilmedi · yeni alt iş açılamaz'));
    var grid = SpeS.el('div', 'triplet');
    model.members.forEach(function (m, i) {
      var acts = SpeS.el('div', 'actions');
      if (m.attached && !m.leader) acts.appendChild(SpeS.button('Lider yap', function () {
        teamWrite('chat_set_team_lead', [conv.id, m.agent, model.version]);
      }));
      acts.appendChild(SpeS.button(m.attached ? 'Ekipten ayır' : 'Ekibe kat', function () {
        teamWrite('chat_set_team_member', [conv.id, m.agent, !m.attached]);
      }, m.attached ? 'risk' : 'accent'));
      grid.appendChild(SpeS.box(m.name, [SpeS.el('p', 'muted', m.provider),
        SpeS.field('Üyelik', m.leader ? 'Lider' : m.attached ? 'Ekip üyesi' : 'Serbest')].concat(modelPicker(m.agent, conv)).concat([acts]),
        'vendor v' + i));
    });
    scene.appendChild(grid);
    // Eski ajan merkezi: tek ajana doğrudan, salt okuma görevi.
    var center = st.center || {}, runs = Array.isArray(center.runs) ? center.runs.slice(0, 8) : [];
    var prompt = SpeS.el('textarea'); prompt.rows = 2; prompt.maxLength = 4000; prompt.placeholder = 'Tek ajana salt okuma görevi…';
    var pLabel = SpeS.el('label', '', 'Doğrudan görev'); pLabel.appendChild(prompt);
    var who = SpeS.el('select');
    [['codex', 'Fides'], ['antigravity', 'Eos'], ['claude', 'Fatum']].forEach(function (a) { var o = SpeS.el('option', '', a[1]); o.value = a[0]; who.appendChild(o); });
    var wLabel = SpeS.el('label', '', 'Ajan'); wLabel.appendChild(who);
    var send = SpeS.button('Gönder', function () {
      var text = prompt.value.trim(), project = SpeS.currentProject();
      if (!text) return;
      var projectId = project ? project.id : '';
      SpeS.call('agent_center_dispatch', [text, '', projectId, false, false, who.value, null, conv.id || ''], { write: true })
        .then(function (r) { if (r.ok) { prompt.value = ''; SpeS.toast('Görev gönderildi (salt okuma).'); } else notice(r.error); return readTeam(); });
    }, 'accent');
    var runRows = runs.map(function (run) {
      var cancel = SpeS.button('Durdur', function () { teamWrite('agent_center_cancel', [run.id]); });
      cancel.disabled = !(run.status === 'running' || run.status === 'queued');
      return unit((run.title || run.prompt || run.id).slice(0, 80), SpeS.agentName(run.provider) + ' · ' + (run.status || ''), cancel);
    });
    scene.appendChild(SpeS.box('Ajan merkezi', [pLabel, wLabel, send].concat(runRows.length ? runRows : ['Son çalışma yok.'])
      .concat([noticeLine()])));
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
