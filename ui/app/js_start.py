"""İş gönderimi: iş başlatmanın tek yolu (İş alanındaki yazma kutusu kullanır).

Akış: (gerekirse yeni iş konuşması) → ``coordination_route`` (host yönlendirir) → gerekirse
``chat_send`` seçili izinle. Proje dosyası yazma veya tam yetki önce ayrı onay ister.
Sohbet alanı bu modülü çağırmaz. Önizleme ve "yalnız planla" motorda yok (IR-C02).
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
    var plan = SpeS.startPlan(o.level), cid = o.conversationId || '';
    if (!cid) {
      var created = await SpeS.call('chat_new', ['Yeni Görev', 'collaboration', o.projectId || '', 'work'], { write: true });
      if (!created.ok) return created;
      var d = created.data || {};
      cid = d.id || d.conversation_id;
    }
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

})();
"""
