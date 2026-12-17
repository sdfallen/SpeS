"""Yeni iş ekranı: isteği iş yoluna gönderir; iş başlatmanın tek yeri.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js start, flows.md 2).
Akış: yeni iş konuşması → ``coordination_route`` (host yönlendirir) → gerekirse
``chat_send`` seçili izinle. Proje dosyası yazma veya tam yetki önce ayrı onay ister.
Önizleme ve "yalnız planla" kararı motorda yok (IR-C02); bu ekran onları uydurmaz.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var LEVELS = [['read-only', 'Salt okuma'], ['project', 'Proje'], ['full', 'Tam Yetki']];

  SpeS.startPlan = function (level) {
    level = level === 'project' || level === 'full' ? level : 'read-only';
    var write = level !== 'read-only';
    return { level: level, write: write, confirm: !write ? '' : level === 'full'
      ? 'Bu iş için TAM sistem erişimi verilsin mi? Ajan proje dışındaki dosyalara da erişebilir. Yazma öncesi proje checkpoint’i alınır; bu bütün bilgisayarın yedeği değildir.'
      : 'Bu iş için proje dosyalarını değiştirme yetkisi verilsin mi? Önce checkpoint alınır.' };
  };
  // Host'un yönlendirme sonucunu sahibi olan ekrana çevirir; yeni karar üretmez.
  SpeS.routeOutcome = function (d) {
    d = d || {};
    if (!d.handled) return { send: true };
    if (d.diagnostics_repair) return { screen: 'repair', text: 'Onarım planı hazırlandı.' };
    if (d.diagnostics_started || d.diagnostics_cancelled || d.diagnostics_status || d.diagnostics_knowledge)
      return { screen: 'inspect', text: 'İstek Tanılama ekranında sürüyor.' };
    if (d.natural_started || d.desktop_help || d.continuation_status)
      return { screen: 'desktop', text: 'İstek Masaüstü ekranında sürüyor.' };
    if (d.permission_status) return { text: String(d.permission_status) };
    return { text: d.stopped ? 'Durdurma isteği iletildi.' : 'Talimat iletildi; yetki kapsamı değişmedi.' };
  };
  SpeS.startWork = async function (o) {
    var plan = SpeS.startPlan(o.level);
    var created = await SpeS.call('chat_new', ['Yeni Görev', 'collaboration', o.projectId || '', 'work'], { write: true });
    if (!created.ok) return created;
    var d = created.data || {}, cid = d.id || d.conversation_id;
    if (!cid) return { ok: false, error: 'İş konuşması açılamadı', error_code: 'no_conversation' };
    var routed = await SpeS.call('coordination_route', [o.text, cid, o.projectId || '', o.models || {}, plan.level, 'collaboration'],
                                 { write: true });
    if (!routed.ok) return routed;
    var outcome = SpeS.routeOutcome(routed.data);
    if (!outcome.send) return { ok: true, outcome: outcome, conversationId: cid };
    var level = routed.data && routed.data.intent === 'conversation' ? 'read-only' : plan.level;
    var write = level !== 'read-only';
    var sent = await SpeS.call('chat_send', [o.text, 'collaboration', cid, write, write, level, plan.level,
                                             o.requestId || SpeS.requestId('chat_send')], { write: true });
    if (!sent.ok) return sent;
    return { ok: true, outcome: outcome, conversationId: cid, data: sent.data };
  };

  var st = { text: '', level: 'project', busy: false, result: null };
  function models() {
    var m = ((SpeS.state.status || {}).active_conversation || {}).models;
    return m && typeof m === 'object' ? m : {};
  }
  function run() {
    var text = st.text.trim(), project = SpeS.currentProject();
    if (!text || st.busy) return;
    var plan = SpeS.startPlan(st.level);
    if (plan.write && !project) { st.result = { error: 'Dosya yazan bir iş için önce bir proje seç.' }; SpeS.rerender('start'); return; }
    var go = function () {
      st.busy = true; st.result = null;
      SpeS.rerender('start');
      SpeS.startWork({ text: text, level: plan.level, projectId: project ? project.id : '', models: models() }).then(function (r) {
        st.busy = false;
        if (!r.ok) { st.result = { error: r.error }; SpeS.rerender('start'); return; }
        st.text = '';
        var out = r.outcome || {};
        if (out.screen) { SpeS.toast(out.text); SpeS.route(out.screen); return; }
        if (out.send) { SpeS.toast('İş konuşması açıldı. Ekip isteği değerlendiriyor.'); SpeS.route('chat'); return; }
        st.result = { text: out.text };
        SpeS.rerender('start');
      });
    };
    if (plan.confirm) SpeS.confirm('Yetki onayı', [plan.confirm], 'Yetki ver', go);
    else go();
  }
  function render(scene) {
    var params = SpeS.state.params;
    if (params && typeof params.text === 'string' && params.text.trim()) { st.text = params.text; SpeS.state.params = null; }
    var project = SpeS.currentProject();
    var pair = SpeS.el('div', 'pair');
    var goalLabel = SpeS.el('label', '', 'İşin hedefi');
    var goal = SpeS.el('textarea');
    goal.rows = 4; goal.maxLength = 4000; goal.value = st.text;
    goal.placeholder = 'Örneğin: Oyuna gece modunu ekle ve testleri geçir';
    goal.addEventListener('input', function () { st.text = goal.value; });
    goal.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); run(); } });
    goalLabel.appendChild(goal);
    var levelLabel = SpeS.el('label', '', 'Yetki üst sınırı'), level = SpeS.el('select');
    LEVELS.forEach(function (l) {
      var o = SpeS.el('option', '', l[1]); o.value = l[0]; if (l[0] === st.level) o.selected = true; level.appendChild(o);
    });
    level.addEventListener('change', function () { st.level = level.value; st.result = null; });
    levelLabel.appendChild(level);
    var where = SpeS.el('div', 'actions');
    var projectBtn = SpeS.button(project ? 'Proje · ' + (project.name || 'Proje') : 'Proje seç', null);
    projectBtn.dataset.go = 'projects';
    where.appendChild(projectBtn);
    var teamBtn = SpeS.button('Ekip ve modeller', null); teamBtn.dataset.go = 'team'; where.appendChild(teamBtn);
    var acts = SpeS.el('div', 'actions');
    var start = SpeS.button(st.busy ? 'Değerlendiriliyor…' : 'İşi başlat', run, 'accent');
    start.disabled = st.busy;
    acts.appendChild(start);
    pair.appendChild(SpeS.box('Tek cümle', [goalLabel, levelLabel, where, acts]));
    var side;
    if (st.busy) side = SpeS.box('Değerlendiriliyor', [SpeS.signal('running', 'İstek SpeS yönlendiricisinden geçiyor'),
      'Sonuç gelene kadar yeni istek gönderilmez.']);
    else if (st.result && st.result.error) side = SpeS.box('Başlatılamadı', [SpeS.signal('error', st.result.error),
      'Aynı istek kendiliğinden tekrar gönderilmedi.']);
    else if (st.result) side = SpeS.box('Sonuç', [SpeS.signal('empty', st.result.text)]);
    else {
      var stamp = SpeS.el('div', 'stamp');
      stamp.appendChild(SpeS.el('span', '', 'NASIL İLERLER'));
      stamp.appendChild(SpeS.el('strong', '', 'İsteğini yaz, yetkiyi seç'));
      stamp.appendChild(SpeS.el('p', 'muted', 'SpeS isteği yönlendirir. Dosya yazan işler için önce onayın alınır. ' +
        'Ekip planı iş konuşmasında, görevler İş ağacında görünür.'));
      side = SpeS.box('Nasıl ilerler?', [stamp]);
    }
    pair.appendChild(side);
    scene.appendChild(pair);
    if (!st.busy) goal.focus({ preventScroll: true });
  }
  SpeS.register('start', {
    render: render,
    refresh: function () {
      return SpeS.call('chat_status', []).then(function (r) {
        if (r.ok) SpeS.state.status = r.data || {};
        if (!st.busy) SpeS.rerender('start');
      });
    }
  });
  SpeS.on('stop', function () { st.busy = false; if (SpeS.state.screen === 'start') SpeS.rerender('start'); });
})();
"""
