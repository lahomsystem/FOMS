/**
 * 도면 마법사 — 그림이 없는 빈 시트 판정(순수 계산). 설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md.
 *
 * 빈 시트 = objects 가 배열이 아니거나 비었거나, 모든 object 가 글(type 'text')이고 앞뒤 공백 · 줄바꿈을 지운 글이
 * 자리표([SR] [EP] [DOOR] [옷봉] [마이다], wizard.js PRESETS) 가운데 하나인 시트. 제목 칸(form)은 보지 않는다.
 * 파이썬 짝 = foms/services/orders/drawing_blank_sheet.py — 같은 사례 JSON(tests/fixtures/blank_sheet_cases.json)으로 함께 시험한다.
 *
 * window.FomsBlankSheet = { isBlankSheet(sheet), PRESET_TEXTS, keep(sheets), skipNote(sheets) }
 */
(function () {
  'use strict';
  if (window.FomsBlankSheet) { return; }

  var PRESET_TEXTS = ['[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]'];
  var EDGE = /^[ \t\r\n\u00a0\u3000\ufeff]+|[ \t\r\n\u00a0\u3000\ufeff]+$/g;   // 파이썬 짝의 strip 글자와 같게

  function isPresetText(o) {
    return !!o && typeof o === 'object' && o.type === 'text' && typeof o.text === 'string' &&
      PRESET_TEXTS.indexOf(o.text.replace(EDGE, '')) >= 0;
  }

  /** 그림이 없는 빈 시트인가. 시트가 아닌 값(null 등)은 빈 시트로 보지 않는다. */
  function isBlankSheet(sheet) {
    if (!sheet || typeof sheet !== 'object' || Array.isArray(sheet)) { return false; }
    var objs = sheet.objects;
    if (!Array.isArray(objs) || !objs.length) { return true; }
    return objs.every(isPresetText);
  }

  /** 빈 시트를 뺀 목록(원래 순서 그대로). */
  function keep(sheets) {
    return (sheets || []).filter(function (s) { return !isBlankSheet(s); });
  }

  /** 빼놓은 빈 시트가 있으면 알림 글, 없으면 ''. */
  function skipNote(sheets) {
    var names = (sheets || []).filter(isBlankSheet).map(function (s) { return String(s.name || '이름 없는 시트'); });
    if (!names.length) { return ''; }
    var shown = names.slice(0, 5).join(', ') + (names.length > 5 ? ' 외' : '');
    return '그림이 없는 시트 ' + names.length + '장(' + shown + ')은 보내지 않았어요';
  }

  window.FomsBlankSheet = { isBlankSheet: isBlankSheet, PRESET_TEXTS: PRESET_TEXTS, keep: keep, skipNote: skipNote };
})();
