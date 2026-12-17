"""Yörünge fiziği: yaylı kartlar, Verlet ip, temas, kopma ve geri bağlama.

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c, design/screens/orbit.js (B2,
kullanıcı onaylı). Katsayılar ``tokens.py`` içindeki --motion-* değerleridir. Prototipteki
genel değişkenler (members, captain, stopped, panel…) ``env`` kancalarına çevrildi; fizik
yalnız görsel hedef üretir, üyelik kararı host'tan gelir. DOM'suz Node testinde ``env``
sahte nesnelerle verilir.
"""

JAVASCRIPT = r"""
(function () {
  'use strict';
  var SpeS = window.SpeS;
  var MOTION_KEYS = ('stepHz mass homeK homeD tetherK tetherD pointerK pointerD air throwMax dragSlop warning ' +
    'thresholdMin thresholdMax thresholdRatio contactK contactD restitution wall segments iterations gravity ' +
    'retention tipK tipD cutK cutD panelK panelD').split(' ');
  SpeS.motionKeys = MOTION_KEYS;
  function clamp(v, l, h) { return Math.min(h, Math.max(l, v)); }
  function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  SpeS.breakThreshold = function (P, width) { return clamp(width * P.thresholdRatio, P.thresholdMin, P.thresholdMax); };

  // env: {P, actors:[{el,i}], measure(), resize(w,h,dpr), ctx, raf(fn), caf(id), now(),
  //       small(), quiet(), light(), color(actor), panel?, hooks:{member(i), stopped(), loading(),
  //       panelOpen(), say(t), needsConfirm(i), requestLeave(i), requestJoin(i), openSeat(i),
  //       closePanel(), onDraw?(now, ms)}}
  SpeS.createOrbit = function (env) {
    var P = env.P, hooks = env.hooks, ctx = env.ctx;
    var dt = 1 / P.stepHz, N = P.segments;
    var width = 0, height = 0, hub = { x: 0, y: 0 }, radius = 0, edge = 0;
    var gesture = null, frame = 0, last = 0, effects = [], panelMotion = null, debt = 0, still = 0;
    var actors = env.actors.map(function (a, i) { return { el: a.el, i: i, x: 0, y: 0, vx: 0, vy: 0 }; });
    function reduced() { return env.quiet() || env.small(); }
    function palette() { actors.forEach(function (a) { a.color = env.color(a); }); }

    function layout() {
      if (env.hidden && env.hidden()) return;
      abortPull(); freeze();
      var m = env.measure();
      width = m.width; height = m.height; hub = m.hub; radius = m.radius;
      env.resize(width, height, m.dpr);
      edge = SpeS.breakThreshold(P, width);
      actors.forEach(function (a) {
        a.w = a.el.offsetWidth; a.h = a.el.offsetHeight; a.m = P.mass;
        a.home = { x: width * (a.i === 2 ? 0.5 : a.i ? 0.77 : 0.23),
                   y: a.i === 2 ? height - a.h / 2 - 12 : env.small() ? height * 0.51 : hub.y };
        a.length = dist(a.home, hub);
      });
      palette(); sync(true);
    }
    function spring(a, p, k, d) {
      a.vx += ((p.x - a.x) * k - a.vx * d) * dt / a.m;
      a.vy += ((p.y - a.y) * k - a.vy * d) * dt / a.m;
    }
    function integrate(a) { a.x += a.vx * dt; a.y += a.vy * dt; }
    function freeze() {
      if (frame) env.caf(frame);
      frame = last = debt = still = 0; effects = [];
      panelMotion = null;
      if (env.panel) env.panel.style.transform = '';
      actors.forEach(function (a) { a.vx = a.vy = 0; a.flight = false; a.el.classList.remove('returning'); });
    }
    function sync(instant) {
      actors.forEach(function (a) {
        var free = !!hooks.member(a.i).free;
        if (free !== a.free || instant) {
          a.free = free; a.flight = false; a.chain = null;
          if (!instant && free && !reduced() && !a.cut) {
            sever(a);
            a.vx += (a.home.x - hub.x) * 300 / a.length; a.vy += (a.home.y - hub.y) * 300 / a.length;
          }
          a.cut = false;
        }
        if (instant || reduced()) {
          a.x = a.home.x; a.y = a.home.y; a.vx = 0; a.vy = 0;
          if (free && !env.small()) a.x += a.i === 0 ? -60 : 60;
          bounds(a);
        }
      });
      tick();
    }
    function popPanel(i, rect) {
      panelMotion = null;
      if (!rect || !env.panel || reduced() || hooks.stopped()) return;
      var a = actors[i], r = env.panel.getBoundingClientRect();
      env.panel.style.transformOrigin = '50% 50%';
      panelMotion = { x: rect.left + rect.width / 2 - r.left - r.width / 2, y: rect.top + rect.height / 2 - r.top - r.height / 2,
                      vx: a.vx, vy: a.vy, m: a.m, s: Math.min(rect.width / r.width, rect.height / r.height), v: 0 };
      paintPanel(); tick();
    }
    function paintPanel() {
      if (!env.panel) return;
      var p = panelMotion;
      env.panel.style.transform = p ? 'translate3d(' + p.x + 'px,' + p.y + 'px,0) scale(' + p.s + ')' : '';
    }
    function panelStep() {
      var p = panelMotion; if (!p) return;
      spring(p, { x: 0, y: 0 }, P.panelK, P.panelD); integrate(p);
      p.v += (P.panelK * (1 - p.s) - P.panelD * p.v) * dt / p.m; p.s += dt * p.v;
      if (Math.abs(p.v) < 0.01 && Math.abs(p.s - 1) < 0.001 && Math.hypot(p.x, p.y) < 0.25 && Math.hypot(p.vx, p.vy) < 3) panelMotion = null;
    }
    // Sabit uçlar ve arada serbest Verlet düğümleri.
    function chain(l, r, sag) {
      sag = sag || 0;
      var nodes = [];
      for (var i = 0; i <= N; i++) {
        var u = i / N, x = l.x + (r.x - l.x) * u, y = l.y + (r.y - l.y) * u + sag * 4 * u * (1 - u);
        nodes.push({ x: x, y: y, ox: x, oy: y });
      }
      return nodes;
    }
    function solve(nodes, l, r, span) {
      var n = nodes.length - 1, s = Math.max(span, dist(l, r)) / n, i, p;
      nodes[0].x = l.x; nodes[0].y = l.y; nodes[n].x = r.x; nodes[n].y = r.y;
      for (i = 1; i < n; i++) {
        p = nodes[i]; var x = p.x, y = p.y;
        p.x += (x - p.ox) * P.retention; p.y += (y - p.oy) * P.retention + P.gravity * dt * dt;
        p.ox = x; p.oy = y;
      }
      for (var pass = 0; pass < P.iterations; pass++) for (var j = 1; j <= n; j++) {
        var k = pass % 2 ? n + 1 - j : j, a = nodes[k - 1], b = nodes[k], dx = b.x - a.x, dy = b.y - a.y;
        var d = Math.sqrt(dx * dx + dy * dy) || 0.001;
        var f = Math.max(0, d - s) / d * (k === 1 || k === n ? 1 : 0.5);
        if (k > 1) { a.x += dx * f; a.y += dy * f; }
        if (k < n) { b.x -= dx * f; b.y -= dy * f; }
      }
      var speed = 0;
      for (i = 1; i < n; i++) { p = nodes[i]; speed = Math.max(speed, Math.abs(p.x - p.ox), Math.abs(p.y - p.oy)); }
      return speed;
    }
    function anchor(a) {
      var k = radius * 0.94 / (dist(hub, a) || 1);
      return { x: hub.x + (a.x - hub.x) * k, y: hub.y + (a.y - hub.y) * k };
    }
    function retract(nodes, origin, color) {
      if (reduced() || !nodes) return;
      var end = nodes[nodes.length - 1];
      var tip = { x: end.x, y: end.y, ox: end.ox, oy: end.oy, m: 0.6, vx: 0, vy: 0 };
      tip.vx = (tip.x - tip.ox) / dt; tip.vy = (tip.y - tip.oy) / dt - 120;
      effects.push({ nodes: nodes, origin: origin, tip: tip, color: color, age: 0 });
    }
    function copy(p) { return { x: p.x, y: p.y, ox: p.ox, oy: p.oy }; }
    function sever(a) {
      var end = anchor(a), c = a.chain || chain(end, a);
      retract(c.slice(0, N / 2 + 1).map(copy), end, a.color);
      retract(c.slice(N / 2).reverse(), a, a.color);
      a.chain = null; a.cut = true;
    }
    function strain(a, x, y) {
      // İçeri bastırmak ipi germesin. Yanal çekiş ve dışa uzama bileşenleri.
      var u = (a.home.x - hub.x) / a.length, v = (a.home.y - hub.y) / a.length;
      return Math.hypot(Math.max(0, x * u + y * v), x * v - y * u) / edge;
    }
    function bounds(a) {
      var x = clamp(a.x, a.w / 2 + 2, width - a.w / 2 - 2), y = clamp(a.y, a.h / 2 + 2, height - a.h / 2 - 2);
      if ((a.x - x) * a.vx > 0) a.vx *= -P.wall;
      if ((a.y - y) * a.vy > 0) a.vy *= -P.wall;
      a.x = x; a.y = y;
    }
    // Eksen hizalı kartlarda en küçük ayırma ekseni. Hız darbesi ve temas yayı.
    function contact(a, b) {
      var dx = b.x - a.x, dy = b.y - a.y;
      var x = (a.w + b.w) / 2 + 4 - Math.abs(dx), y = (a.h + b.h) / 2 + 4 - Math.abs(dy);
      if (x <= 0 || y <= 0) return;
      var trapped = b.m === Infinity && (a.y < b.y ? b.y - b.h / 2 : height - b.y - b.h / 2) < a.h + 8;
      var axis = trapped || x < y ? 'x' : 'y', v = 'v' + axis, n = b[axis] >= a[axis] ? 1 : -1, depth = Math.min(x, y);
      var wa = (gesture && gesture.a === a ? 0.25 : 1) / a.m, wb = (gesture && gesture.a === b ? 0.25 : 1) / b.m;
      var dv = (b[v] - a[v]) * n;
      var impulse = dv < 0 ? Math.min(-2 * dv, Math.max(-(1 + P.restitution) * dv, (P.contactK * depth - P.contactD * dv) * dt)) : 0;
      a[axis] -= n * depth * wa / (wa + wb); b[axis] += n * depth * wb / (wa + wb);
      a[v] -= n * impulse * wa / (wa + wb); b[v] += n * impulse * wb / (wa + wb);
    }
    function contacts() {
      var core = { x: hub.x, y: hub.y, vx: 0, vy: 0, m: Infinity, w: radius * 2, h: radius * 2 };
      for (var k = 0; k < 5; k++) {
        for (var i = 0; i < actors.length; i++) {
          var a = actors[i]; contact(a, core);
          for (var j = i + 1; j < actors.length; j++) contact(a, actors[j]);
          bounds(a);
        }
      }
    }
    function step() {
      panelStep();
      var g = gesture;
      if (g && g.link) { spring(g.tip, g.pointer, P.tipK, P.tipD); integrate(g.tip); }
      actors.forEach(function (a) {
        if (g && g.a === a && g.drag && !g.link) spring(a, g.target, P.pointerK, P.pointerD);
        else if (a.free) { var drag = Math.exp(-dt * P.air); a.vx *= drag; a.vy *= drag; }
        else {
          spring(a, a.home, P.homeK, P.homeD);
          var len = dist(hub, a) || 1, x = (a.x - hub.x) / len, y = (a.y - hub.y) / len;
          var force = P.tetherK * Math.max(0, len - a.length) + P.tetherD * (a.vx * x + a.vy * y);
          a.vx -= x * force * dt / a.m; a.vy -= y * force * dt / a.m;
        }
        integrate(a);
        if (a.flight && hooks.panelOpen()) a.flight = false;
        if (a.flight && strain(a, a.x - a.home.x, a.y - a.home.y) >= 1) {
          a.flight = false; sever(a); hooks.requestLeave(a.i); a.cut = false;
        }
      });
      contacts();
      var change = 0;
      actors.forEach(function (a) {
        var start = anchor(a);
        if (!a.free && !a.cut) {
          if (!a.chain) a.chain = chain(start, a, Math.min(22, Math.abs(a.x - start.x) * 0.09));
          change = Math.max(change, solve(a.chain, start, a, a.length - radius * 0.94 + 4));
        }
        if (!a.free && dist(a, a.home) < 1 && Math.hypot(a.vx, a.vy) < 4) a.el.classList.remove('returning');
      });
      if (g && g.link) change = Math.max(change, solve(g.chain, g.a, g.tip, dist(g.a, g.tip) + 9));
      effects.forEach(function (f) {
        spring(f.tip, f.origin, P.cutK, P.cutD); integrate(f.tip); f.age += dt;
        solve(f.nodes, f.origin, f.tip, dist(f.origin, f.tip) + 2);
      });
      effects = effects.filter(function (f) { return f.age < 0.36; });
      return change;
    }
    function stroke(nodes, color, weight, alpha) {
      if (alpha === undefined) alpha = 1;
      ctx.beginPath(); ctx.moveTo(nodes[0].x, nodes[0].y);
      for (var i = 1; i < nodes.length - 1; i++) {
        var a = nodes[i], b = nodes[i + 1]; ctx.quadraticCurveTo(a.x, a.y, (a.x + b.x) / 2, (a.y + b.y) / 2);
      }
      var end = nodes[nodes.length - 1];
      ctx.lineTo(end.x, end.y);
      ctx.strokeStyle = color; ctx.lineCap = 'round';
      ctx.lineWidth = weight * 4; ctx.globalAlpha = 0.085 * alpha; ctx.stroke();
      ctx.lineWidth = weight; ctx.globalAlpha = alpha; ctx.stroke(); ctx.globalAlpha = 1;
    }
    function paint() {
      ctx.clearRect(0, 0, width, height);
      var g = gesture;
      actors.forEach(function (a) {
        a.el.style.transform = 'translate3d(' + (a.x - a.w / 2) + 'px,' + (a.y - a.h / 2) + 'px,0)';
        if (a.free || a.cut) return;
        var t = Math.min(1, g && g.a === a ? g.force : strain(a, a.x - a.home.x, a.y - a.home.y));
        var socket = anchor(a);
        stroke(a.chain || [socket, a], t >= P.warning ? (env.light() ? '#a05200' : '#ffda87') : a.color, 2.4 - 1.55 * t, 0.9);
        ctx.fillStyle = a.color; ctx.beginPath(); ctx.arc(socket.x, socket.y, 3, 0, Math.PI * 2); ctx.fill();
      });
      effects.forEach(function (f) { stroke(f.nodes, f.color, 1.75, 1 - f.age / 0.36); });
      if (g && g.link) {
        stroke(reduced() ? [g.a, g.pointer] : g.chain, g.a.color, 2.4);
        ctx.fillStyle = g.a.color; ctx.beginPath(); ctx.arc(g.tip.x, g.tip.y, 5, 0, Math.PI * 2); ctx.fill();
      }
      paintPanel();
    }
    function tick() {
      still = 0;
      if (reduced() || hooks.stopped()) { paint(); return; }
      if (!frame) frame = env.raf(draw);
    }
    function draw(now) {
      var began = env.now();
      frame = 0;
      debt = Math.min(dt * 6, debt + (last ? Math.max(0, now - last) / 1000 : dt * 2)); last = now;
      var before = actors.map(function (a) { return { x: a.x, y: a.y }; });
      var change = 0, steps = 0;
      while (debt >= dt) { change = Math.max(change, step()); debt -= dt; steps++; }
      paint();
      if (steps) {
        var moving = actors.some(function (a, i) { return dist(a, before[i]) > 0.04; });
        var pulling = gesture && gesture.link && dist(gesture.tip, gesture.pointer) > 0.2;
        still = moving || pulling || panelMotion || effects.length || change > 0.04 ? 0 : still + steps;
      }
      if (still >= 18) {
        actors.forEach(function (a) { a.vx = a.vy = 0; a.flight = false; a.el.classList.remove('returning'); });
        last = debt = 0;
      } else if (!frame) frame = env.raf(draw);
      if (hooks.onDraw) hooks.onDraw(now, env.now() - began);
    }
    function clearPull() {
      var a = gesture.a, id = gesture.id; gesture = null;
      a.el.classList.remove('tight', 'held', 'broken');
      if (env.onLinkEnd) env.onLinkEnd();
      if (a.el.hasPointerCapture && a.el.hasPointerCapture(id)) a.el.releasePointerCapture(id);
      hooks.say('');
    }
    function abortPull() {
      actors.forEach(function (a) { a.flight = false; });
      var g = gesture; if (!g) return;
      if (reduced()) { g.a.x = g.origin.x; g.a.y = g.origin.y; }
      g.a.cut = false; g.a.vx = g.a.vy = 0; g.a.el.ignoreClick = true;
      clearPull(); tick();
    }
    function aim(e) {
      var g = gesture; if (!g || g.id !== e.pointerId) return;
      var a = g.a, now = e.timeStamp, x = e.clientX - g.left, y = e.clientY - g.top;
      if (g.link) {
        g.pointer = { x: x, y: y }; if (reduced()) { g.tip.x = x; g.tip.y = y; }
        g.hit = dist(hub, g.pointer) <= radius;
        if (env.onLinkOver) env.onLinkOver(g.hit);
        tick(); return;
      }
      var dx = x - g.start.x, dy = y - g.start.y;
      if (!g.drag && Math.hypot(dx, dy) < P.dragSlop) return;
      g.drag = true;
      if (x !== g.pointer.x || y !== g.pointer.y) {
        var ms = Math.max(8, now - g.time);
        var mix = ms > 85 ? 1 : 0.68;
        g.vx += (1000 * (x - g.pointer.x) / ms - g.vx) * mix; g.vy += (1000 * (y - g.pointer.y) / ms - g.vy) * mix;
        g.time = now; g.pointer = { x: x, y: y };
      }
      g.target = { x: g.origin.x + dx, y: g.origin.y + dy };
      if (!a.free && !a.cut) {
        g.force = strain(a, g.target.x - a.home.x, g.target.y - a.home.y);
        if (g.force >= 1) { sever(a); a.el.classList.add('broken'); }
        var warning = g.force >= P.warning;
        a.el.classList.toggle('tight', warning && !a.cut);
        var level = a.cut ? 2 : warning ? 1 : 0;
        if (level !== g.level) {
          g.level = level;
          hooks.say(['Dışa veya yana çekerek ayır', 'İp gerildi · Biraz daha çekersen ayrılır',
                     hooks.needsConfirm(a.i) ? 'İp koptu · Bırakınca onay istenir' : 'İp koptu · Bırakınca ayrılır'][level] + ' · Esc ile vazgeç');
        }
      }
      if (reduced()) { a.x = g.target.x; a.y = g.target.y; bounds(a); contacts(); }
      tick();
    }
    function release(e) {
      if (!gesture || gesture.id !== e.pointerId) return;
      aim(e);
      var g = gesture, a = g.a;
      a.el.ignoreClick = g.drag || g.link;
      clearPull();
      if (g.link) {
        if (g.hit) hooks.requestJoin(a.i);
        else { retract(g.chain, a, a.color); hooks.say('Bağlantı kurulmadı. Ajan serbest.'); }
      } else if (g.drag) {
        if (!reduced()) {
          var gain = Math.min(1, P.throwMax / (Math.hypot(g.vx, g.vy) || 1)) * clamp(1 - (e.timeStamp - g.time) / 85, 0, 1);
          // Kısa savuruşta yayın birikmiş enerjisini hıza ekle; konum düzeltmesi sınırlı.
          ['x', 'y'].forEach(function (axis) { a[axis] += clamp(g.target[axis] - a[axis], -35, 35); });
          bounds(a); contacts();
          var preload = Math.sqrt(P.pointerK / a.m) * 0.8;
          a.vx = g.vx * gain + clamp(g.target.x - a.x, -60, 60) * preload;
          a.vy = g.vy * gain + clamp(g.target.y - a.y, -60, 60) * preload;
          var cap = Math.min(1, P.throwMax / (Math.hypot(a.vx, a.vy) || 1));
          a.vx *= cap; a.vy *= cap;
          a.flight = !a.free && !a.cut && Math.hypot(a.vx, a.vy) > 100;
        }
        if (a.cut) { hooks.requestLeave(a.i); a.cut = false; }
        if (reduced()) sync(true);
      }
      tick();
    }
    function pointerDown(a, e, origin) {
      a.el.ignoreClick = false;
      if (hooks.loading() || env.small() || gesture || !e.isPrimary || hooks.stopped() || (e.button !== 0 && e.button !== 2)) return;
      var link = e.button === 2;
      if (link && !a.free) { hooks.say('Ajan zaten ekipte.'); return; }
      if (hooks.member(a.i).pending) return;
      actors.forEach(function (o) { o.flight = false; });
      hooks.closePanel();
      if (a.el.focus) a.el.focus({ preventScroll: true });
      try { if (a.el.setPointerCapture) a.el.setPointerCapture(e.pointerId); } catch (err) { /* yakalama yoksa da sürer */ }
      var start = { x: e.clientX - origin.left, y: e.clientY - origin.top }, from = { x: a.x, y: a.y };
      gesture = { id: e.pointerId, a: a, link: link, left: origin.left, top: origin.top, start: start, pointer: start,
                  origin: from, target: from, force: 0, time: e.timeStamp, vx: 0, vy: 0 };
      a.el.classList.add('held');
      if (link) {
        gesture.tip = { x: from.x, y: from.y, m: 1, vx: 0, vy: 0 }; gesture.chain = chain(a, a);
        if (env.onLinkStart) env.onLinkStart();
        aim(e);
      }
    }
    // Tarayıcıda kart olaylarını bağlar; Node testleri çağırmaz.
    function bind(spaceRect) {
      actors.forEach(function (a) {
        var el = a.el;
        el.addEventListener('contextmenu', function (e) { e.preventDefault(); });
        el.addEventListener('click', function (e) {
          if (e.detail && el.ignoreClick) { el.ignoreClick = false; return; }
          if (!gesture) hooks.openSeat(a.i);
        });
        el.addEventListener('pointerdown', function (e) { pointerDown(a, e, spaceRect()); });
        el.addEventListener('pointermove', aim);
        el.addEventListener('pointerup', release);
        ['pointercancel', 'lostpointercapture'].forEach(function (type) {
          el.addEventListener(type, function (e) { if (gesture && gesture.id === e.pointerId) abortPull(); });
        });
      });
    }
    return {
      layout: layout, sync: sync, freeze: freeze, abortPull: abortPull, tick: tick, popPanel: popPanel,
      palette: palette, bind: bind, pointerDown: pointerDown, aim: aim, release: release,
      actors: actors, holding: function () { return !!gesture; }, running: function () { return !!frame; },
      edge: function () { return edge; }
    };
  };
})();
"""
