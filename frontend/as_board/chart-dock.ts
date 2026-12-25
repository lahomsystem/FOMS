/** 새 기록 칸에 사진을 고르거나 붙여 넣거나 끌어다 놓는다. */
import { chartDragWrap } from './chart-files';
import { ensureRowStage, stageAddFiles } from './row-stage';

export function dockController(form) {
  if (!form) return null;
  if (form._asOrder) return form._asOrder;
  const box = form.querySelector('.as-rchart-dock__preview');
  if (!box || !window.fomsAsAttachmentOrder) return null;
  form._asOrder = window.fomsAsAttachmentOrder.mount(box, {});
  return form._asOrder;
}

/** quick-add 폼에 담긴 파일 목록(제출 전). 미리보기는 로컬 objectURL. */
export function dockFiles(form) {
  const ctl = dockController(form);
  if (ctl) return ctl.getFiles();
  const input = form && form.querySelector('.as-rchart-dock__file');
  return input && input.files ? Array.from(input.files) : [];
}

export function renderDockPreview(form) {
  const ctl = dockController(form);
  if (ctl) return;
  const box = form && form.querySelector('.as-rchart-dock__preview');
  if (!box) return;
  const files = dockFiles(form);
  if (!files.length) {
    box.innerHTML = '';
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.innerHTML = files.map(function (f) {
    const name = typeof escapeHtml === 'function' ? escapeHtml(f.name) : f.name;
    let inner = '<span class="as-rchart-dock__preview-name">' + name + '</span>';
    if (f.type && f.type.indexOf('image/') === 0) {
      try {
        inner = '<img src="' + URL.createObjectURL(f) + '" alt="' + name + '">';
      } catch (err) { /* objectURL 미지원 브라우저는 파일명 표기로 남는다 */ }
    }
    return '<div class="as-rchart-dock__preview-item" title="' + name + '">' + inner + '</div>';
  }).join('');
}

function onDockPick(e) {
  const pick = e.target.closest && e.target.closest('.as-rchart-dock__pick');
  if (!pick) return;
  const input = pick.closest('.as-timeline__quick-add')?.querySelector('.as-rchart-dock__file');
  if (input) input.click();
}

/** 클립보드에서 이미지만 골라 File[] 로. erporder 와 같은 규칙(image/* item 만). */
function dockClipboardImageFiles(event) {
  const items = event && event.clipboardData && event.clipboardData.items;
  if (!items || !items.length) return [];
  const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
  const files = [];
  for (let i = 0; i < items.length; i++) {
    const item = items[i];
    if (!item || item.kind !== 'file' || String(item.type || '').indexOf('image/') !== 0) continue;
    const raw = item.getAsFile();
    if (!raw) continue;
    const type = raw.type || item.type || 'image/png';
    const ext = type === 'image/jpeg' ? 'jpg'
      : type === 'image/webp' ? 'webp'
        : type === 'image/gif' ? 'gif' : 'png';
    const name = 'capture-' + stamp + (files.length ? '-' + (files.length + 1) : '') + '.' + ext;
    try {
      files.push(new File([raw], name, { type: type, lastModified: Date.now() }));
    } catch (err) {
      files.push(raw); // File 생성자 미지원 브라우저는 원본 이름 그대로
    }
  }
  return files;
}

/** 미리보기 컨트롤러가 없는 경우의 대비 경로 — 파일 인풋에 직접 합친다. */
function dockAppendToInput(form, files) {
  const input = form && form.querySelector('.as-rchart-dock__file');
  if (!input) return;
  try {
    const dt = new DataTransfer();
    Array.from(input.files || []).concat(files).forEach(function (f) { dt.items.add(f); });
    input.files = dt.files;
  } catch (err) {
    return; // DataTransfer 미지원이면 붙여넣기 첨부는 포기(파일 버튼은 그대로 동작)
  }
  renderDockPreview(form);
}

/** 첨부를 받는 자리 찾기 — 새 기록 입력 도크, 또는 이미 저장된 기록의 스테이징. */
function attachTargetFrom(el) {
  if (!el || typeof el.closest !== 'function') return null;
  const dock = el.closest('.as-rchart-dock');
  if (dock) return { kind: 'dock', el: dock };
  const stage = el.closest('.as-rchart-row__stage');
  if (stage) return { kind: 'stage', el: stage, item: stage.closest('.as-tl-item') };
  return null;
}

/** 찾은 자리에 파일을 넣고 한 번 깜빡인다. */
function attachFilesToTarget(target, files) {
  if (!target || !files.length) return;
  if (target.kind === 'dock') {
    const ctl = dockController(target.el);
    if (ctl) ctl.addFiles(files);
    else dockAppendToInput(target.el, files);
  } else {
    stageAddFiles(target.item, files);
  }
  target.el.classList.add('is-paste-hit');
  setTimeout(function () { target.el.classList.remove('is-paste-hit'); }, 700);
}

// 캡처 붙여넣기 — 입력 도크나 스테이징 안에 포커스가 있으면 Ctrl/⌘+V 로 바로 첨부한다.
// 클립보드에 이미지가 없으면 막지 않는다(텍스트 붙여넣기 그대로).
function onPaste(e) {
  const target = attachTargetFrom(e.target) || attachTargetFrom(document.activeElement);
  if (!target) return;
  const files = dockClipboardImageFiles(e);
  if (!files.length) return;
  e.preventDefault();
  attachFilesToTarget(target, files);
}

/** 바깥에서 끌고 온 파일인지 — 차트 안 첨부 순서 바꾸기(내부 드래그)와 가른다. */
function isExternalFileDrag(e) {
  const dt = e.dataTransfer;
  if (!dt || chartDragWrap) return false;
  const types = dt.types ? Array.from(dt.types) : [];
  return types.indexOf('Files') >= 0;
}

/** 끌어다 놓기를 받는 자리 — 기록 행에 그냥 떨어뜨리면 스테이징을 연다. */
function dropTargetFrom(el) {
  const target = attachTargetFrom(el);
  if (target) return target;
  if (!el || typeof el.closest !== 'function') return null;
  const item = el.closest('.as-tl-item');
  if (!item || !item.dataset.logId) return null;
  return { kind: 'stage', el: item, item: item };
}

// 끌어다 놓기 — dragover 에서 막아 주지 않으면 브라우저가 파일을 그냥 연다.
function onFileDragOver(e) {
  if (!isExternalFileDrag(e)) return;
  const target = dropTargetFrom(e.target);
  if (!target) return;
  e.preventDefault();
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
  target.el.classList.add('is-drop-over');
}

function onFileDragLeave(e) {
  const target = dropTargetFrom(e.target);
  if (target) target.el.classList.remove('is-drop-over');
}

function onFileDrop(e) {
  if (!isExternalFileDrag(e)) return;
  const target = dropTargetFrom(e.target);
  if (!target) return;
  e.preventDefault();
  target.el.classList.remove('is-drop-over');
  const files = e.dataTransfer && e.dataTransfer.files
    ? Array.from(e.dataTransfer.files) : [];
  if (!files.length) return;
  if (target.kind === 'stage' && target.item && target.el === target.item) {
    // 기록 행에 바로 떨어뜨린 경우 — 스테이징을 열고 그쪽으로 넣는다.
    const stage = ensureRowStage(target.item);
    attachFilesToTarget({ kind: 'stage', el: stage, item: target.item }, files);
    try { stage.focus({ preventScroll: true }); } catch (err) { stage.focus(); }
    return;
  }
  attachFilesToTarget(target, files);
}

function onDockChange(e) {
  const input = e.target.closest && e.target.closest('.as-rchart-dock__file');
  if (!input) return;
  const form = input.closest('.as-timeline__quick-add');
  const ctl = dockController(form);
  const picked = Array.from(input.files || []);
  if (ctl) ctl.addFiles(picked);
  else renderDockPreview(form);
  input.value = '';
}
