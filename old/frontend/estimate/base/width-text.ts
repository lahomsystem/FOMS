/** 가로(mm) 칸에 적은 글을 읽고 보여 준다. 서버도 같은 규칙으로 읽는다. */

import { formatNumber, numberOrZero } from './numbers';
import type { BaseComponent } from './types';

export interface ResolvedWidth {
  widthInput: string;
  widthMm: number;
}

/** `1200+800` · `5700,4512` 는 더하고 `5700(2402+1864)` 의 괄호 안은 뺀다. 읽을 숫자가 없으면 0. */
export function evalSpecWidthMm(value: unknown): number {
  if (value == null) return 0;
  const terms = String(value).trim().replace(/\([^)]*\)/g, '').split(/[+,]/);
  let total = 0;
  for (const term of terms) {
    const [digits] = /[\d.]+/.exec(term) ?? [];
    // 점만 있는 항은 숫자가 아니다.
    if (digits) total += parseFloat(digits) || 0;
  }
  return total;
}

export function resolveBaseWidthFromInput(raw: unknown): ResolvedWidth {
  const widthInput = String(raw ?? '').trim();
  return { widthInput, widthMm: Math.round(evalSpecWidthMm(widthInput)) };
}

function hasTerms(text: string): boolean {
  return text.includes('+') || text.includes(',');
}

/** 여러 항을 더한 가로는 적은 글과 합을 함께 보여 준다. */
export function formatBaseWidthDisplay(component: Pick<BaseComponent, 'widthMm' | 'widthInput'> | null | undefined): string {
  const width = numberOrZero(component?.widthMm);
  if (width <= 0) return '';
  const raw = String(component?.widthInput || '').trim();
  return hasTerms(raw) ? `${raw} (${formatNumber(width)}mm)` : `${formatNumber(width)}mm`;
}

function previewOf({ widthInput, widthMm }: ResolvedWidth): { text: string; wrong: boolean } {
  if (!widthInput) return { text: '', wrong: false };
  if (widthMm <= 0) return { text: '가로(mm) 형식을 확인하세요', wrong: true };
  return { text: hasTerms(widthInput) ? `= ${formatNumber(widthMm)}mm` : '', wrong: false };
}

/** 가로 칸 아래에 합을 보여 주거나 잘못 적었다고 알린다. */
export function updateBaseWidthPreview(row: Element | null): void {
  const input = row?.querySelector<HTMLInputElement>('.base-width-input');
  const preview = row?.querySelector('.base-width-preview');
  if (!input || !preview) return;
  const { text, wrong } = previewOf(resolveBaseWidthFromInput(input.value));
  preview.textContent = text;
  preview.classList.toggle('text-danger', wrong);
}
