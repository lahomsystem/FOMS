/**
 * 오른쪽 칸의 주 그림 크기 막대. 100% 는 '고르게' 놓았을 때의 높이이고, 큰 그림 칸이 받아 주는 만큼까지 키운다.
 * 끄는 동안에는 숫자만 바꾸고, 손을 떼면 한 번 다시 배치한다. 글자가 작아져도 막지 않는다. 크기는 사람이 정한다.
 */
import { el } from '../el';
import type { Scored, V2Api } from './types';

/** 막대로 정한 크기를 양식에 적고 다시 배치한다. 0 이면 적은 것을 지워 저절로 정하게 한다. */
function setSize(api: V2Api, value: number): void {
  const sh = api.core.sheet();
  if (!sh) { return; }
  const form = sh.form, cur = parseInt(form.v2_hero_size || '', 10) || 0;
  if (value === cur && !(value && form.v2_style === 'even')) { return; }
  api.core.recordUndo();
  if (value) { form.v2_hero_size = String(value); } else { delete form.v2_hero_size; }
  if (value && form.v2_style === 'even') { form.v2_style = 'hero'; }
  api.core.markDirty();   // 배치가 그대로여도 막대 값은 저장한다
  api.arrange('size', {});
}

function autoButton(api: V2Api, can: boolean): HTMLButtonElement {
  const auto = el('button', 'dws-v2-size-auto', '자동으로');
  auto.type = 'button';
  auto.title = '막대 값을 지우고 자동으로 정한 크기로 돌아가요';
  auto.disabled = !can;
  auto.addEventListener('click', function () { setSize(api, 0); });
  return auto;
}

/** 막대를 다시 그린다. 키울 주 그림이 없으면 숨긴다. */
export function render(box: HTMLElement | null, res: Pick<Scored, 'size'> | null, api: V2Api, style: string): void {
  if (!box) { return; }
  const s = res && res.size, even = style === 'even', can = api.core.canSave();
  box.textContent = '';
  box.hidden = !s;
  if (!s) { return; }
  const head = el('div', 'dws-v2-size-head'), val = el('span', 'dws-v2-size-val', s.pct + '%'), range = el('input', 'dws-v2-size-range');
  head.appendChild(el('span', 'dws-v2-size-name', '주 그림 크기'));
  head.appendChild(val);
  if (s.manual && !even) { head.appendChild(autoButton(api, can)); }
  range.type = 'range';
  range.min = String(s.min);
  range.max = String(s.max);
  range.step = '1';
  range.value = String(Math.min(s.max, Math.max(s.min, s.pct)));
  range.disabled = !can;
  range.setAttribute('aria-label', '주 그림 크기(고르게 때 크기 대비 %)');
  range.addEventListener('input', function () { val.textContent = range.value + '%'; });
  range.addEventListener('change', function () { setSize(api, parseInt(range.value, 10) || 0); });
  const ends = el('div', 'dws-v2-size-ends');
  ends.appendChild(el('span', '', '고르게 때 크기'));
  ends.appendChild(el('span', '', '칸 가득'));
  box.appendChild(head);
  box.appendChild(range);
  box.appendChild(ends);
  box.appendChild(el('p', 'dws-v2-size-note', even ? '지금은 고르게예요 · 끌면 주 그림 크게로 바뀌어요'
    : (s.manual ? '직접 정한 크기예요 · 나머지는 남은 자리에 맞춰 줄어요' : '자동으로 정한 크기예요 · 끌어서 바꿔요')));
}
