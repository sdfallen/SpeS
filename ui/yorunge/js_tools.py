"""Araç ekranları: Masaüstü, Tanılama, Onarım, Önizleme.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c (pages.js desktop/inspect/repair/preview,
flows.md 6-7, CONTRACT.md bağlama sınırları). Pencere seçimi her başlatmada son taramayla
karşılaştırılır; kimlik değiştiyse girdi verilmez. Operatörü bırakmak ve doğal görevi
durdurmak ayrı kapsamlardır. İnceleme izni yalnız host'un verdiği görev/istek/sürüm/etki
kimlikleriyle verilir. Onarım yalnız host "verified" derse başarılı görünür. Önizleme
çerçevesi aynı köken izni olmadan yalıtılır; sohbet değişince yükleme nesli iptal olur.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;

  SpeS.targetStillValid = function (handle, scan) {
    if (handle === '' || handle == null) return false;
    return (scan || []).some(function (w) { return String(w.handle) === String(handle); });
  };
  SpeS.scopeBinding = function (job, conversationId) {
    var task = job && job.chat_task, request = task && task.pending_permission;
    if (!task || task.state !== 'awaiting_permission' || !request || !conversationId || task.conversation_id !== conversationId ||
        typeof task.task_id !== 'string' || !task.task_id || typeof request.request_id !== 'string' || !request.request_id ||
        !Number.isSafeInteger(request.generation) || request.generation < 0 ||
        typeof request.effect !== 'string' || !request.effect) return null;
    return Object.freeze({ taskId: task.task_id, requestId: request.request_id, generation: request.generation,
                           effect: request.effect, conversationId: conversationId, jobId: String(job.id) });
  };
  SpeS.repairVerdict = function (result) {
    var state = result && result.state;
    if (state === 'verified') return { tone: 'yes', text: 'Onarım doğrulandı (SHA-256).' };
    if (state === 'unchanged') return { tone: '', text: 'Onarılacak fark yok.' };
    return { tone: 'no', text: 'Onarım doğrulanmadı.' };
  };
  SpeS.previewGate = function () {
    var gen = 0, owner = '';
    return { next: function (cid) { gen += 1; owner = cid; return gen; },
             current: function (g, cid) { return g === gen && cid === owner; } };
  };
  SpeS.safeImage = function (file) {
    var mime = String((file && file.mime) || '');
    return /^image\/(png|jpeg|gif|webp|bmp)$/.test(mime) && file.data ? 'data:' + mime + ';base64,' + file.data : null;
  };

  var st = { task: null, natural: null, coordination: null, operator: null, windows: [], target: '', notice: '',
             diag: null, diagPoll: 0, plan: null, repairResult: null, preview: null, result: null, file: null, url: '',
             frame: null, poll: 0 };
  var gate = SpeS.previewGate();
  function notice(t) { st.notice = String(t || ''); }
  function noticeLine() { return st.notice ? SpeS.el('p', 'muted', st.notice) : null; }
  function conv() { return ((SpeS.state.status || {}).active_conversation) || {}; }
  function rerender() { ['desktop', 'inspect', 'repair', 'preview'].forEach(function (k) { SpeS.rerender(k); }); }
  function unit(title, sub, control) {
    var row = SpeS.el('div', 'unit'), info = SpeS.el('div');
    info.appendChild(SpeS.el('strong', '', title));
    if (sub) info.appendChild(SpeS.el('p', 'muted', sub));
    row.appendChild(info);
    if (control) row.appendChild(control);
    return row;
  }
  function actions(list) { var row = SpeS.el('div', 'actions'); list.forEach(function (b) { if (b) row.appendChild(b); }); return row; }
  function readStatus() { return SpeS.call('chat_status', []).then(function (r) { if (r.ok) SpeS.state.status = r.data || {}; return r; }); }

  // ---- Masaüstü ----
  function readDesktop() {
    return Promise.all([SpeS.call('desktop_task_status', []), SpeS.call('natural_status', []), SpeS.call('desktop_operator_status', []),
                        SpeS.call('coordination_status', [])]).then(function (r) {
      st.task = r[0].ok ? r[0].data : null;
      SpeS.state.desktopStopRef = st.task && st.task.stop_ref ? st.task.stop_ref : '';
      st.natural = r[1].ok ? r[1].data : null;
      st.operator = r[2].ok ? r[2].data : null;
      st.coordination = r[3].ok ? r[3].data : null;
      var run = (st.operator && st.operator.run) || {};
      var busy = (st.natural && st.natural.active) || (st.operator && st.operator.session && st.operator.session.active) ||
        ['running', 'starting', 'cancelling'].indexOf(run.status) !== -1;
      if (busy && !st.poll) st.poll = setInterval(function () { if (!document.hidden) readDesktop(); }, 1500);
      if (!busy && st.poll) { clearInterval(st.poll); st.poll = 0; }
      rerender();
    });
  }
  function scanWindows() {
    return SpeS.call('desktop_operator_windows', []).then(function (r) {
      if (!r.ok) { notice(r.error); rerender(); return r; }
      st.windows = Array.isArray(r.data) ? r.data : [];
      if (!SpeS.targetStillValid(st.target, st.windows)) st.target = '';
      notice(st.windows.length ? 'Pencereyi seç; görev için ayrıca izin istenir.' : 'Açık pencere bulunamadı.');
      rerender();
      return r;
    });
  }
  function startOperator(provider, prompt) {
    var handle = st.target;
    // Taze tarama: seçilen pencere kaybolduysa eski onay yeni hedefe uygulanmaz.
    scanWindows().then(function () {
      if (!SpeS.targetStillValid(handle, st.windows)) { notice('Pencere kimliği değişti. Yeniden seç; girdi verilmedi.'); rerender(); return; }
      var models = (conv().models || {})[provider] || {};
      var lines = [SpeS.field('Pencere', (st.windows.filter(function (w) { return String(w.handle) === String(handle); })[0] || {}).title),
        'Seçili pencereye ekran okuma ve sınırlı klavye/fare izni verilir. Görüntüler seçili model sağlayıcısına gönderilir. Dosya yazma yetkisi verilmez.'];
      if (provider === 'antigravity') lines.push('Antigravity Windows istemcisi katı dosya/terminal sandbox garantisi vermez; köprü yalnız pencere girdisini sınırlar.');
      SpeS.confirm('Masaüstü kontrol izni', lines, 'İzin ver ve başlat', function () {
        SpeS.call('desktop_operator_start', [provider, handle, prompt, models.model || '', models.effort || '', true], { write: true })
          .then(function (r) { if (!r.ok) notice(r.error); return readDesktop(); });
      });
    });
  }
  function renderDesktop(scene) {
    var task = st.task || {}, natural = st.natural || {}, op = st.operator || {}, run = op.run || {};
    var active = op.session && op.session.active;
    scene.appendChild(!st.task ? SpeS.signal('loading', 'Masaüstü durumu okunuyor')
      : natural.pending ? SpeS.signal('awaiting_approval', 'Uygulama izni bekleniyor')
      : task.code === 'active' || task.code === 'preparing' || active ? SpeS.signal('running', task.label || 'Kontrol açık')
      : SpeS.signal('empty', task.label || 'Masaüstü görevi yok'));
    var pair = SpeS.el('div', 'pair');
    var stopTask = task.stop_ref ? SpeS.button('Görevi durdur', function () {
      SpeS.call('desktop_task_stop', [task.stop_ref]).then(function (r) { if (!r.ok) notice(r.error); return readDesktop(); });
    }, 'risk') : null;
    var goInbox = natural.pending ? SpeS.button('İzni incele', function () { SpeS.route('inbox'); }, 'accent') : null;
    pair.appendChild(SpeS.box('Doğal görev', [SpeS.field('Durum', task.label), SpeS.field('Ayrıntı', task.detail),
      task.conversation_id && task.conversation_id !== conv().id ? 'Başka bir sohbetin görevi.' : null,
      SpeS.field('Koordinasyon', st.coordination && st.coordination.active ? 'Etkin' : 'Etkin değil'),
      actions([goInbox, stopTask])]));
    var select = SpeS.el('select');
    var none = SpeS.el('option', '', st.windows.length ? 'Pencere seç' : 'Önce pencereleri tara'); none.value = ''; select.appendChild(none);
    st.windows.forEach(function (w) {
      var o = SpeS.el('option', '', String(w.title || 'Pencere') + ' · PID ' + w.pid);
      o.value = String(w.handle); o.selected = String(w.handle) === String(st.target); select.appendChild(o);
    });
    select.addEventListener('change', function () { st.target = select.value; });
    var sLabel = SpeS.el('label', '', 'Hedef pencere'); sLabel.appendChild(select);
    var who = SpeS.el('select');
    [['codex', 'Fides'], ['antigravity', 'Eos']].forEach(function (a) { var o = SpeS.el('option', '', a[1]); o.value = a[0]; who.appendChild(o); });
    var wLabel = SpeS.el('label', '', 'Operatör'); wLabel.appendChild(who);
    var prompt = SpeS.el('textarea'); prompt.rows = 2; prompt.maxLength = 2000; prompt.placeholder = 'Bu pencerede ne yapılsın?';
    var pLabel = SpeS.el('label', '', 'Görev'); pLabel.appendChild(prompt);
    var start = SpeS.button('İzin iste', function () {
      if (!st.target || !prompt.value.trim()) { notice('Önce pencere seç ve görevi yaz.'); rerender(); return; }
      startOperator(who.value, prompt.value.trim());
    }, 'accent');
    start.disabled = !!active;
    var release = SpeS.button('Kontrolü bırak', function () {
      SpeS.call('desktop_operator_stop', []).then(function () { return readDesktop(); });
    }, 'risk');
    release.disabled = !active && ['running', 'starting'].indexOf(run.status) === -1;
    pair.appendChild(SpeS.box('Tek pencere operatörü', [
      SpeS.field('Oturum', (active ? 'Kontrol açık' : 'Kontrol kapalı') + (run.status ? ' · ' + run.status : '')),
      run.result ? SpeS.field('Sonuç', run.result) : null,
      (run.errors || []).length ? SpeS.field('Hata', run.errors.join(' · ')) : null,
      actions([SpeS.button('Pencereleri tara', scanWindows)]), sLabel, wLabel, pLabel, actions([start, release]), noticeLine()]));
    scene.appendChild(pair);
  }

  // ---- Tanılama ----
  function readDiag(jobId) {
    return SpeS.call('diagnostics_status', [jobId || (st.diag && st.diag.id) || null]).then(function (r) {
      if (r.ok) st.diag = r.data || null; else notice(r.error);
      var running = st.diag && (st.diag.state === 'running' || st.diag.state === 'queued');
      if (running && !st.diagPoll) st.diagPoll = setInterval(function () { readDiag(); }, 1500);
      if (!running && st.diagPoll) { clearInterval(st.diagPoll); st.diagPoll = 0; }
      rerender();
    });
  }
  function renderInspect(scene) {
    var d = st.diag;
    var running = d && (d.state === 'running' || d.state === 'queued');
    scene.appendChild(!d ? SpeS.signal('empty', 'İnceleme başlatılmadı')
      : running ? SpeS.signal('running', d.message || 'İnceleme sürüyor' + (d.progress != null ? ' · %' + d.progress : ''))
      : d.state === 'failed' ? SpeS.signal('error', d.message || 'İnceleme tamamlanamadı')
      : d.state === 'cancelled' ? SpeS.signal('stopped', 'İnceleme durdu')
      : SpeS.signal(d.chat_task && d.chat_task.state === 'awaiting_permission' ? 'awaiting_approval' : 'empty', d.message || 'İnceleme bitti'));
    var pair = SpeS.el('div', 'pair');
    var rea = SpeS.el('input'); rea.type = 'checkbox'; rea.checked = true;
    var reaLabel = SpeS.el('label', ''); reaLabel.appendChild(rea); reaLabel.appendChild(document.createTextNode(' REA ile derin inceleme'));
    var startBtn = SpeS.button('Taramayı başlat', function () {
      SpeS.call('diagnostics_start', [rea.checked], { write: true }).then(function (r) {
        if (!r.ok) { notice(r.error); rerender(); return; }
        st.diag = r.data || null; readDiag(st.diag && st.diag.id);
      });
    }, 'accent');
    startBtn.disabled = !!running;
    var cancel = running ? SpeS.button('İptal', function () {
      SpeS.call('diagnostics_cancel', [d.id]).then(function (r) { if (!r.ok) notice(r.error); return readDiag(d.id); });
    }, 'risk') : null;
    var bound = d ? SpeS.scopeBinding(d, conv().id) : null;
    var scope = null;
    if (bound) {
      var request = d.chat_task.pending_permission;
      var answer = function (granted) {
        SpeS.call('investigation_grant_scope', [bound.taskId, bound.requestId, bound.generation, bound.effect, granted, bound.conversationId],
                  { write: true }).then(function (r) { if (!r.ok) notice(r.error); return readDiag(bound.jobId); });
      };
      scope = SpeS.box('İnceleme için ek izin', [SpeS.field('Neden', request.reason || 'Kararını bekliyor.'), SpeS.field('Kapsam', bound.effect),
        actions([SpeS.button('Bu kapsam için izin ver', function () { answer(true); }, 'accent'), SpeS.button('İzin verme', function () { answer(false); })])]);
    }
    pair.appendChild(SpeS.box('İnceleme', [reaLabel, actions([startBtn, cancel]), scope, noticeLine()]));
    var checks = d && Array.isArray(d.checks) ? d.checks : [];
    var rows = checks.slice(0, 60).map(function (c) {
      var tone = c.status === 'ok' || c.status === 'pass' ? 'yes' : c.status === 'warn' ? 'warn' : c.status === 'fail' || c.status === 'blocked' ? 'no' : '';
      return unit(String(c.title || c.label || c.id || 'Bulgu'), String(c.summary || c.summary_tr || c.detail || ''),
                  SpeS.el('span', 'proof ' + tone, String(c.status || 'bilinmiyor')));
    });
    pair.appendChild(SpeS.box('Bulgular', (rows.length ? rows : ['Henüz bulgu yok.']).concat(
      d && (d.limitations || []).length ? [SpeS.field('Sınırlar', d.limitations.join(' · '))] : [])
      .concat([actions([(function () { var b = SpeS.button('Onarım', null); b.dataset.go = 'repair'; return b; })()])])));
    scene.appendChild(pair);
  }

  // ---- Onarım ----
  function lines(text) { return String(text || '').split(/\r?\n/).map(function (s) { return s.trim(); }).filter(Boolean); }
  function readRepair() { return readStatus().then(rerender); }
  function renderRepair(scene) {
    var summary = (SpeS.state.status || {}).repair_plan;
    var verdict = st.repairResult ? SpeS.repairVerdict(st.repairResult) : null;
    scene.appendChild(verdict ? SpeS.signal(verdict.tone === 'yes' ? 'verified' : verdict.tone === 'no' ? 'error' : 'empty', verdict.text,
      verdict.tone === 'yes' ? { summary: 'SpeS doğrulaması' } : null)
      : st.plan ? SpeS.signal('awaiting_approval', 'Paket onarım planı onayını bekliyor')
      : SpeS.signal('empty', summary ? 'Kayıtlı test planı var' : 'Kayıtlı plan yok'));
    var pair = SpeS.el('div', 'pair');
    // Paket onarımı (sağlam referans paketten kaynak geri yükleme).
    var pkg = [];
    if (!st.plan) pkg.push(actions([SpeS.button('Onarım planı hazırla', function () {
      SpeS.call('diagnostics_prepare_repair', [], { write: true }).then(function (r) {
        if (!r.ok) notice(r.error); else st.plan = r.data || null; st.repairResult = null; rerender();
      });
    }, 'accent')]));
    else {
      pkg.push(SpeS.field('Plan', st.plan.message || st.plan.id));
      pkg.push(SpeS.field('Dosyalar', (st.plan.files || []).length + ' dosya'));
      pkg.push(actions([SpeS.button('Onarımı uygula', function () {
        SpeS.confirm('Onarım uygulansın mı?', ['Kaynaklar önce yedeklenir, sonra referanstan geri yüklenir ve SHA-256 ile doğrulanır.'], 'Uygula', function () {
          SpeS.call('diagnostics_apply_repair', [st.plan.id], { write: true }).then(function (r) {
            st.repairResult = r.ok ? r.data || {} : { state: 'failed', message: r.error };
            if (r.ok && st.repairResult.message) notice(st.repairResult.message); else if (!r.ok) notice(r.error);
            st.plan = null; rerender();
          });
        });
      }, 'accent'), SpeS.button('Taslağı at', function () {
        SpeS.call('diagnostics_discard_repair', []).then(function () { st.plan = null; rerender(); });
      })]));
    }
    pair.appendChild(SpeS.box('Paket onarımı', pkg.concat([noticeLine()])));
    // Test planı: ajanın onarımı belirtilen testlerle sınanır.
    var tests = SpeS.el('textarea'); tests.rows = 3; tests.placeholder = 'tests/test_ornek.py';
    var tl = SpeS.el('label', '', 'Test dosyaları (satır başına bir)'); tl.appendChild(tests);
    var support = SpeS.el('textarea'); support.rows = 2;
    var sl = SpeS.el('label', '', 'Destek dosyaları'); sl.appendChild(support);
    var expected = SpeS.el('input'); expected.type = 'number'; expected.min = 1; expected.value = 1;
    var el = SpeS.el('label', '', 'En az test sayısı'); el.appendChild(expected);
    var max = SpeS.el('select'); [1, 2, 3].forEach(function (n) { var o = SpeS.el('option', '', String(n)); o.value = n; max.appendChild(o); });
    var ml = SpeS.el('label', '', 'En çok onarım'); ml.appendChild(max);
    var prov = SpeS.el('select'); [['codex', 'Fides'], ['antigravity', 'Eos']].forEach(function (a) { var o = SpeS.el('option', '', a[1]); o.value = a[0]; prov.appendChild(o); });
    var pl = SpeS.el('label', '', 'Ajan'); pl.appendChild(prov);
    var previewBtn = SpeS.button('Planı önizle', function () {
      var values = { conversation_id: conv().id || '', provider: prov.value, test_files: lines(tests.value), support_files: lines(support.value),
                     expected_tests: Math.round(Number(expected.value)), python_executable: null, max_repairs: Number(max.value),
                     python_site_packages: null };
      if (!values.test_files.length || !(values.expected_tests >= 1)) { notice('En az bir test dosyası ve test sayısı gir.'); rerender(); return; }
      SpeS.call('repair_plan_preview', [values]).then(function (r) {
        if (!r.ok || !r.data || !r.data.preview_id) { notice(r.error || 'Önizleme alınamadı'); st.preview = null; }
        else st.preview = r.data;
        rerender();
      });
    });
    var planBox = [pl, tl, sl, el, ml, actions([previewBtn])];
    if (st.preview) {
      planBox.push(SpeS.field('Önizleme', (st.preview.files || []).length + ' dosya · en az ' + st.preview.expected_tests + ' test'));
      planBox.push(actions([SpeS.button('Planı kaydet', function () {
        SpeS.call('repair_plan_register', [st.preview.preview_id, true], { write: true }).then(function (r) {
          if (!r.ok) notice(r.error); else SpeS.toast('Test planı kaydedildi.');
          st.preview = null; return readRepair();
        });
      }, 'accent')]));
    }
    if (summary) planBox.push(actions([SpeS.button('Kaydı kaldır', function () {
      SpeS.call('repair_plan_clear', [conv().id || ''], { write: true }).then(function (r) { if (!r.ok) notice(r.error); return readRepair(); });
    })]));
    pair.appendChild(SpeS.box('Test planı', planBox));
    scene.appendChild(pair);
  }

  // ---- Önizleme ----
  function readPreview() {
    var cid = conv().id || '';
    var g = gate.next(cid);
    st.file = null; st.frame = null;
    return SpeS.call('panel_result', [cid]).then(function (r) {
      if (!gate.current(g, cid)) return;
      st.result = r.ok ? r.data || {} : null;
      if (!r.ok) notice(r.error);
      rerender();
    });
  }
  function openFile(scope, path, batch) {
    var cid = conv().id || '', g = gate.next(cid);
    SpeS.call('panel_read', [cid, scope, path, batch || '']).then(function (r) {
      if (!gate.current(g, cid)) return;
      st.file = r.ok ? r.data : { kind: 'error', text: r.error };
      st.frame = null;
      rerender();
    });
  }
  function openUrl(raw) {
    var cid = conv().id || '', g = gate.next(cid);
    SpeS.call('preview_check_url', [raw]).then(function (r) {
      if (!r.ok) { notice(r.error); rerender(); return null; }
      var url = typeof r.data === 'string' ? r.data : (r.data && r.data.url) || raw;
      return SpeS.call('preview_frame_policy', [url]).then(function (p) {
        if (!gate.current(g, cid)) return;
        var policy = p.ok ? (typeof p.data === 'string' ? p.data : (p.data && (p.data.policy || p.data.state))) : 'unreachable';
        st.url = url;
        st.frame = policy === 'allowed' ? url : null;
        notice(policy === 'allowed' ? '' : policy === 'blocked' ? 'Bu sayfa SpeS içinde açılamaz; ayrı pencerede aç.' : 'Adrese ulaşılamadı.');
        rerender();
      });
    });
  }
  function renderPreview(scene) {
    var res = st.result || {}, files = Array.isArray(res.project) ? res.project : [];
    var attachments = Array.isArray(res.attachments) ? res.attachments : [];
    scene.appendChild(!st.result ? SpeS.signal('loading', 'Dosya listesi okunuyor')
      : files.length || attachments.length ? SpeS.signal('empty', files.length + ' ürün dosyası · ' + attachments.length + ' ek')
      : SpeS.signal('empty', 'Henüz bir çıktı yok'));
    var pair = SpeS.el('div', 'pair');
    var list = files.slice(0, 80).map(function (f) { return unit(String(f), 'Proje', SpeS.button('Görüntüle', function () { openFile('project', f); })); })
      .concat(attachments.slice(0, 40).map(function (a) {
        return unit(String(a.name || a.path), 'Ek', SpeS.button('Görüntüle', function () { openFile('attachment', a.path, a.batch); }));
      }));
    var url = SpeS.el('input'); url.value = st.url || (res.open && res.open.kind === 'web' ? res.open.url : ''); url.placeholder = 'http://127.0.0.1:5173';
    var ul = SpeS.el('label', '', 'Yerel adres'); ul.appendChild(url);
    var acts = actions([SpeS.button('Adresi denetle', function () { openUrl(url.value.trim()); }, 'accent'),
      SpeS.button('Ayrı önizleme', function () {
        SpeS.call('preview_open_window', [url.value.trim()]).then(function (r) { if (!r.ok) { notice(r.error); rerender(); } });
      }),
      SpeS.button('Tarayıcıda aç', function () {
        SpeS.call('open_external', [url.value.trim()]).then(function (r) { if (!r.ok) { notice(r.error); rerender(); } });
      })]);
    pair.appendChild(SpeS.box('İş ürünleri', (list.length ? list : ['Bu sohbette ürün dosyası yok.']).concat([ul, acts, noticeLine()])));
    var view = [];
    if (st.frame) {
      var frame = SpeS.el('iframe');
      frame.setAttribute('sandbox', 'allow-scripts allow-forms');
      frame.setAttribute('referrerpolicy', 'no-referrer');
      frame.src = st.frame;
      frame.style.cssText = 'width:100%;min-height:420px;border:1px solid var(--color-edge);border-radius:14px;background:#fff';
      view.push(frame);
    } else if (st.file) {
      var f = st.file;
      if (f.kind === 'image' && SpeS.safeImage(f)) {
        var img = SpeS.el('img'); img.alt = String(f.name || ''); img.src = SpeS.safeImage(f); img.style.maxWidth = '100%';
        view.push(img);
      } else if (f.kind === 'text') {
        var pre = SpeS.el('pre', '', f.text + (f.truncated ? '\n…' : ''));
        pre.style.cssText = 'white-space:pre-wrap;max-height:420px;overflow:auto;font:13px var(--font-code)';
        view.push(SpeS.field('Dosya', f.name)); view.push(pre);
      } else if (Array.isArray(f.entries)) {
        view.push(SpeS.field('Klasör', f.name));
        f.entries.slice(0, 100).forEach(function (e) { view.push(SpeS.el('p', 'muted', String(e.name || e.path || e))); });
      } else view.push(f.kind === 'error' ? f.text : 'Bu dosya önizlenemiyor.');
    } else view.push('Bir dosya veya yerel adres seç.');
    pair.appendChild(SpeS.box('Görünüm', view));
    scene.appendChild(pair);
  }

  function stopDesk() { clearInterval(st.poll); st.poll = 0; }
  SpeS.register('desktop', { render: renderDesktop, refresh: readDesktop, leave: stopDesk });
  SpeS.register('inspect', { render: renderInspect, refresh: function () { return readDiag(); },
                             leave: function () { clearInterval(st.diagPoll); st.diagPoll = 0; } });
  SpeS.register('repair', { render: renderRepair, refresh: readRepair });
  SpeS.register('preview', { render: renderPreview, refresh: function () { return readStatus().then(readPreview); },
                             leave: function () { gate.next(''); st.frame = null; } });
  // Sohbet değişirse açık önizleme nesli düşer.
  SpeS.on('status', function () { if (SpeS.state.screen !== 'preview') { gate.next(''); st.frame = null; st.file = null; } });
  SpeS.on('stop', function () { stopDesk(); if (SpeS.state.screen === 'desktop') readDesktop(); });
})();
"""
