/** 기록의 사진 차례를 바꾸고, 도면인지 사진인지 바꾸고, 크게 본다. */
import { refreshRoundChart } from './round-chart';
import { showFeedback } from './state';
import { readTimelineJson } from './timeline';

function renumberFileWraps(row) {
  Array.from(row.querySelectorAll('.as-rchart-file-wrap')).forEach(function (wrap, idx) {
    const badge = wrap.querySelector('.as-attach-ord');
    if (badge) badge.textContent = String(idx + 1);
  });
}

async function persistFileOrder(row) {
  const item = row.closest('.as-tl-item');
  const chart = row.closest('.as-rchart');
  const orderId = chart && chart.dataset.orderId;
  const logId = item && item.dataset.logId;
  const ids = Array.from(row.querySelectorAll('.as-rchart-file-wrap'))
    .map(function (el) { return Number(el.dataset.attachmentId); })
    .filter(function (n) { return Number.isFinite(n) && n > 0; });
  if (!orderId || !logId || !ids.length) return;
  try {
    const res = await fetch(
      '/api/orders/' + encodeURIComponent(orderId) + '/attachments/reorder',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ as_log_id: logId, ids: ids }),
      }
    );
    const data = await readTimelineJson(res);
    if (!data.success) {
      showFeedback((data && data.message) || '순서 저장 실패', true);
      await refreshRoundChart(orderId);
    }
  } catch (err) {
    showFeedback((err && err.message) || '순서 저장 중 오류가 났습니다.', true);
    await refreshRoundChart(orderId);
  }
}

// ASKIND-01: 올린 그림을 사진 ↔ 도면으로 바꾼다. 서버가 받은 뒤에만 표시를 바꾼다.
async function onKindFlip(e) {
  const flip = e.target.closest && e.target.closest('.as-kind-flip');
  if (!flip || flip.disabled) return;
  e.preventDefault();
  const wrap = flip.closest('.as-rchart-file-wrap');
  const chart = flip.closest('.as-rchart');
  const orderId = chart && chart.dataset.orderId;
  const attId = wrap && wrap.dataset.attachmentId;
  if (!orderId || !attId) return;
  const toDrawing = flip.getAttribute('aria-pressed') !== 'true';
  flip.disabled = true;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(attId), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' }, // CSRF 는 전역 인터셉터가 붙인다
      credentials: 'same-origin',
      body: JSON.stringify({ as_kind: toDrawing ? 'drawing' : null }),
    });
    const data = await readTimelineJson(res);
    if (!data.success) throw new Error(data.error || data.message || '도면 표시를 바꾸지 못했습니다.');
    flip.setAttribute('aria-pressed', toDrawing ? 'true' : 'false');
    flip.classList.toggle('as-kind-flip--on', toDrawing);
    flip.title = toDrawing ? '도면입니다. 누르면 사진으로 바꿉니다' : '사진입니다. 누르면 도면으로 바꿉니다';
    const tag = wrap.querySelector('.foms-as-kind-tag');
    if (toDrawing && !tag) {
      const el = document.createElement('span');
      el.className = 'foms-as-kind-tag foms-as-kind-tag--on-thumb';
      el.textContent = '도면';
      wrap.insertBefore(el, flip);
    } else if (!toDrawing && tag) {
      tag.remove();
    }
  } catch (err) {
    showFeedback((err && err.message) || '도면 표시를 바꾸지 못했습니다.', true);
  } finally {
    flip.disabled = false;
  }
}

function onNudge(e) {
  const nudge = e.target.closest && e.target.closest('.as-attach-nudge');
  if (!nudge) return;
  e.preventDefault();
  const wrap = nudge.closest('.as-rchart-file-wrap');
  const row = nudge.closest('.as-rchart-row__files');
  if (!wrap || !row) return;
  const dir = Number(nudge.getAttribute('data-dir'));
  if (dir < 0 && wrap.previousElementSibling) row.insertBefore(wrap, wrap.previousElementSibling);
  else if (dir > 0 && wrap.nextElementSibling) row.insertBefore(wrap.nextElementSibling, wrap);
  else return;
  renumberFileWraps(row);
  persistFileOrder(row);
}

export let chartDragWrap = null;

function onOrderDragStart(e) {
  const wrap = e.target.closest && e.target.closest('.as-rchart-file-wrap[draggable="true"]');
  if (!wrap) return;
  chartDragWrap = wrap;
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
}

function onOrderDragOver(e) {
  if (!chartDragWrap) return;
  const row = e.target.closest && e.target.closest('.as-rchart-row__files');
  if (!row || !row.contains(chartDragWrap)) return;
  e.preventDefault();
}

function onOrderDrop(e) {
  const wrap = e.target.closest && e.target.closest('.as-rchart-file-wrap');
  const row = wrap && wrap.closest('.as-rchart-row__files');
  if (!wrap || !row || !chartDragWrap || wrap === chartDragWrap || !row.contains(chartDragWrap)) {
    return;
  }
  e.preventDefault();
  const wraps = Array.from(row.querySelectorAll('.as-rchart-file-wrap'));
  const fromIdx = wraps.indexOf(chartDragWrap);
  const toIdx = wraps.indexOf(wrap);
  if (fromIdx < 0 || toIdx < 0) return;
  if (fromIdx < toIdx) row.insertBefore(chartDragWrap, wrap.nextSibling);
  else row.insertBefore(chartDragWrap, wrap);
  chartDragWrap = null;
  renumberFileWraps(row);
  persistFileOrder(row);
}

function onOrderDragEnd() { chartDragWrap = null; }

// 기록 줄 썸네일 클릭 — 이미지 뷰어 SSOT(GlobalImageViewer)로 위임.
function onFileOpen(e) {
  const fileBtn = e.target.closest && e.target.closest('.as-rchart-file');
  if (!fileBtn) return;
  const row = fileBtn.closest('.as-rchart-row__files');
  const buttons = row ? Array.from(row.querySelectorAll('.as-rchart-file')) : [fileBtn];
  const index = buttons.indexOf(fileBtn);
  const images = buttons
    .filter(function (b) { return b.dataset.fileImage === '1'; })
    .map(function (b) { return { url: b.dataset.fileUrl, name: b.dataset.fileName, type: 'image' }; });
  if (fileBtn.dataset.fileImage === '1' && window.GlobalImageViewer && images.length) {
    const imageIndex = buttons
      .filter(function (b) { return b.dataset.fileImage === '1'; })
      .indexOf(fileBtn);
    window.GlobalImageViewer.open(images, imageIndex < 0 ? 0 : imageIndex);
    return;
  }
  if (fileBtn.dataset.fileUrl) window.open(fileBtn.dataset.fileUrl, '_blank', 'noopener');
  void index;
}
