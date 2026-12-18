"""Ekip ve iş görünüm modeli (saf; Node'da sınanır).

``chat_status`` (ekip, lider, sürüm) ve ``job_list`` (görevler, teslimler, ayrılma) verisinden
ekranın kullandığı modeli kurar. Yeşil "Doğrulandı" yalnız SpeS'in kendi testiyle; ajan raporu
ve denetçi kabulü tek başına sayacı artırmaz. DOM'a dokunmaz.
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
  // Liste ve panel başlığı için hedefin ilk cümlesi; tam hedef panelde ayrıca gösterilir.
  SpeS.jobTitle = function (goal) {
    // Geriye bakan düzenli ifade kullanılmaz (eski WebKit'te tüm betiği durdurur).
    var text = String(goal || '').trim(), cut = text.search(/[.!?]\s|\n/);
    var first = cut === -1 ? text : text.slice(0, text.charAt(cut) === '\n' ? cut : cut + 1);
    return first.length > 90 ? first.slice(0, 89).trimEnd() + '…' : first;
  };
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
             job: job, title: job ? (SpeS.jobTitle(job.goal) || 'İş') : (conv.title || 'İş ağacı'), tasks: tasks, deliveries: deliveries,
             members: members, counts: { verified: verified, total: tasks.length },
             events: (conv.team_events || []).map(function (e) { return { kind: e.kind, agent: e.agent, at: e.at }; }),
             jobEvents: job ? (job.events || []) : [] };
  };

})();
"""
