/**
 * 그림이 없는 빈 시트를 가린다. 올린 것이 없거나 자재 자리표 글만 있으면 빈 시트다. 제목 칸은 보지 않는다.
 * 서버의 `drawing_blank_sheet` 도 같은 규칙으로 가리며, 둘은 `tests/fixtures/blank_sheet_cases.json` 으로 함께 시험한다.
 */

export const PRESET_TEXTS = ['[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]'];
const EDGE = /^[ \t\r\n\u00a0\u3000\ufeff]+|[ \t\r\n\u00a0\u3000\ufeff]+$/g; // 서버가 앞뒤에서 지우는 글자와 같게

function isPresetText(o: unknown): boolean {
  if (!o || typeof o !== 'object') { return false; }
  const { type, text } = o as { type?: unknown; text?: unknown };
  return type === 'text' && typeof text === 'string' && PRESET_TEXTS.indexOf(text.replace(EDGE, '')) >= 0;
}

/** 그림이 없는 빈 시트인가. 시트가 아닌 값(null 등)은 빈 시트로 보지 않는다. */
export function isBlankSheet(sheet: unknown): boolean {
  if (!sheet || typeof sheet !== 'object' || Array.isArray(sheet)) { return false; }
  const objs = (sheet as { objects?: unknown }).objects;
  if (!Array.isArray(objs) || !objs.length) { return true; }
  return objs.every(isPresetText);
}

/** 빈 시트를 뺀 목록(원래 순서 그대로). */
export function keep<T>(sheets: readonly T[] | null | undefined): T[] {
  return (sheets || []).filter(function (s) { return !isBlankSheet(s); });
}

/** 빼놓은 빈 시트가 있으면 알림 글, 없으면 ''. */
export function skipNote(sheets: readonly { name?: string }[] | null | undefined): string {
  const names = (sheets || []).filter(isBlankSheet).map(function (s) { return String(s.name || '이름 없는 시트'); });
  if (!names.length) { return ''; }
  const shown = names.slice(0, 5).join(', ') + (names.length > 5 ? ' 외' : '');
  return '그림이 없는 시트 ' + names.length + '장(' + shown + ')은 보내지 않았어요';
}
