/**
 * 정산 대시보드 · 탭 "설치 시공비" — 숫자 칸에 1000 단위 쉼표 찍기.
 *
 * 금액 칸에서 치는 동안 50000 → 50,000 으로 바뀐다. 숫자 · 점 말고 다른 글자는 걸러 내고(붙여넣기도 같다),
 * 커서는 치던 자리에 그대로 둔다. 소수(자수 2.4)는 점 앞쪽에만 쉼표를 넣고 뒤쪽은 친 그대로 둔다.
 * 칸 값을 읽을 때는 P.numValue(칸)(정수) 또는 core 의 P.parseWon · P.parseNum — 셋 다 쉼표를 뺀다.
 * core.js 의 P.input('num', …) 이 칸을 만들 때 P.numBind 를 불러 준다(core 보다 먼저 싣는다).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};

  /** 글자 → 쉼표 넣은 글자. 숫자 · 점 말고는 버리고, 점은 첫 하나만 남긴다. 숫자가 없으면 빈 글자. */
  P.numFormat = function (text) {
    var t = String(text == null ? '' : text).replace(/[^\d.]/g, '');
    var dot = t.indexOf('.');
    var head = dot < 0 ? t : t.slice(0, dot);
    var tail = dot < 0 ? '' : '.' + t.slice(dot + 1).replace(/\./g, '');
    head = head.replace(/^0+(?=\d)/, '').replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return head + tail;
  };

  /** 칸 값 → 쉼표를 뺀 정수. 비었거나 숫자가 하나도 없으면 null. (정수 칸용 — 소수 칸은 P.parseNum) */
  P.numValue = function (input) {
    var t = String(input && input.value != null ? input.value : '').replace(/\D/g, '');
    return t ? parseInt(t, 10) : null;
  };

  function onType(e) {
    var i = e.target, v = i.value, pos = i.selectionStart;
    var out = P.numFormat(v);
    if (out === v) return;
    var keep = String(pos == null ? v : v.slice(0, pos)).replace(/[^\d.]/g, '').length, n = 0, at = 0;
    i.value = out;
    while (at < out.length && n < keep) { if (/[\d.]/.test(out.charAt(at))) n += 1; at += 1; }   // 치던 자리 앞의 숫자 개수를 세어 그 뒤에 커서를 둔다
    try { i.setSelectionRange(at, at); } catch (err) { /* 숫자 칸이 아니면 커서를 못 옮긴다 — 값은 이미 맞다 */ }
  }

  /** 칸 하나를 쉼표 칸으로 만든다 — 처음 값도 쉼표로 바꾸고, 칠 때마다 다시 맞춘다. */
  P.numBind = function (input) {
    input.value = P.numFormat(input.value);
    input.addEventListener('input', onType);
    return input;
  };
  /** 코드에서 칸 값을 바꿀 때(선택 · 되돌리기). */
  P.numSet = function (input, value) {
    input.value = P.numFormat(value);
    return input;
  };

  P.num = true;
})();
