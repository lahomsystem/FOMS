/** 기록을 새로 적는다. */
import { submitBillingDecision } from './billing-decision';
import { dockController, dockFiles, renderDockPreview } from './chart-dock';
import { asKindOf, uploadAsLogFiles } from './chart-upload';
import { highlightTimelineStatic } from './highlight';
import { submitLogEdit } from './log-edit';
import { orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { updateAsCellSummary } from './timeline-cell';
import { readTimelineJson } from './timeline';

/** quick-add 폼 1건 전송 → 성공 시 응답 html을 스트림 맨 앞에 낙관적 삽입. */
async function submitQuickAdd(form) {
  // 재진입 가드: 버튼 disabled는 키보드 단축키 경로를 막지 못한다. as_log는 append-only라
  // 연타 한 번이 중복 기록을 남긴다(삭제는 소프트 삭제여서 감춰질 뿐 되돌려지지 않는다).
  if (!form || form.dataset.busy === '1') return;
  const orderId = orderIdOf(form);
  const textEl = form.querySelector('.as-timeline__text');
  const typeEl = form.querySelector('.as-timeline__type');
  const text = (textEl && textEl.value || '').trim();
  if (!orderId || !text) return;
  const chart = form.closest('.as-rchart'); // ver7 차트 표면 분기(T15c)
  const stream = form.parentElement.querySelector('.as-timeline__stream');
  const submitBtn = form.querySelector('.as-timeline__submit');
  form.dataset.busy = '1';
  if (submitBtn) submitBtn.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/log', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      body: JSON.stringify({ type: (typeEl && typeEl.value) || 'memo', text: text }),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.message || '기록 추가 실패');
    // 첨부는 기록 저장 성공 뒤에만 올린다 — 먼저 올리면 결합할 항목 id 가 없다.
    const pending = dockFiles(form);
    if (pending.length && data.entry && data.entry.id) {
      await uploadAsLogFiles(
        orderId, data.entry.id, pending, form.querySelector('.as-rchart-dock__status'),
        { asKind: asKindOf(form) });
      const fileInput = form.querySelector('.as-rchart-dock__file');
      if (fileInput) fileInput.value = '';
      const ctl = dockController(form);
      if (ctl) ctl.clear();
      else renderDockPreview(form);
    }
    if (stream) {
      stream.insertAdjacentHTML('afterbegin', data.html); // optimistic prepend
      highlightTimelineStatic(stream);
      // 첫 기록이면 "기록 없음" 안내가 새 항목 옆에 남는다 — 서버 재렌더 없이 치운다.
      const empty = form.parentElement.querySelector('.as-timeline__empty');
      if (empty) empty.remove();
    }
    // 접힘 셀 요약도 같이 민다 — 확장 행을 닫는 순간 옛 요약만 남으면 안 된다.
    updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
    textEl.value = '';
    if (chart) {
      // 차트: 슬롯 칩·회차 표가 함께 변한다 — 재조회 1회로 정합(유형은 기억 유지).
      await refreshRoundChart(orderId);
    } else if (typeEl) {
      typeEl.value = 'memo'; // 구 표면: 저장 후 memo 리셋(스펙 5.5)
    }
  } catch (err) {
    // 입력 텍스트는 지우지 않는다 — 재시도 가능해야 한다.
    alert(String(err && err.message || err || '기록 추가 중 오류'));
  } finally {
    form.dataset.busy = '';
    if (submitBtn) submitBtn.disabled = false;
  }
}

function onChartSubmit(e) {
  const quickAdd = e.target.closest && e.target.closest('.as-timeline__quick-add');
  if (quickAdd) { e.preventDefault(); submitQuickAdd(quickAdd); return; }
  const editForm = e.target.closest && e.target.closest('.as-tl-item__edit-form');
  if (editForm) { e.preventDefault(); submitLogEdit(editForm); return; }
  const billingForm = e.target.closest && e.target.closest('.as-billing-form');
  if (billingForm) { e.preventDefault(); submitBillingDecision(billingForm); }
}

// Ctrl/⌘+Enter 단축키. 한글 IME 조합 확정 Enter가 전송으로 새지 않도록 isComposing·229 가드.
function onChartKey(e) {
  const textEl = e.target.closest && e.target.closest('.as-timeline__text');
  if (!textEl) return;
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) {
    e.preventDefault();
    const quickAdd = textEl.closest('.as-timeline__quick-add');
    if (quickAdd) { submitQuickAdd(quickAdd); return; }
    submitLogEdit(textEl.closest('.as-tl-item__edit-form'));
  }
}

// T15 원탭 프리셋: 초안 주입 + 유형 설정 + focus 까지만. **자동 전송 금지** —
// as_log 는 append-only(삭제 API 없음)라 오탭 한 번이 영구 기록이 된다. 사람이 문장을
// 다듬고 스스로 전송하는 것이 이 기능의 본체이고, 프리셋은 타이핑만 줄인다.
function onPreset(e) {
  const preset = e.target.closest && e.target.closest('.as-tl-preset');
  if (!preset) return;
  const timeline = preset.closest('.as-timeline');
  const form = timeline && timeline.querySelector('.as-timeline__quick-add');
  if (!form) return;
  const textEl = form.querySelector('.as-timeline__text');
  const typeEl = form.querySelector('.as-timeline__type');
  if (typeEl) typeEl.value = preset.dataset.type || 'memo';
  if (textEl) {
    // 비파괴 주입: 타이핑 중이던 원고를 덮지 않고 뒤에 잇는다(입력 손실 0).
    // value 대입은 undo 스택을 어차피 끊으므로, 최소한 글자는 잃지 않게 한다.
    const prev = textEl.value.trim();
    textEl.value = prev
      ? prev + ' ' + (preset.dataset.text || '')
      : (preset.dataset.text || '');
    textEl.focus(); // 수기 수정 후 저장 — 전송은 사람이 한다
  }
}
