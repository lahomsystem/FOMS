/** '내 할 일' 화면 시험이 함께 쓰는 가상 고객 줄과 읽는 법. */
import type { Build, Step, StepKey } from '../../../frontend/my_tasks/lib/types';
import { setHtml, type Html } from '../../../frontend/shell/html';

const KEYS: readonly StepKey[] = ['measure', 'drawing', 'confirm', 'production', 'build'];

/** `now` 까지 온 주문의 다섯 단계. 날짜와 글은 `more` 로 지금 단계에만 넣는다. */
export function stepsAt(now: StepKey | '', more: Partial<Step> = {}): Step[] {
  const at = KEYS.indexOf(now as StepKey);
  return KEYS.map((key, i) => {
    const step: Step = { key, state: i < at ? 'done' : 'todo', day: '', by: '', late: 0, note: '' };
    return i === at ? { ...step, state: 'now', ...more } : step;
  });
}

export function build(steps: Step[], more: Partial<Build> = {}): Build {
  return {
    id: 9102, name: '김가상', phone: '010-0000-0000', item: '신발장', address: '서울시 가상구', due: '2026-12-28', also: [], soon: true,
    balance: '', steps, can_measure: false, can_set: false, ...more,
  };
}

export function drawn(content: Html): HTMLElement {
  const box = document.createElement('div');
  setHtml(box, content);
  return box;
}

export const words = (box: Element): string => (box.textContent ?? '').replace(/\s+/g, ' ').trim();
