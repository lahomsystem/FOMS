/** 기록을 바꾸면 표의 내용 칸 글도 함께 바꾼다. */
import { highlightTimelineStatic } from './highlight';
import { findOneInOrderScopes } from './orders';

/**
 * 접힘 셀 요약(.as-tl-cell)을 쓰기 응답 html로 로컬 갱신한다(재조회 없음).
 *
 * 확장 행/모바일 상세에서 기록을 추가·수정해도 같은 행의 요약 셀은 서버 렌더값
 * 그대로라, 접는 순간 옛 최근줄과 실제보다 작은 배지 숫자만 남는다(T10 U1).
 * 서버 요약(as_dashboard_display._timeline_cell_text)은 블록 태그를 개행으로 바꾼 뒤
 * 공백으로 접는다. 여기서도 같은 순서로 흉내낸다 — textContent만 읽으면
 * `<div>앞</div><div>뒤</div>`가 "앞뒤"로 붙어 접기 전후로 요약이 갈린다.
 * (같은 코드가 아니라 미러다. 서버 파서와 완전 동치는 아니고, 두 표면이 눈에 띄게
 *  갈리는 블록 경계 케이스를 맞춘다.)
 *
 * @param {string} orderId 대상 주문 id
 * @param {string} html 쓰기 API 응답 항목 html(목록과 같은 서버 매크로 렌더)
 * @param {{line: string, countDelta: number}} opts line='recent'|'anchor', 배지 증감
 */
export function updateAsCellSummary(orderId, html, opts) {
  const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (!cell) return; // 모바일 카드·상세 표면에는 요약 셀이 없다
  const parsed = document.createElement('div');
  parsed.innerHTML = html;
  const bodyEl = parsed.querySelector('.as-tl-item__body');
  // 블록 경계를 공백으로 살린 뒤 접는다(서버 as_content_html_to_text와 같은 순서).
  if (bodyEl) bodyEl.querySelectorAll('div, p, li, br').forEach((el) => el.after(' '));
  const text = bodyEl ? bodyEl.textContent.replace(/\s+/g, ' ').trim() : '';
  const isAnchor = opts.line === 'anchor';
  const klass = isAnchor ? 'as-tl-cell__anchor' : 'as-tl-cell__recent';
  let line = cell.querySelector('.' + klass);
  if (!line) {
    line = document.createElement('div');
    line.className = klass + ' text-truncate';
    const anchorEl = cell.querySelector('.as-tl-cell__anchor');
    if (!isAnchor && anchorEl) anchorEl.after(line); else cell.prepend(line);
  }
  line.textContent = '';
  // 시스템 항목은 칩 대신 아이콘 — 서버 매크로 분기를 재구현하지 않고 응답에서 옮겨 온다.
  const chip = isAnchor ? null : parsed.querySelector('.as-tl-chip, .as-tl-item__sysicon');
  if (chip) line.append(chip, ' ');
  line.append(text); // 문자열 append = 텍스트 노드(마크업 주입 경로 아님)
  // applyStaticHighlight는 dataset 가드로 재적용을 막는다 — 내용이 바뀌었으니 풀어준다.
  delete line.dataset.highlightApplied;
  highlightTimelineStatic(cell);
  if (!opts.countDelta) return;
  // 기록 0건 셀(.as-tl-cell__empty)은 첫 기록과 함께 확장 버튼으로 승격한다.
  // ponytail: '타임라인 N' 서식이 매크로와 여기 두 곳 — 계약 테스트가 문구 드리프트를 잡는다.
  const badge = cell.querySelector('.as-tl-cell__expand, .as-tl-cell__empty');
  if (!badge) return;
  const prev = badge.classList.contains('as-tl-cell__expand')
    ? parseInt(badge.textContent.replace(/[^0-9]/g, ''), 10) || 0
    : 0;
  badge.className = 'as-tl-cell__expand';
  badge.textContent = '타임라인 ' + (prev + opts.countDelta);
}

/**
 * 삭제 응답의 셀 요약 HTML로 접힘 셀(.as-tl-cell)을 통째로 교체한다.
 *
 * 증분 갱신(updateAsCellSummary)을 쓰지 않는 이유 — 방금 지운 기록이 '최근 1줄'이었다면
 * 남은 기록 중 무엇이 새 최근인지 클라가 알 수 없다(스트림 전체를 갖고 있지 않다).
 * 서버가 목록과 같은 매크로로 다시 그린 마크업을 그대로 끼운다.
 *
 * @param {string} orderId 대상 주문 id
 * @param {string} html 서버 렌더 .as-tl-cell 마크업
 */
export function replaceAsCellSummary(orderId, html) {
  const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (!cell || !html) return; // 모바일 상세 표면에는 요약 셀이 없다
  cell.outerHTML = html;
  const fresh = findOneInOrderScopes(orderId, '.as-tl-cell');
  if (fresh) highlightTimelineStatic(fresh);
}
