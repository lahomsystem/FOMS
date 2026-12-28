/** 희망 주문을 눌렀을 때 뜨는 날짜 · 시간 고르기 창. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import { pageZoom } from '../../shell/zoom';
import type { Hope } from './chip';
import { board, cellOf, chipData, isOff, mdDow, weekdayOf } from './chip';
import { schedule } from './confirm';

const TIMES = ['오전', '오후', '종일'];
/** 창 너비 320 에 양쪽 틈 8 을 더한 값. */
const POPUP_SPACE = 336;

export function closePop(): void {
  document.getElementById('prb-pop')?.remove();
}

/** 그날에 이 주문을 넣으면 자수가 얼마나 남는지 적는다. */
function roomLeft(cell: Element, day: string, { hope, units }: Hope): { text: string; tight: boolean } {
  const remaining = parseFloat(cell.getAttribute('data-remaining') || '0') - (day === hope ? 0 : units);
  const left = Math.round(remaining * 10) / 10;
  const tight = left < parseFloat(board()?.getAttribute('data-tight') || '15');
  if (left < 0) return { text: ` 자수 넘침 ${Math.round(-left)} — 자리가 없어요`, tight };
  return { text: ` 남은 자수 ${Math.round(left)}${tight ? ' — 거의 찼어요' : ''}`, tight };
}

function offText(cell: Element | null, day: string): string {
  if (cell?.getAttribute('data-holiday') === '1') return ' · 휴일이에요';
  return isOff(day) ? ` · ${weekdayOf(day)}요일이에요` : '';
}

function loadText(hope: Hope, day: string): { text: string; tight: boolean } {
  if (!day) return { text: '날짜를 골라 주세요.', tight: false };
  const cell = cellOf(day);
  const room = cell ? roomLeft(cell, day, hope) : { text: '', tight: false };
  return { text: `${mdDow(day)}${room.text}${offText(cell, day)}`, tight: room.tight };
}

function popupHtml(hope: Hope, date: string): Html {
  const about = [hope.product && `${hope.product} ${hope.units}자`, hope.address].filter(Boolean).join(' · ');
  const wanted = `${hope.hope ? mdDow(hope.hope) : '날짜 없음'}${hope.time ? ` ${hope.time}` : ''}`;
  return html`
    <div class="prb-pop__title">#${hope.id} ${hope.name} 시공일 정하기</div>
    <div class="prb-muted">${about} · 희망 ${wanted}</div>
    <div class="prb-pop__row"><label for="prb-pop-date">날짜</label><input id="prb-pop-date" type="date" class="form-control form-control-sm" data-prb-pop-date value="${date}"></div>
    <div class="prb-muted prb-pop__hint">판의 다른 날 칸을 눌러도 날짜가 바뀌어요.</div>
    <div class="prb-pop__row"><label>시간</label><div class="prb-seg" data-prb-pop-time>
    ${TIMES.map((time) => html`<button type="button" class="${time === hope.time ? 'is-on' : ''}">${time}</button>`)}</div></div>
    <div class="prb-pop__load" data-prb-pop-load></div>
    <div class="prb-muted">확정하면 ${hope.partner}에 시공일 안내가 가요.</div>
    <div class="prb-pop__btns"><button type="button" class="btn btn-sm btn-outline-secondary" data-prb-pop-close>닫기</button>
    <button type="button" class="btn btn-sm btn-primary" data-prb-pop-ok>확정</button></div>
  `;
}

/** 누른 단추 바로 아래에 놓되 화면 오른쪽을 넘지 않게 한다. */
function placeUnder(popup: HTMLElement, chip: Element): void {
  const zoom = pageZoom();
  const { left, bottom } = chip.getBoundingClientRect();
  const furthest = window.scrollX / zoom + document.documentElement.clientWidth - POPUP_SPACE;
  popup.style.left = `${Math.max(8, Math.min((window.scrollX + left) / zoom, furthest))}px`;
  popup.style.top = `${(window.scrollY + bottom + 6) / zoom}px`;
}

/** 시간 단추를 하나만 켠다. 켜진 것을 다시 누르면 끈다. */
function pickTime({ target, currentTarget }: Event): void {
  const pressed = (target as Element).closest('button');
  if (!pressed) return;
  for (const button of (currentTarget as Element).children) button.classList.toggle('is-on', button === pressed && !button.classList.contains('is-on'));
}

/** `day` 를 주면 그 날로, 안 주면 협력사가 바란 날로 연다. */
export function openPop(chip: Element, day = ''): void {
  closePop();
  const hope = chipData(chip);
  const popup = document.createElement('div');
  popup.className = 'prb-pop';
  popup.id = 'prb-pop';
  popup.setAttribute('role', 'dialog');
  popup.setAttribute('aria-label', `#${hope.id} 시공일 정하기`);
  setHtml(popup, popupHtml(hope, day || hope.hope));
  document.body.append(popup);
  placeUnder(popup, chip);

  const part = <T extends HTMLElement>(name: string): T => popup.querySelector<T>(`[data-prb-pop-${name}]`) as T;
  const input = part<HTMLInputElement>('date');
  const ok = part<HTMLButtonElement>('ok');
  const refresh = (): void => {
    const { text, tight } = loadText(hope, input.value);
    part('load').textContent = text;
    part('load').classList.toggle('is-tight', tight);
    ok.disabled = !input.value;
  };
  input.addEventListener('input', refresh);
  input.addEventListener('change', refresh);
  part('time').addEventListener('click', pickTime);
  part('close').addEventListener('click', closePop);
  ok.addEventListener('click', () => {
    closePop();
    schedule(chip, hope, input.value, popup.querySelector('.is-on')?.textContent ?? '');
  });
  refresh();
  input.focus();
}
