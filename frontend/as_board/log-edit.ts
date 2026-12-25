/** 기록 한 줄을 고치거나 지운다. */
import { highlightTimelineStatic } from './highlight';
import { orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { replaceAsCellSummary, updateAsCellSummary } from './timeline-cell';
import { readTimelineJson } from './timeline';

/** 기록 소프트 삭제: confirm 1회 → POST → 항목 DOM 제거 + 셀 요약 교체. */
async function onLogDelete(e) {
  const btn = e.target.closest && e.target.closest('.as-tl-item__delete');
  if (!btn || btn.dataset.busy === '1') return;
  const item = btn.closest('.as-tl-item');
  const timeline = btn.closest('.as-timeline, .as-rchart');
  const logId = item && item.dataset.logId;
  const orderId = orderIdOf(timeline);
  if (!item || !logId || !orderId) return;
  if (!window.confirm('이 기록을 삭제할까요? 목록에서 사라집니다.')) return;
  btn.dataset.busy = '1';
  btn.disabled = true;
  try {
    const res = await fetch(
      '/api/orders/' + encodeURIComponent(orderId)
      + '/as/log/' + encodeURIComponent(logId) + '/delete',
      { method: 'POST', credentials: 'same-origin' });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.message || '삭제하지 못했습니다.');
    item.remove(); // btn도 함께 사라지므로 아래 finally의 복구는 무해한 no-op
    replaceAsCellSummary(orderId, data.cell_html);
    // 차트 표면: 삭제가 슬롯/요약에도 반영되도록 재조회(즉시 제거는 위에서 이미 끝).
    if (timeline.classList.contains('as-rchart')) refreshRoundChart(orderId);
  } catch (err) {
    window.alert(err.message || '삭제하지 못했습니다.');
  } finally {
    btn.dataset.busy = '';
    btn.disabled = false;
  }
}

/** 항목 수정 폼 전송 → PATCH 성공 시 해당 항목만 응답 html로 교체((수정됨) 표식 포함). */
export async function submitLogEdit(form) {
  if (!form || form.dataset.busy === '1') return;  // quick-add와 동일한 재진입 가드
  const item = form.closest('.as-tl-item');
  const timeline = form.closest('.as-timeline, .as-rchart');
  const logId = item && item.dataset.logId;
  const orderId = orderIdOf(timeline);
  const textEl = form.querySelector('.as-timeline__text');
  const text = (textEl && textEl.value || '').trim();
  if (!logId || !orderId || !text) return;
  const submitBtn = form.querySelector('.as-timeline__submit');
  form.dataset.busy = '1';
  if (submitBtn) submitBtn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId)
      + '/as/log/' + encodeURIComponent(logId), {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ text: text }),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.message || '기록 수정 실패');
    if (timeline.classList.contains('as-rchart')) {
      // 차트: 응답 html 은 구 타임라인 마크업이라 행에 못 끼운다 — 재조회로 통째 갱신.
      await refreshRoundChart(orderId);
      return;
    }
    const parent = item.parentElement;
    // 셀 요약이 비추는 항목(앵커 = 접수/legacy, 최근 1건 = 스트림 첫 항목)을 고쳤을 때만
    // 셀을 민다. 판정은 교체 전에 — outerHTML 이후 item 참조는 DOM에서 떨어진다.
    const stream = item.closest('.as-timeline__stream');
    const cellLine = item.closest('.as-timeline__anchor') ? 'anchor'
      : (stream && stream.firstElementChild === item ? 'recent' : '');
    item.outerHTML = data.html;
    highlightTimelineStatic(parent);
    if (cellLine) updateAsCellSummary(orderId, data.html, { line: cellLine, countDelta: 0 });
  } catch (err) {
    // 400(캡 초과)·403(타인 기록)에서 입력 원문을 잃지 않는다 — 폼을 연 채로 둔다.
    alert(String(err && err.message || err || '기록 수정 중 오류'));
  } finally {
    form.dataset.busy = '';
    if (submitBtn) submitBtn.disabled = false;
  }
}

// 수정 버튼 → 본문 자리에 인라인 폼(멱등: 이미 열려 있으면 무시).
function onLogEdit(e) {
  const btn = e.target.closest && e.target.closest('.as-tl-item__edit');
  if (!btn) return;
  const item = btn.closest('.as-tl-item');
  const body = item && item.querySelector('.as-tl-item__body');
  if (!body || item.querySelector('.as-tl-item__edit-form')) return;
  const form = document.createElement('form');
  form.className = 'as-tl-item__edit-form';
  form.setAttribute('data-foms-erp-no-shell', '');  // erp-shell GET submit 가로채기 회피
  form.innerHTML = '<textarea class="as-timeline__text erp-pro-input" rows="2" aria-label="기록 내용 수정"></textarea>'
    + '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>'
    + '<button type="button" class="btn btn-sm btn-link as-tl-item__edit-cancel">취소</button>';
  // innerHTML로 채운다: 본문은 서버 sanitize를 통과한 rich HTML이고 재저장 시 같은
  // sanitizer를 다시 타므로 왕복이 안정적이다. textContent면 서식(<b>/색)이 조용히 사라진다.
  // 단 검색 하이라이트가 실제로 삽입한 <mark class="as-search-highlight">는 화면 장식이지
  // 기록 본문이 아니다 — 사본에서 벗겨낸 뒤 시드해야 사용자가 정체불명 태그를 편집하지 않고
  // 저장 시 <mark>가 본문으로 굳지 않는다(sanitizer는 mark를 unwrap하지만 그 전에 노출된다).
  const seed = body.cloneNode(true);
  seed.querySelectorAll('mark.as-search-highlight')
    .forEach((mark) => mark.replaceWith(...mark.childNodes));
  const textEl = form.querySelector('.as-timeline__text');
  textEl.value = seed.innerHTML.trim();
  body.hidden = true;
  body.after(form);
  textEl.focus();
}

function onLogEditCancel(e) {
  const cancel = e.target.closest && e.target.closest('.as-tl-item__edit-cancel');
  if (!cancel) return;
  const item = cancel.closest('.as-tl-item');
  const form = item && item.querySelector('.as-tl-item__edit-form');
  if (!form) return;
  form.remove();
  const body = item.querySelector('.as-tl-item__body');
  if (body) body.hidden = false;
}
