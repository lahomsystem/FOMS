/** 고객 줄의 진행 단계: 실측 → 도면 → 고객컨펌 → 생산 → 시공. */
import { html, NOTHING, type Html } from '../../shell/html';
import { dayText } from './text';
import type { Build, Step, StepKey, Tag } from './types';

const STEP_WORDS: Record<StepKey, string> = {
  measure: '실측', drawing: '도면', confirm: '고객컨펌', production: '생산', build: '시공',
};

/** 가기로 한 날이 있는 단계. 이 날은 '까지'가 아니라 그날 그대로 적는다. */
const HAS_DAY: readonly StepKey[] = ['measure', 'build'];

/** "12/28". 요일까지 적으면 다섯 단계가 한 줄에 안 들어간다. */
function shortDay(iso: string): string {
  return iso && `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}`;
}

function nowStep({ steps }: Build): Step | undefined {
  return steps.find(({ state }) => state === 'now');
}

export function isLate(row: Build): boolean {
  return Boolean(nowStep(row)?.late);
}

/** 줄 오른쪽 위 딱지. 늦었으면 빨강, 오늘까지면 노랑이고 여유가 있으면 붙이지 않는다. */
export function paceTag(row: Build, today: string): Tag | undefined {
  const step = nowStep(row);
  if (!step) return undefined;
  if (step.late) return ['risk', `${STEP_WORDS[step.key]} ${step.late}일 늦음`];
  return step.by === today ? ['warn', `${STEP_WORDS[step.key]} 오늘까지`] : undefined;
}

/** 단계 이름 아래에 적는 글: 끝난 날 · 늦은 날수 · 가기로 한 날 · 끝나야 하는 날. 앞 단계가 밀려 이미 지난 날은 적지 않는다. */
function under({ key, state, day, by, late }: Step, today: string): Html | string {
  if (state === 'done') return shortDay(day) || '끝남';
  if (late) return `${late}일 늦음`;
  if (HAS_DAY.includes(key)) return shortDay(day) || '미정';
  if (by) return by < today ? '' : html`${shortDay(by)}<wbr>까지`;
  return state === 'now' ? '하는 중' : '';
}

export function track({ steps }: Build, today: string): Html {
  return html`<span class="mytask-track">${steps.map((step) => html`<span class="mytask-step is-${step.late ? 'late' : step.state}">
    <i aria-hidden="true">${step.state === 'done' ? '✓' : ''}</i><b>${STEP_WORDS[step.key]}</b><small>${under(step, today)}</small>
  </span>`)}</span>`;
}

function limitText({ by, late }: Step): string {
  if (!by) return '';
  return late
    ? `${dayText(by)}까지 끝났어야 합니다. ${late}일 늦었습니다.`
    : `${dayText(by)}까지 끝나야 시공일에 맞습니다.`;
}

/** 지금 무엇이 걸려 있고 언제까지 끝나야 하는지. 제품마다 시공일이 다르면 나머지 날도 적는다. */
export function nowText(row: Build): Html {
  const step = nowStep(row);
  const lines = [
    step && html`<b>${STEP_WORDS[step.key]}</b> · ${step.note}`,
    step && limitText(step),
    row.also.length && `${row.also.map(dayText).join(' · ')}에도 시공합니다.`,
  ].filter(Boolean);
  return lines.length ? html`${lines.map((line, i) => html`${i ? html`<br>` : NOTHING}${line}`)}` : NOTHING;
}
