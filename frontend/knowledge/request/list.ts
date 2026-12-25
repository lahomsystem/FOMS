/**
 * 문장으로 고친 것 목록 — GET /api/brain/change-requests?page=. 줄마다 날짜 · 한 줄 요약 · 상태 · 고친 수(승인 대기 수)이고,
 * 줄을 누르면 묶음 화면으로 간다. 상태 꼬리표 색은 서버 표(data-tones)다. 글은 textContent 로만 넣는다.
 *
 * 스스로 켜지지 않는다. 목록([data-ds-reqs])이 있는 화면의 스크립트가 startRequestList 를 부른다.
 */

import { clear, el, getJson, safeJsonParse, setStatus } from '../shell/dom';
import type { RequestList, RequestRow, Tones } from './types';

interface Panel {
  list: HTMLElement;
  status: Element | null;
  prev: HTMLButtonElement | null;
  next: HTMLButtonElement | null;
  pageText: Element | null;
  url: string;
  base: string;
  tones: Tones;
  page: number;
}

/** 날짜 글 — '2026-11-18T01:00:00'(UTC) → 한국 날짜 · 시각 '11월 18일 10:00'. 못 읽으면 빈 글. */
export function whenText(iso: string | null | undefined): string {
  const at = iso ? new Date(String(iso) + (/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? '' : 'Z')) : null;
  if (!at || isNaN(at.getTime())) return '';
  const kst = new Date(at.getTime() + 9 * 3600 * 1000);
  const pad = function (n: number): string { return (n < 10 ? '0' : '') + n; };
  return (kst.getUTCMonth() + 1) + '월 ' + kst.getUTCDate() + '일 ' + pad(kst.getUTCHours()) + ':' + pad(kst.getUTCMinutes());
}

/** 고친 수 글 — '3건 반영 · 승인 대기 1건' · 아무것도 안 고쳤으면 '항목 4건'. */
export function countText(item: { applied?: number; pending?: number; lines?: number }): string {
  const parts: string[] = [];
  if (item.applied) parts.push(item.applied + '건 반영');
  if (item.pending) parts.push('승인 대기 ' + item.pending + '건');
  if (!parts.length) parts.push('항목 ' + (item.lines || 0) + '건');
  return parts.join(' · ');
}

/** 꼬리표 class — tones[status] = [tone, 옅은 바탕]. 모르는 상태는 옅은 파랑(무채색 없음). */
export function tagClass(tones: Tones | null | undefined, status: string): string {
  const tone = (tones || {})[status] || ['primary', true];
  return 'f-tag' + (tone[1] ? ' f-tag-minimal' : '') + ' f-tag-' + tone[0];
}

function row(panel: Panel, item: RequestRow): HTMLElement {
  const link = el('a', { cls: 'f-card f-card-compact f-card-interactive f-col fb-req-row',
                         attrs: { href: panel.base + encodeURIComponent(item.id), 'data-ds-req-id': item.id } });
  link.appendChild(el('span', { cls: 'f-strong fb-req-row__title', text: item.summary || item.text }));
  link.appendChild(el('span', { cls: 'f-row f-gap4 f-small', children: [
    el('span', { cls: tagClass(panel.tones, item.status), text: item.status_label }),
    el('span', { cls: 'f-muted f-num', text: whenText(item.created_at) }),
    el('span', { cls: 'f-muted', text: countText(item) })] }));
  return el('li', { children: [link] });
}

async function load(panel: Panel): Promise<void> {
  setStatus(panel.status, '불러오는 중…');
  const res = await getJson<RequestList>(panel.url + '?page=' + panel.page);
  if (!res.ok) {
    setStatus(panel.status, res.error, 'error');
    return;
  }
  const data = res.data;
  panel.page = data.page;
  clear(panel.list);
  data.items.forEach(function (item) { panel.list.appendChild(row(panel, item)); });
  setStatus(panel.status, data.total ? ('수정 요청 ' + data.total + '건') : '아직 수정 요청이 없습니다. 위 입력란에 바뀐 내용을 적어 보세요.');
  if (panel.pageText) panel.pageText.textContent = data.total ? (data.page + '/' + data.pages + '페이지') : '';
  if (panel.prev) panel.prev.disabled = data.page <= 1;
  if (panel.next) panel.next.disabled = data.page >= data.pages;
}

/** 목록 하나를 켠다 — 이전 · 다음 단추를 걸고 첫 쪽을 읽는다. */
export function startRequestList(list: HTMLElement): void {
  const box: ParentNode = list.closest('[data-ds-inbox]') || document;
  const panel: Panel = {
    list: list,
    status: box.querySelector('[data-ds-reqs-status]'),
    prev: box.querySelector<HTMLButtonElement>('[data-ds-reqs-prev]'),
    next: box.querySelector<HTMLButtonElement>('[data-ds-reqs-next]'),
    pageText: box.querySelector('[data-ds-reqs-text]'),
    url: String(list.getAttribute('data-list-url')),
    base: String(list.getAttribute('data-request-base')),
    tones: safeJsonParse<Tones>(list.getAttribute('data-tones'), {}),
    page: 1,
  };
  const { prev, next } = panel;
  if (prev) prev.addEventListener('click', function () { panel.page = Math.max(1, panel.page - 1); load(panel); });
  if (next) next.addEventListener('click', function () { panel.page += 1; load(panel); });
  load(panel);
}
