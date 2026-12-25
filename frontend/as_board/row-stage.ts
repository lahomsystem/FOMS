/** 이미 적은 기록에 사진을 더 붙인다. */
import { asKindOf, uploadAsLogFiles } from './chart-upload';
import { refreshRoundChart } from './round-chart';

export function ensureRowStage(item) {
  let stage = item.querySelector('.as-rchart-row__stage');
  if (!stage) {
    stage = document.createElement('div');
    stage.className = 'as-rchart-row__stage';
    // tabindex: 붙여넣기(paste)는 포커스한 곳에서 올라온다 — 스테이징이 포커스를 받아야 Ctrl+V 가 닿는다.
    stage.setAttribute('tabindex', '-1');
    stage.innerHTML = '<div class="as-rchart-row__stage-preview as-attach-order"></div>'
      + '<div class="foms-as-kind" role="group" aria-label="올리는 것"><button type="button" data-as-kind="" aria-pressed="true">사진</button><button type="button" data-as-kind="drawing" aria-pressed="false">도면</button></div>'
      + '<div class="as-rchart-row__stage-actions">'
      + '<button type="button" class="btn btn-sm btn-outline-secondary as-rchart-row__stage-pick">'
      + '<i class="fas fa-paperclip" aria-hidden="true"></i> 파일</button>'
      + '<span class="as-rchart-row__stage-hint">캡처는 Ctrl+V · 파일은 끌어다 놓기</span>'
      + '<button type="button" class="btn btn-sm btn-primary as-rchart-row__stage-send">올리기</button>'
      + '<button type="button" class="btn btn-sm btn-link as-rchart-row__stage-cancel">취소</button>'
      + '</div>';
    const text = item.querySelector('.as-rchart-row__text');
    (text || item).appendChild(stage);
  }
  if (!stage._asOrder && window.fomsAsAttachmentOrder) {
    stage._asOrder = window.fomsAsAttachmentOrder.mount(
      stage.querySelector('.as-rchart-row__stage-preview'), {});
  }
  return stage;
}

function clearRowStage(item) {
  const stage = item && item.querySelector('.as-rchart-row__stage');
  if (!stage) return;
  if (stage._asOrder) stage._asOrder.clear();
  stage.remove();
}

/** 스테이징에 파일을 넣는다. 미리보기 컨트롤러가 없으면 곧바로 올린다(옛 경로). */
export function stageAddFiles(item, files) {
  if (!item || !files || !files.length) return;
  const chart = item.closest('.as-rchart');
  const logId = item.dataset.logId;
  const orderId = chart && chart.dataset.orderId;
  if (!logId || !orderId) return;
  const stage = ensureRowStage(item);
  if (stage._asOrder) {
    stage._asOrder.addFiles(files);
    return;
  }
  uploadAsLogFiles(orderId, logId, files, null, { asKind: asKindOf(stage) }).then(function () {
    return refreshRoundChart(orderId);
  });
}

/** 파일 고르기 창 — 고른 파일은 스테이징으로 들어간다. */
function openRowFilePicker(item) {
  const picker = document.createElement('input');
  picker.type = 'file';
  picker.multiple = true;
  picker.accept = 'image/*,video/*,.pdf,.doc,.docx';
  picker.addEventListener('change', function () {
    stageAddFiles(item, this.files ? Array.from(this.files) : []);
  });
  picker.click();
}

// 이미 저장된 기록에 파일 추가(행 클립 버튼) — 스테이징을 열어 붙여넣기·끌어놓기·파일 고르기를 함께 받는다.
function onRowAttach(e) {
  const attach = e.target.closest && e.target.closest('.as-tl-item__attach');
  if (!attach) return;
  const item = attach.closest('.as-tl-item');
  const chart = attach.closest('.as-rchart');
  if (!item || !item.dataset.logId || !chart || !chart.dataset.orderId) return;
  const stage = ensureRowStage(item);
  try { stage.focus({ preventScroll: true }); } catch (err) { stage.focus(); }
}

// 스테이징 안 '파일' 버튼 — 옛 동선(클립 = 파일 창)을 그대로 남긴다.
function onStagePick(e) {
  const pick = e.target.closest && e.target.closest('.as-rchart-row__stage-pick');
  if (!pick) return;
  const item = pick.closest('.as-tl-item');
  if (item) openRowFilePicker(item);
}

function onStageSend(e) {
  const send = e.target.closest && e.target.closest('.as-rchart-row__stage-send');
  const cancel = e.target.closest && e.target.closest('.as-rchart-row__stage-cancel');
  if (!send && !cancel) return;
  const item = (send || cancel).closest('.as-tl-item');
  const chart = (send || cancel).closest('.as-rchart');
  if (cancel) { clearRowStage(item); return; }
  const stage = item && item.querySelector('.as-rchart-row__stage');
  const files = stage && stage._asOrder ? stage._asOrder.getFiles() : [];
  const logId = item && item.dataset.logId;
  const orderId = chart && chart.dataset.orderId;
  if (!files.length || !logId || !orderId) { clearRowStage(item); return; }
  const baseSort = item.querySelectorAll('.as-rchart-file-wrap').length;
  send.disabled = true;
  uploadAsLogFiles(orderId, logId, files, null, { baseSort: baseSort, asKind: asKindOf(stage) })
    .then(function () { return refreshRoundChart(orderId); })
    .finally(function () { send.disabled = false; });
}
