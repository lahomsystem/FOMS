/**
 * 출고 시공자 칸 이름판 — '별도 시공' 묶음 (설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §8.1 '이름판',
 * 목업 docs/design/mockups/shipment-separate-install-count.html ② 배정).
 * 이름판 본체(tablet-ship-assign.js — PC · 태블릿 공용)가 JS 300줄 래칫에 걸려 묶음 그리기 · 줄 세우기를 여기로 뗐다.
 * 자료 = 이름판 자료(data-ship-people)의 사람마다 붙은 sep(종류 열쇠 partner · outsource — foms/services/shipment/tablet_day_sheet.py).
 * - 시공 줄: "우리 시공자" 판 아래 "별도 시공 · 고르면 그 품목 자수가 빠져요" 묶음(제품별 시공자 목업 글). 이름마다 종류 배지 + "n건"
 *   (별도 이름은 건수만 센다).
 * - AS 줄: 묶음을 안 보인다(사장님 2026-12-03 답 §2.1-8 "지금처럼 'AS n'"). 그 줄에 이미 든 별도 이름만 우리 판에 남겨 뺄 수 있게 한다
 *   (시공 줄이 AS 기사를 숨기되 이미 든 이름은 보이는 것과 같은 규칙).
 * - 고르면 우리 이름이 앞에 오게 줄을 세워 저장한다(order — 묶음 열쇠 = 첫 우리 이름).
 * 고르기 · 저장 · 다시 받기는 본체가 그대로 한다(묶음 단추도 data-ship-name 을 달아 본체의 누름 처리를 탄다).
 * 실리는 곳 = js_chains/shipment-entry.html(본체 앞). 이 파일이 없으면 본체는 지금처럼 한 판에 모두 그린다.
 */
(function () {
  'use strict';
  if (window.FomsShipAssignSep) return;

  // 종류 배지 글 — 서버 KIND_LABELS(foms/services/shipment/separate_install.py)와 같은 글. 열쇠는 data-sep-kind 로만 싣는다.
  var KIND_LABELS = { partner: '협력사 시공', outsource: '외주 시공' };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function nameOf(p) { return String(p && p.name != null ? p.name : '').trim(); }
  function isSep(p) { return !!(p && p.sep); }

  /**
   * 우리 판(본체 그리드)에 보일 사람인가 — 별도 이름은 묶음으로 옮긴다. AS 줄은 묶음이 없으니 그 줄에 이미 든 별도 이름만 남긴다.
   * @param {Object} p 이름판 자료 한 사람
   * @param {Array<string>} on 그 줄에 지금 든 이름
   * @param {boolean} isAs AS 줄인가
   * @returns {boolean}
   */
  function inMain(p, on, isAs) {
    return !isSep(p) || (isAs && on.indexOf(nameOf(p)) >= 0);
  }

  /**
   * '별도 시공' 묶음 HTML — AS 줄이거나 별도 이름이 없으면 빈 글.
   * @param {Array<Object>} people 이름판 자료
   * @param {Array<string>} on 그 줄에 지금 든 이름
   * @param {boolean} isAs AS 줄인가
   * @returns {string}
   */
  function groupHtml(people, on, isAs) {
    var list = isAs ? [] : (people || []).filter(isSep);
    if (!list.length) return '';
    return '<div class="foms-ship-names__sub foms-ship-names__sub--sep">별도 시공 <small>고르면 그 품목 자수가 빠져요</small></div>' +
      '<div class="foms-ship-names__grid foms-ship-names__grid--sep">' + list.map(function (p) {
        var isOn = on.indexOf(nameOf(p)) >= 0;
        var label = KIND_LABELS[p.sep] || '';
        return '<button type="button" class="foms-ship-names__nb foms-ship-names__nb--sep' + (isOn ? ' is-on' : '') +
          '" data-ship-name="' + esc(nameOf(p)) + '" data-ship-color="' + esc(p.color_index) + '" aria-pressed="' +
          (isOn ? 'true' : 'false') + '"><b>' + esc(nameOf(p)) + '</b><span class="foms-ship-names__k">' +
          (label ? '<span class="ship-sep-kb" data-sep-kind="' + esc(p.sep) + '">' + esc(label) + '</span>' : '') +
          '<small>' + esc(Math.max(0, Number(p.count) || 0)) + '건</small></span></button>';
      }).join('') + '</div>';
  }

  /**
   * 우리 판 위 머리 "우리 시공자 · 12-03 건수 · 자수"(목업 ②) — 별도 묶음이 보일 때만(두 판을 가른다).
   * @returns {string}
   */
  function ourHeadHtml() {
    var cfg = document.getElementById('shipment-dashboard-config');
    var day = String((cfg && cfg.getAttribute('data-selected-date')) || '');
    return '<div class="foms-ship-names__sub foms-ship-names__sub--our">우리 시공자 <small>' +
      (/^\d{4}-\d{2}-\d{2}$/.test(day) ? esc(day.slice(5)) + ' ' : '') + '건수 · 자수</small></div>';
  }

  /**
   * 열린 이름판에 묶음을 그린다(본체 renderGrid 뒤에 부른다 — 누를 때마다 다시 그린다).
   * @param {HTMLElement} pop 열린 이름판
   * @param {Array<Object>} people 이름판 자료
   * @param {Array<string>} on 그 줄에 지금 든 이름
   * @param {boolean} isAs AS 줄인가
   */
  function render(pop, people, on, isAs) {
    var grid = pop && pop.querySelector('.foms-ship-names__grid');
    if (!grid) return;
    var html = groupHtml(people, on, isAs);
    var head = pop.querySelector('[data-ship-our-head]');
    var box = pop.querySelector('[data-ship-sep-group]');
    if (!html) {
      if (head) head.remove();
      if (box) box.remove();
      return;
    }
    if (!head) {
      head = document.createElement('div');
      head.setAttribute('data-ship-our-head', '');
      grid.before(head);
      head.innerHTML = ourHeadHtml();
    }
    if (!box) {
      box = document.createElement('div');
      box.setAttribute('data-ship-sep-group', '');
      grid.after(box);
    }
    box.innerHTML = html;
  }

  /**
   * 저장할 이름 줄 — 우리 이름을 앞에, 별도 이름을 뒤에(각자 고른 차례 그대로).
   * @param {Array<string>} names 그 줄의 이름
   * @param {Array<Object>} people 이름판 자료
   * @returns {Array<string>}
   */
  function order(names, people) {
    var sep = {};
    (people || []).forEach(function (p) { if (isSep(p)) sep[nameOf(p)] = true; });
    return names.filter(function (n) { return !sep[n]; }).concat(names.filter(function (n) { return sep[n]; }));
  }

  window.FomsShipAssignSep = { inMain: inMain, groupHtml: groupHtml, render: render, order: order };
})();
