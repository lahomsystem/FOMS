/** 내용 칸을 누르면 그 아래에 기록 창을 받아 펼친다. */
import { highlightTimelineStatic } from './highlight';
import { orderIdOf } from './orders';
import { applyChartTypeMemory } from './round-chart';

// PC 내용 셀 클릭 → 아래에 full-width 행을 만들어 타임라인 fragment를 lazy fetch(재클릭=닫기).
// 히트 영역은 버튼이 아니라 **셀 전체**(.as-tl-cell)다 — 앵커 줄·최근 줄 텍스트를 눌러도
// 열린다(스펙 §5.2 "셀 클릭 시 확장"). 기록 0건 셀도 같은 경로로 열려야 quick-add로
// 첫 기록을 남길 수 있는데, .as-tl-cell__empty 가 그 셀 안에 있으므로 자동으로 포함된다.
// closest 가드: 셀 안의 다른 인터랙티브 요소(링크·입력·향후 추가될 버튼)는 가로채지 않는다.
function onCellClick(e) {
  if (!e.target.closest) return;
  const cell = e.target.closest('.as-tl-cell');
  if (!cell) return;
  if (e.target.closest('a, input, select, textarea')) return;
  const otherBtn = e.target.closest('button');
  if (otherBtn && !otherBtn.matches('.as-tl-cell__expand, .as-tl-cell__empty')) return;
  const orderId = orderIdOf(cell);
  const row = cell.closest('tr[data-order-id]');
  if (!row || !orderId) return;
  const next = row.nextElementSibling;
  if (next && next.classList.contains('as-tl-expand-row')) { next.remove(); return; } // 토글
  const tr = document.createElement('tr');
  tr.className = 'as-tl-expand-row';
  tr.dataset.orderId = orderId;
  tr.innerHTML = '<td colspan="12"><div class="as-tl-expand-body" data-loading="1">'
    + '<div class="text-muted small py-2">불러오는 중...</div></div></td>';
  row.after(tr);
  // 가용폭 SSOT = 가로 스크롤 컨테이너(wrapper)의 실측 가시폭. CSS 100vw 기반 상한은
  // 셸 레이아웃·사이드 패널·줌·OS 배율에서 실제 가용폭보다 넓게 계산돼 확장 박스
  // 우측이 잘렸다(T15f 실보고 3회). sticky right:0 기준도 이 wrapper 스크롤포트라
  // clientWidth 가 유일하게 정확한 값이다. 인라인 지정은 동적 기하 계산이라 CSS 로
  // 표현 불가한 예외(resize 는 재열기로 회복 — 상시 리스너는 과설계).
  const wrap = row.closest('.erp-pro-table-wrapper');
  if (wrap && wrap.clientWidth) {
    tr.querySelector('.as-tl-expand-body').style.maxWidth =
      Math.min(720, wrap.clientWidth - 24) + 'px';
  }
  fetch('/erp/as/timeline/' + encodeURIComponent(orderId), {
    headers: { Accept: 'text/html' }, credentials: 'same-origin',
  }).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
    .then((html) => {
      const body = tr.querySelector('.as-tl-expand-body');
      body.innerHTML = html;
      body.dataset.loading = '';
      applyChartTypeMemory(body.querySelector('.as-rchart')); // ver7 마지막 유형 기억
      highlightTimelineStatic(body);
    })
    .catch(() => { tr.querySelector('.as-tl-expand-body').innerHTML =
      '<div class="text-danger small py-2">타임라인을 불러오지 못했습니다.</div>'; });
}

/**
 * 쓰기 API 응답을 JSON으로 읽는다.
 *
 * res.ok로 먼저 끊지 않는 이유: 400/403도 body에 사용자에게 보여줄 message를 싣는다.
 * 대신 비-JSON 본문(로그인 리다이렉트 HTML·프록시 502 등)이 오면 파싱 예외를
 * "Unexpected token '<'" 그대로 노출하지 않고 사람이 읽을 문구로 바꾼다.
 */
export async function readTimelineJson(res) {
  try {
    return await res.json();
  } catch (parseErr) {
    throw new Error(res.status === 401 || res.status === 403
      ? '권한이 없거나 세션이 만료되었습니다. 새로고침 후 다시 시도해주세요.'
      : '세션이 만료되었거나 서버 오류가 발생했습니다(HTTP ' + res.status + '). 새로고침 후 다시 시도해주세요.');
  }
}

// 더보기: 기본 렌더는 최근 8건이라 ?full=1로 스트림 전량(상한 200)을 다시 받아 통째 교체.
function onMoreLogs(e) {
  const more = e.target.closest && e.target.closest('.as-timeline__more');
  if (!more) return;
  const orderId = orderIdOf(more);
  const timeline = more.closest('.as-timeline');
  const body = more.closest('.as-tl-expand-body')
    || more.closest('.erp-as-mobile-card__content')
    || (timeline && timeline.parentElement);
  if (!orderId || !body) return;
  // 수정 폼은 JS가 만든 것이라 재렌더로 복원할 수 없다 — 편집 중 원고가 있으면 먼저 확인받는다.
  // ponytail: 확인 1회로 끝낸다. 편집 원고까지 자동 보존하려면 log-id로 폼을 재개설해야 하는데
  // 흔치 않은 동선(수정 열어둔 채 더보기)에 비해 비싸다.
  if (body.querySelector('.as-tl-item__edit-form')
      && !window.confirm('수정 중인 기록이 있습니다. 이전 기록을 더 불러오면 수정 내용이 사라집니다. 계속할까요?')) {
    return;
  }
  // innerHTML 교체는 미전송 초안을 지운다 — quick-add 입력값을 보존했다 되돌린다.
  const draftEl = body.querySelector('.as-timeline__quick-add .as-timeline__text');
  const draft = draftEl ? draftEl.value : '';
  fetch('/erp/as/timeline/' + encodeURIComponent(orderId) + '?full=1',
        { headers: { Accept: 'text/html' }, credentials: 'same-origin' })
    .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
    .then((html) => {
      body.innerHTML = html;
      const nextDraftEl = body.querySelector('.as-timeline__quick-add .as-timeline__text');
      if (nextDraftEl && draft) nextDraftEl.value = draft;
      highlightTimelineStatic(body);
    })
    .catch(() => { more.textContent = '이전 기록을 불러오지 못했습니다.'; });
}
