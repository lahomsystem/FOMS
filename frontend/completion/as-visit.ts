/** AS 방문과 미완료로 다녀온 날: 목록의 줄, PC 자세히 칸, 사진 크게 보기. */
import { dayWithWeekday } from '../shell/dates';
import { detailTop, orderPageUrl, settlementButton } from './lib/detail';
import { html, type Html } from '../shell/html';
import { ICON } from './lib/icons';
import { findVisit } from './lib/lists';
import { emptyNote } from './lib/parts';
import { state } from './lib/state';
import { joinDots } from './lib/text';
import type { Row, ViewerOrder, Visit, WorkDayKind } from './lib/types';
import { openViewer } from './viewer';

const KIND_WORD: Record<WorkDayKind, string> = { partial: '일부 시공', fail: '시공 불가', redone: '재시공 완료' };

/** "이번 주 7건 · 시공 4 · AS 3". 미완료로 다녀온 날은 시공으로 센다. */
export function doneCountLabel(rows: readonly Row[], isWeek: boolean): string {
  const asCount = rows.filter((row) => row.isVisit && !row.kind).length;
  return `${isWeek ? '이번 주 ' : ''}${rows.length}건 · 시공 ${rows.length - asCount} · AS ${asCount}`;
}

function isResolved({ verdict }: Visit): boolean {
  return verdict === 'resolved' || verdict === 'done';
}

function resultTag(visit: Visit): Html {
  const photos = `사진 ${visit.photo_count}`;
  if (visit.kind === 'redone') return html`<span class="foms-cmp-vtag is-ok">재시공 완료 · ${photos}</span>`;
  if (visit.kind) return html`<span class="foms-cmp-vtag is-undone">미완료 · ${photos}</span>`;
  if (!isResolved(visit)) return html`<span class="foms-cmp-vtag is-ng">AS 미결 · ${photos}</span>`;
  return html`<span class="foms-cmp-vtag is-ok">${visit.verdict === 'done' ? 'AS 처리 완료' : 'AS 완결'} · ${photos}</span>`;
}

function subText(visit: Visit): string {
  if (!visit.kind) return joinDots([`AS ${visit.round}회차`, visit.installer]);
  return joinDots([visit.kind === 'redone' ? '' : KIND_WORD[visit.kind], visit.note, visit.installer]);
}

function rowClass(visit: Visit): string {
  if (visit.kind) return visit.kind === 'redone' ? 'as-ok' : 'wd-undone';
  return isResolved(visit) ? 'as-ok' : 'as-ng';
}

export function visitDeskRow(visit: Visit, selected: string | number | null): Html {
  const active = visit.id === selected ? ' is-active' : '';
  return html`<button type="button" class="foms-cmp-qrow is-visit ${rowClass(visit)}${active}" data-cmp-pick="${visit.id}">
    <span class="foms-cmp-qrow__main">
      <span class="foms-cmp-qrow__title"><strong>${visit.customer_name}</strong> <span>${visit.order_no}</span></span>
      <span class="foms-cmp-qrow__sub">${subText(visit)}</span>
    </span>
    ${resultTag(visit)}
  </button>`;
}

/** 시공 기사와 AS 담당, 미완료로 다녀온 날은 그날 사진을 열고, 그 밖에는 주문 상세로 간다. */
export function visitPhoneRow(visit: Visit): Html {
  const inner = html`
    <span class="foms-cmp-row__main">
      <span class="foms-cmp-row__name">${visit.customer_name}<small>${visit.order_no}</small></span>
      <span class="foms-cmp-row__sub">${subText(visit)}</span>
    </span>
    ${resultTag(visit)}
    ${ICON.arrow}`;
  if (visit.kind || state.view === 'field' || state.asInstaller) {
    return html`<button type="button" class="foms-cmp-row is-visit ${rowClass(visit)}" data-cmp-vview="${visit.id}"
      data-index="0" data-order-id="${visit.order_id}">${inner}</button>`;
  }
  return html`<a class="foms-cmp-row is-visit ${rowClass(visit)}" href="${orderPageUrl(visit.order_id)}"
    data-order-id="${visit.order_id}">${inner}</a>`;
}

/** 크게 보기 창은 주문을 받으므로 방문 기록을 주문 모양으로 바꾼다. */
function asViewerOrder(visit: Visit): ViewerOrder {
  return {
    id: visit.order_id,
    no_upload: true,
    customer_name: visit.customer_name,
    workers: visit.installer ? [visit.installer] : [],
    manager_name: visit.manager_name,
    items_label: '',
    as_visit_date: visit.visit_date,
    construction_iso: visit.visit_date,
    visit_word: visit.kind && KIND_WORD[visit.kind],
    as_content_text: visit.as_content,
    construction_photos: (visit.photos || []).map((photo) => ({
      view_url: photo.view_url, small_url: photo.small_url, category: visit.kind ? 'construction' : 'as',
    })),
  };
}

/** 방문 사진과 방문 줄을 누르면 크게 보기 창을 연다. */
export function bindVisitPhotos(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest('[data-cmp-vview]');
    const visit = button && findVisit(button.getAttribute('data-cmp-vview'));
    if (!visit) return;
    const index = parseInt(button.getAttribute('data-index') || '0', 10);
    openViewer(asViewerOrder(visit), visit.kind ? 'construction' : 'as', index);
  });
}

