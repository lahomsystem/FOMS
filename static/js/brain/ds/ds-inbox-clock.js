/**
 * 새 승인 대기 화면 — 카드를 '본 시간' 시계(설계 글 docs/specs/2026-11-29-brain-card-polish_SPEC.md 1단계 1).
 *
 * - 카드가 화면에 반 넘게 보이고(카드가 화면보다 크면 화면 반을 덮어도) 창이 앞에 있을 때만 센다(IntersectionObserver ·
 *   visibilitychange). 여러 장이 보이면 가장 많이 보이는 한 장에만 센다(합이 실제로 본 시간과 같게). 똑같이 보이면 손이 간
 *   카드(마우스가 올라갔거나 칸을 누른 카드)에 세고, 손이 간 카드가 없으면 세던 카드를 그대로 센다.
 * - 카드 키가 바뀌면(거절 칸 열기) 보이는 정도를 다시 잰다(ResizeObserver).
 * - 제안 번호로 기억한다 — 결정 뒤 목록을 다시 그려도 그 카드의 시계는 이어 간다. IntersectionObserver 가 없으면 처음 그린
 *   때부터 잰다. 화면에는 시계를 보이지 않는다.
 * FOMS_DS_INBOX_CLOCK = { watch(node, id), ms(id), done(id), make(now) } — make 는 순수 시계(node 시험 — module.exports).
 */
(function (root) {
  'use strict';

  /** 순수 시계 — now() 로 시각을 읽는다. see(id, 보이는 정도 — 0 이면 안 보임) · point(손이 간 id) · wake(창이 앞에 있나) · ms(id) · forget(id). */
  function make(now) {
    var spent = {};
    var seen = {};
    var current = null;
    var pointed = null;
    var since = 0;
    var awake = true;

    function stop() {
      if (current === null) return;
      spent[current] = (spent[current] || 0) + Math.max(0, now() - since);
      current = null;
    }

    function settle() {
      var best = null;
      var top = 0;
      if (awake && pointed !== null && seen[pointed] > 0) best = pointed;  // 손이 간 카드가 보이면 그 카드
      else if (awake) {
        Object.keys(seen).forEach(function (id) {
          if (seen[id] > top || (seen[id] === top && id === current)) { top = seen[id]; best = id; }  // 같으면 세던 카드
        });
      }
      if (best === current) return;
      stop();
      if (best !== null) { current = best; since = now(); }
    }

    return {
      see: function (id, amount) {
        var key = String(id);
        if (amount > 0) seen[key] = amount; else delete seen[key];
        settle();
      },
      point: function (id) { pointed = String(id); settle(); },
      wake: function (on) { awake = !!on; settle(); },
      forget: function (id) {
        var key = String(id);
        delete seen[key];
        if (pointed === key) pointed = null;
        settle();
      },
      ms: function (id) {
        var key = String(id);
        var total = (spent[key] || 0) + (key === current ? Math.max(0, now() - since) : 0);
        return Math.round(total);
      }
    };
  }

  var api = { make: make };
  var win = typeof window !== 'undefined' ? window : null;
  var doc = typeof document !== 'undefined' ? document : (win && win.document);
  if (win && doc) {
    var now = function () { return win.performance && win.performance.now ? win.performance.now() : Date.now(); };
    var clock = make(now);
    var nodes = {};
    var first = {};
    var Observer = win.IntersectionObserver;
    var io = Observer ? new Observer(function (entries) {
      var half = (win.innerHeight || 0) / 2;
      entries.forEach(function (entry) {
        var id = entry.target.getAttribute('data-ds-clock');
        if (nodes[id] !== entry.target) return;  // 다시 그려 버린 옛 카드
        var height = entry.intersectionRect ? entry.intersectionRect.height : 0;
        var enough = entry.isIntersecting && (entry.intersectionRatio > 0.5 || (half > 0 && height >= half));
        clock.see(id, enough ? (height || entry.intersectionRatio) : 0);
      });
    }, { threshold: [0, 0.25, 0.5, 0.75, 1] }) : null;
    // 카드 키가 바뀌면 다시 잰다 — 비율 단계를 안 넘으면 IntersectionObserver 는 알려 주지 않는다(다시 지켜보면 새로 잰다).
    var ro = io && win.ResizeObserver ? new win.ResizeObserver(function (entries) {
      entries.forEach(function (entry) {
        if (nodes[entry.target.getAttribute('data-ds-clock')] !== entry.target) return;
        io.unobserve(entry.target);
        io.observe(entry.target);
      });
    }) : null;
    var hand = function (event) {
      var card = event.target && event.target.closest ? event.target.closest('[data-ds-clock]') : null;
      if (card && nodes[card.getAttribute('data-ds-clock')] === card) clock.point(card.getAttribute('data-ds-clock'));
    };
    if (doc.addEventListener) {
      doc.addEventListener('visibilitychange', function () { clock.wake(doc.visibilityState !== 'hidden'); });
      doc.addEventListener('pointerover', hand, { passive: true });
      doc.addEventListener('focusin', hand);
    }
    api.watch = function (node, id) {
      var key = String(id);
      if (io && nodes[key] && nodes[key] !== node) { io.unobserve(nodes[key]); if (ro) ro.unobserve(nodes[key]); }
      nodes[key] = node;
      node.setAttribute('data-ds-clock', key);
      if (io) io.observe(node);
      if (ro) ro.observe(node);
      else if (!Object.prototype.hasOwnProperty.call(first, key)) first[key] = now();
    };
    /** 잰 밀리초(못 쟀으면 0 — 보내는 쪽이 싣지 않는다). */
    api.ms = function (id) {
      var key = String(id);
      if (io) return clock.ms(key);
      return Object.prototype.hasOwnProperty.call(first, key) ? Math.max(0, Math.round(now() - first[key])) : 0;
    };
    /** 정한 카드 — 더는 세지 않는다. */
    api.done = function (id) {
      var key = String(id);
      if (io && nodes[key]) io.unobserve(nodes[key]);
      if (ro && nodes[key]) ro.unobserve(nodes[key]);
      delete nodes[key];
      clock.forget(key);
    };
  }
  root.FOMS_DS_INBOX_CLOCK = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
