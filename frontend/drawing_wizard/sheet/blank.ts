// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 시트 — blank-sheet. */

export const PRESET_TEXTS = ['[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]'];
const EDGE = /^[ \t\r\n\u00a0\u3000\ufeff]+|[ \t\r\n\u00a0\u3000\ufeff]+$/g; // 파이썬 짝의 strip 글자와 같게

function isPresetText(o) {
  return !!o && typeof o === 'object' && o.type === 'text' && typeof o.text === 'string' &&
    PRESET_TEXTS.indexOf(o.text.replace(EDGE, '')) >= 0;
}

/** 그림이 없는 빈 시트인가. 시트가 아닌 값(null 등)은 빈 시트로 보지 않는다. */
export function isBlankSheet(sheet) {
  if (!sheet || typeof sheet !== 'object' || Array.isArray(sheet)) { return false; }
  const objs = sheet.objects;
  if (!Array.isArray(objs) || !objs.length) { return true; }
  return objs.every(isPresetText);
}

/** 빈 시트를 뺀 목록(원래 순서 그대로). */
export function keep(sheets) {
  return (sheets || []).filter(function (s) { return !isBlankSheet(s); });
}

/** 빼놓은 빈 시트가 있으면 알림 글, 없으면 ''. */
export function skipNote(sheets) {
  const names = (sheets || []).filter(isBlankSheet).map(function (s) { return String(s.name || '이름 없는 시트'); });
  if (!names.length) { return ''; }
  const shown = names.slice(0, 5).join(', ') + (names.length > 5 ? ' 외' : '');
  return '그림이 없는 시트 ' + names.length + '장(' + shown + ')은 보내지 않았어요';
}