function fact(label: string, value: string, isBad = false): Html {
  return html`<div><small>${label}</small><strong${isBad ? html` class="is-ng"` : ''}>${value}</strong></div>`;
}

function noteBox(title: string, body: string, extraClass = ''): Html {
  return html`<div class="foms-cmp-vbox${extraClass}"><small>${title}</small>${body}</div>`;
}

function visitDay(visit: Visit): string {
  return visit.visit_date ? dayWithWeekday(visit.visit_date) : '-';
}

function photoSection(visit: Visit, title: string): Html {
  const photos = visit.photos || [];
  const day = (visit.visit_date || '').slice(5).replace('-', '/');
  return html`
    <div class="foms-cmp-vsec">${title} ${visit.photo_count}장 <span>· ${visit.installer} · ${day} ${visit.visit_time} · 누르면 화면 가득 크게</span></div>
    ${photos.length ? html`<div class="foms-cmp-thumbs">${photos.map((photo, i) => html`
      <button type="button" class="foms-cmp-thumb" data-cmp-vview="${visit.id}" data-index="${i}" aria-label="사진 ${i + 1} 크게 보기">
        <img src="${photo.small_url || photo.view_url || '#'}" alt="" loading="lazy">
      </button>`)}</div>` : emptyNote('올라온 사진이 없습니다')}`;
}

/** PC 자세히 칸: 일부만 끝낸 날 · 못 한 날 · 재시공을 끝낸 날. */
function workDayDetail(visit: Visit, kind: WorkDayKind): Html {
  const redone = kind === 'redone';
  const chip = redone
    ? html`<span class="foms-cmp-vtag is-ok">재시공 완료</span>`
    : html`<span class="foms-cmp-vtag is-undone">미완료</span>`;
  const noteTitle = { fail: '못 한 까닭', redone: '다시 시공한 제품', partial: '이날 끝낸 제품' }[kind];
  return html`
    ${detailTop(chip, visit.customer_name, visit.order_no, visit.order_id)}
    <div class="foms-cmp-vgrid">
      ${fact('다녀온 날', visitDay(visit))}
      ${fact('시공 기사', visit.installer || '미정')}
      ${fact('한 일', KIND_WORD[kind], !redone)}
      ${fact('영업 담당', visit.manager_name || '-')}
    </div>
    ${photoSection(visit, '그날 사진')}
    <div class="foms-cmp-vboxes">${noteBox(noteTitle, visit.note || '적힌 내용이 없습니다')}${visit.remaining ? noteBox('이날 남은 제품', visit.remaining) : ''}</div>`;
}

function roundText(visit: Visit): string {
  if (visit.verdict === 'done') return `${visit.round}회차`;
  return `${visit.round}회차 ${visit.verdict === 'unresolved' ? `미결 → ${visit.next_round || 0}회차` : '완결'}`;
}

function asVisitChip({ verdict }: Visit): Html {
  if (verdict === 'unresolved') return html`<span class="foms-cmp-vtag is-ng">AS 미결</span>`;
  return html`<span class="foms-cmp-vtag is-ok">${verdict === 'done' ? 'AS 처리 완료' : 'AS 완결'}</span>`;
}

function nextVisitBox(visit: Visit): Html {
  const text = `${visit.next_round || 0}회차 AS 방문 날짜를 잡아 주세요. AS 탭에 '날짜 미정'으로 올라가 있습니다.`;
  return noteBox('다음 할 일', text, ' is-next');
}

/** PC 자세히 칸: AS 방문 한 번. */
function asVisitDetail(visit: Visit): Html {
  const unresolved = visit.verdict === 'unresolved';
  return html`
    ${detailTop(asVisitChip(visit), visit.customer_name, visit.order_no, visit.order_id)}
    <div class="foms-cmp-vgrid">
      ${fact('AS 방문일', visitDay(visit))}
      ${fact('AS 기사', visit.installer || '미정')}
      ${fact('회차', roundText(visit), unresolved)}
      ${fact('영업 담당', visit.manager_name || '-')}
    </div>
    ${photoSection(visit, '완료 사진')}
    <div class="foms-cmp-vsec">AS 내용</div>
    <div class="foms-cmp-vtext">${visit.as_content || '적힌 내용이 없습니다'}</div>
    <div class="foms-cmp-vboxes${unresolved ? ' is-two' : ''}">
      ${noteBox('기사님이 남긴 말', visit.installer_note || '없음')}
      ${unresolved ? nextVisitBox(visit) : ''}
    </div>
    <div class="foms-cmp-detail__actions">
      <a class="foms-cmp-btn is-push" href="/erp/as?focus_order=${visit.order_id}">AS 탭에서 열기</a>
      ${state.canFinance ? settlementButton(visit.order_id) : ''}
    </div>`;
}

export function visitDetail(visit: Visit): Html {
  return visit.kind ? workDayDetail(visit, visit.kind) : asVisitDetail(visit);
}
