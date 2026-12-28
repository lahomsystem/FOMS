/** 금액 · 요율 · 날짜를 화면 글로 바꾸고, 칸에 적힌 글자를 숫자로 읽는다. */

export function won(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  const amount = Number(value);
  return Number.isFinite(amount) ? Math.round(amount).toLocaleString('ko-KR') : '—';
}

/** 100bp = 1%. 400 → "4", 350 → "3.5". */
export function ratePct(bp: unknown): string {
  if (bp === null || bp === undefined) return '';
  const value = Number(bp);
  if (!Number.isFinite(value)) return '';
  return String(Math.round(value) / 100);
}

/** 날짜와 시각이 함께 적힌 글에서 월-일만 남긴다. */
export function shortDay(at: unknown): string {
  const match = /^\d{4}-(\d{2}-\d{2})/.exec(String(at || ''));
  return match ? String(match[1]) : String(at || '');
}

/** 숫자 칸 글자 → 정수. 빈칸은 null, 숫자가 아니면 NaN. 쉼표 · 공백 · "원" 은 무시한다. */
export function parseWon(text: unknown): number | null {
  const plain = String(text ?? '').replace(/[\s,원]/g, '');
  if (!plain) return null;
  if (!/^\d+$/.test(plain)) return NaN;
  return parseInt(plain, 10);
}

/** 요율 칸 글자(%) → bp. "4" → 400, "3.5" → 350. 빈칸은 null, 틀리면 NaN. */
export function parseRateBp(text: unknown): number | null {
  const plain = String(text ?? '').replace(/[\s%]/g, '');
  if (!plain) return null;
  if (!/^\d+(\.\d{1,2})?$/.test(plain)) return NaN;
  const bp = Math.round(parseFloat(plain) * 100);
  return bp > 10000 ? NaN : bp;
}

export function monthOk(month: unknown): boolean {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(String(month || ''));
}
