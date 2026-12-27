/** 서버가 작업 시트에 심어 둔 공정 자료와, 공정 칸 아래의 안내 글. */

import { safeJsonParse } from '../lib/dom';

const HOLDER = 'data-foms-sheet-parts';

export const PART_NAMES: Record<string, string> = { cut: '재단', edge: '엣지', assemble: '조립', inspect: '검수' };
export const PART_ORDER = ['cut', 'edge', 'assemble', 'inspect'];

interface PartState {
  done?: boolean;
  /** 도면 카드로 작업한 파트. */
  uses_cards?: boolean;
  left_n?: number;
  total_n?: number;
}

export interface StepData {
  parts?: Record<string, PartState | undefined>;
  sheets?: number;
  fix?: unknown;
  /** 도면마다 완료해야 하는 주문이면 그 안내 글. */
  per_sheet?: string;
}

const holderOf = (page: Element): Element | null => (page.hasAttribute(HOLDER) ? page : page.querySelector(`[${HOLDER}]`));

export const readSteps = (page: Element): StepData | null => (
  safeJsonParse<StepData | null>(holderOf(page)?.getAttribute(HOLDER), null));

/** 저장한 뒤 서버가 새로 준 자료로 바꿔 심는다. 심어 둔 자료가 없는 화면이면 하지 않고 false 를 준다. */
export function updateSteps(page: Element, { parts, sheets, fix, per_sheet: perSheet }: StepData): boolean {
  const steps = readSteps(page);
  if (!steps || !parts) return false;
  steps.parts = parts;
  if (sheets != null) steps.sheets = sheets;
  if (fix) steps.fix = fix;
  else delete steps.fix;
  if (perSheet) steps.per_sheet = perSheet;
  else delete steps.per_sheet;
  holderOf(page)?.setAttribute(HOLDER, JSON.stringify(steps));
  return true;
}

/** 글 칸이 없는 화면이면 false. */
export function showStepMessage(page: Element, text = ''): boolean {
  const box = page.querySelector<HTMLElement>('[data-foms-sheet-stepmsg]');
  if (!box) return false;
  box.textContent = text;
  box.hidden = !text;
  return true;
}
