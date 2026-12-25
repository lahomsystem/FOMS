/** 운임표의 '바로 계산해 보기'. 금액은 서버가 계산하고, 여기서는 그 금액이 나온 과정만 풀어 쓴다. */

import { add, make } from '../dom';
import { request } from '../server';
import type { Tab } from '../state';
import { won } from '../words';
import { collectFreight } from './freight-box';

const WAIT_MS = 300;
const NEED_KM = '거리를 숫자로 적어 주세요.';
const BLANK_NOTE = '비워 둔 칸은 처음 값으로 셉니다.';

/** 서버가 계산한 값. `km` 는 반올림한 거리다. */
interface Preview {
  km: number;
  freight: number;
}

interface FullRule {
  free_km: number;
  base: number;
  step_km: number;
  step_pay: number;
  round_up_km: number;
}

/** 다섯 칸을 모두 채웠을 때만 과정을 풀어 쓸 수 있다. */
function fullRule(rule: Record<string, number>): FullRule | null {
  const { free_km, base, step_km, step_pay, round_up_km } = rule;
  if (free_km === undefined || base === undefined || step_km === undefined) return null;
  if (step_pay === undefined || round_up_km === undefined || step_km < 1) return null;
  return { free_km, base, step_km, step_pay, round_up_km };
}

function stepsText(km: number, rule: FullRule): string {
  const over = km - rule.free_km;
  const rest = over % rule.step_km;
  const restText = rest >= rule.round_up_km ? `이상이라 1번 더 ${won(rule.step_pay)}원` : '미만이라 더하지 않음';
  return `기본 ${won(rule.base)}원 + (${rule.free_km}km를 넘은 ${over}km를 ${rule.step_km}km씩 끊어 `
    + `${Math.floor(over / rule.step_km)}번 × ${won(rule.step_pay)}원) + (남은 ${rest}km는 ${rule.round_up_km}km ${restText})`;
}

function explain(out: HTMLElement, typed: string, answer: Preview, rule: FullRule | null): void {
  const km = answer.km;
  const rounded = make('b', '', `${km}km`);
  out.textContent = '';
  if (rule && km < rule.free_km) {
    add(out, `${typed}km는 반올림해 `, rounded, `이고, ${rule.free_km}km보다 가까워서 운임이 없습니다.`, make('br'));
  } else {
    add(out, `${typed}km → 반올림 `, rounded, make('br'), rule ? stepsText(km, rule) : BLANK_NOTE, make('br'));
  }
  add(out, '운임 ', make('b', 's-ip-set-big', `${won(answer.freight)}원`));
}

/** 운임 칸이나 거리를 고치면 잠시 뒤 한 번만 다시 묻는다. */
export class FreightPreview {
  private timer = 0;
  /** 물은 번호. 늦게 온 앞 답을 버리는 데 쓴다. */
  private asked = 0;

  constructor(private readonly tab: Tab, private readonly form: HTMLElement) {}

  listen(): void {
    const { form, tab } = this;
    form.addEventListener('input', (event) => {
      if ((event.target as Element).closest('[data-ip-calc], [data-ip-frin]')) this.runSoon();
    });
    form.addEventListener('click', (event) => {
      const pick = (event.target as Element).closest('[data-ip-km-pick]');
      const box = form.querySelector<HTMLInputElement>('[data-ip-km]');
      if (!pick || !box) return;
      box.value = pick.getAttribute('data-ip-km-pick') ?? '';
      void this.run();
    });
    tab.stops.push(() => { window.clearTimeout(this.timer); });
  }

  private runSoon(): void {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(() => { void this.run(); }, WAIT_MS);
  }

  async run(): Promise<void> {
    window.clearTimeout(this.timer);
    const out = this.form.querySelector<HTMLElement>('[data-ip-calc-out]');
    const typed = this.form.querySelector<HTMLInputElement>('[data-ip-km]')?.value.trim() ?? '';
    if (!out) return;
    const number = this.asked += 1;
    const km = Number(typed);
    if (!typed || !isFinite(km) || km < 0) {
      out.textContent = NEED_KM;
      return;
    }
    const rule = collectFreight(this.form);
    try {
      const { data } = await request<Preview>('POST', this.tab.urls.freight, { km, rule });
      if (number === this.asked) explain(out, typed, data as Preview, fullRule(rule));
    } catch (error) {
      if (number === this.asked) out.textContent = (error as Error).message;
    }
  }
}
