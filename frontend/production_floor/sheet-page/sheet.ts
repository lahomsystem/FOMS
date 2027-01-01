/** 작업 시트 하나의 칸들과, 시트 아래쪽의 알림 줄과 연결 표시. */

import type { Stop } from '../../shell/screen';
import { listen } from '../common/while-shown';
import { attr } from '../lib/dom';
import { T } from '../lib/words';
import { OFFLINE, type Written } from '../lib/write';

/** 첫 화면의 공정 탭에 끼운 시트에는 도면 · 연결 표시 · [제작 완료]가 없다. */
export interface Sheet {
  page: HTMLElement;
  orderId: string;
  inProduction: boolean;
  status: HTMLElement | null;
  net: HTMLElement | null;
  /** 방금 보낸 요청이 끊겼다. */
  lost: boolean;
  picture: HTMLImageElement | null;
  caption: HTMLElement | null;
  /** 보이는 도면의 시공일. 분할시공 주문에만 있다. */
  round: HTMLElement | null;
  thumbs: HTMLElement[];
  /** 크게 보이는 도면이 몇째인지. */
  shown: number;
  stepCount: HTMLElement | null;
  complete: HTMLButtonElement | null;
  defectToggle: HTMLElement | null;
  defectReasons: HTMLElement | null;
  defectRecent: HTMLElement | null;
}

export function readSheet(page: HTMLElement): Sheet {
  const part = <E extends HTMLElement>(name: string): E | null => page.querySelector<E>(`[data-foms-sheet-${name}]`);
  return {
    page,
    orderId: attr(page, 'data-order-id'),
    inProduction: attr(page, 'data-foms-prod-page-stage') === '제작중',
    status: part('status'),
    net: part('net'),
    lost: false,
    picture: part<HTMLImageElement>('dwg-main'),
    caption: part('dwg-cap'),
    round: part('dwg-round'),
    thumbs: Array.from(page.querySelectorAll<HTMLElement>('[data-foms-sheet-dwg-th]')),
    shown: 0,
    stepCount: part('steps-count'),
    complete: part<HTMLButtonElement>('complete'),
    defectToggle: part('defect-toggle'),
    defectReasons: part('defect-reasons'),
    defectRecent: part('defect-recent'),
  };
}

export function say({ status }: Sheet, text: string, tone?: 'ok' | 'bad'): void {
  if (!status) return;
  status.textContent = T(text);
  status.classList.toggle('is-bad', tone === 'bad');
  status.classList.toggle('is-ok', tone === 'ok');
}

function showConnection({ net, lost }: Sheet): void {
  if (!net) return;
  const ok = navigator.onLine !== false && !lost;
  net.textContent = ok ? T('연결 좋음') : T('연결 끊김');
  net.classList.toggle('is-ok', ok);
  net.classList.toggle('is-bad', !ok);
}

/** 요청이 끝날 때마다 끊겼는지 적는다. */
export function noteConnection(sheet: Sheet, { ok, status }: Written<unknown>): void {
  sheet.lost = !ok && status === 0;
  showConnection(sheet);
}

export function watchConnection(sheet: Sheet): Stop[] {
  if (!sheet.net) return [];
  showConnection(sheet);
  return [
    listen(window, 'online', () => {
      sheet.lost = false;
      showConnection(sheet);
    }),
    listen(window, 'offline', () => showConnection(sheet)),
  ];
}

export const failText = ({ status, message }: Written<unknown>): string => T(status === 0 ? OFFLINE : message || '처리하지 못했어요');

const twoDigits = (value: number): string => String(value).padStart(2, '0');
const hourMinute = (time: Date): string => `${twoDigits(time.getHours())}:${twoDigits(time.getMinutes())}`;

/** 연결 표시가 있는 시트에서는 저장한 때를, 없는 시트에서는 `otherwise` 를 적는다. */
export const savedText = ({ net }: Sheet, otherwise: string): string => (net ? T('저장됨 {hm}', { hm: hourMinute(new Date()) }) : otherwise);

/** '12/16 14:05'. 때를 읽지 못하면 빈 글이다. */
export function whenText(iso: string | null | undefined): string {
  const time = new Date(iso || '');
  return Number.isNaN(time.getTime()) ? '' : `${time.getMonth() + 1}/${time.getDate()} ${hourMinute(time)}`;
}
