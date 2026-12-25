/**
 * 불량 탭의 [처리했어요]와 [처리 취소], 사진 크게 보기.
 * 누르면 그 줄을 바로 바꾸고 저장한다. 저장되면 서버가 준 값으로 맞추고, 실패하면 되돌리고 까닭을 보인다.
 */

import { openBigPhotos } from '../../shell/shared-scripts';
import { refusedText } from '../actions/refused';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { T } from '../lib/words';
import { write } from '../lib/write';
import { ACT, paint, paintAhead } from './defects-end';

interface Answer {
  success: boolean;
  error: unknown;
  data: { defect?: { resolved?: boolean; by?: string; at_label?: string } } | null;
}

const LIST = '[data-foms-defect-list]';
const ROW = 'data-foms-defect';
const FAILED = '처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const SAVED_SHOWN_MS = 4000;
const FAILURE_SHOWN_MS = 10000;

let statusTimer = 0;

function setStatus(text: string, bad: boolean): void {
  const box = root.querySelector('[data-foms-home-status]');
  if (!box) return;
  window.clearTimeout(statusTimer);
  box.classList.remove('is-undo');
  box.classList.toggle('is-bad', bad);
  box.textContent = text;
  const wipe = (): void => {
    // 그사이 다른 부품이 적은 글은 지우지 않는다.
    if (box.textContent !== text) return;
    box.textContent = '';
    box.classList.remove('is-bad');
  };
  statusTimer = window.setTimeout(wipe, bad ? FAILURE_SHOWN_MS : SAVED_SHOWN_MS);
}

/** 서버의 답이 오기 전에 잠깐 보이는 때. 기기 시계로 "12/1 16:20" 처럼 적는다. */
function nowLabel(): string {
  const now = new Date();
  const [hour, minute] = [now.getHours(), now.getMinutes()].map((value) => String(value).padStart(2, '0'));
  return `${now.getMonth() + 1}/${now.getDate()} ${hour}:${minute}`;
}

function savedText(name: string, done: boolean): string {
  if (done) return name ? T('{name} 불량을 처리했어요', { name }) : T('불량을 처리했어요');
  return name ? T('{name} 불량 처리를 취소했어요', { name }) : T('불량 처리를 취소했어요');
}

async function save(row: Element, end: Element, done: boolean): Promise<void> {
  const hadFocus = end.contains(document.activeElement);
  // 단추를 새로 그리면 초점이 사라지므로 그릴 때마다 되돌린다.
  const keepFocus = (): void => { if (hadFocus) end.querySelector<HTMLElement>(`[${ACT}]`)?.focus(); };
  const me = attr(row.closest(LIST) as Element, 'data-foms-defect-me');
  const undo = paintAhead(row, end, done ? { by: me, at: nowLabel() } : null);
  row.setAttribute('aria-busy', 'true');
  keepFocus();
  const [order, defect] = ['data-order-id', ROW].map((name) => encodeURIComponent(attr(row, name)));
  const result = await write<Answer>(`/api/orders/${order}/production/defects/${defect}/resolve`, { done });
  row.removeAttribute('aria-busy');
  if (!result.ok || result.data.success !== true) {
    undo();
    keepFocus();
    setStatus(refusedText(result, FAILED), true);
    return;
  }
  // 다른 사람이 먼저 처리했으면 그 사람 이름과 때가 온다.
  const saved = result.data.data?.defect;
  if (typeof saved?.resolved === 'boolean') {
    paint(row, end, saved.resolved ? { by: saved.by ?? '', at: saved.at_label ?? '' } : null);
    keepFocus();
  }
  setStatus(savedText(attr(row, 'data-foms-defect-name'), done), false);
}

/** 크게 보는 창이 없는 화면에서는 막지 않아 링크가 원본을 새 창에 연다. */
function openPhoto(event: Event, link: Element): void {
  if (!window.GlobalImageViewer?.open) return;
  const photo = { view_url: attr(link, 'href'), download_url: attr(link, 'data-download-url'), filename: T('불량 사진') };
  openBigPhotos([photo], 0);
  event.preventDefault();
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const photo = target.closest('[data-foms-defect-photo]');
  if (photo) {
    openPhoto(event, photo);
    return;
  }
  const pressed = target.closest(`[${ACT}]`);
  const row = pressed?.closest(`[${ROW}]`);
  const end = pressed?.closest('.fdf-end');
  if (!pressed || !row || !end) return;
  event.preventDefault();
  // 답을 기다리는 줄을 또 누르면 버린다.
  if (row.getAttribute('aria-busy') !== 'true') void save(row, end, attr(pressed, ACT) === 'resolve');
}

export function startDefects(): void {
  root.querySelector(LIST)?.addEventListener('click', onClick);
}
