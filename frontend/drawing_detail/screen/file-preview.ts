/** 전달 창과 수정 요청 창에서 고른 파일을 목록으로 보이고, 하나씩 뺀다. */
import { ask } from '../../shell/hub';
import { type Html, html, setHtml } from '../../shell/html';
import { setFiles } from './file-input';
import { notify } from './notice';
import { byId, MAX_REVISION_FILES } from './page';

/** 제품마다 시공일이 다른 주문이면 이 스크립트가 파일마다 제품을 묻는 줄을 대신 그린다. */
interface ItemLink {
  render(isNew: boolean): boolean;
}

const TRANSFER = 'dw-transfer-preview';

function thumbnail(file: File): Html {
  if (file.type.startsWith('image/')) {
    return html`<img src="${URL.createObjectURL(file)}" alt="${file.name}" style="width: 60px; height: 60px; object-fit: cover; border-radius: 4px;">`;
  }
  return html`<div class="d-flex align-items-center justify-content-center" style="width: 60px; height: 60px; background: #f8f9fa; border-radius: 4px;"><i class="fas fa-file fa-2x text-muted"></i></div>`;
}

function row(file: File, index: number, previewId: string, inputId: string): Html {
  return html`<div class="d-flex align-items-center gap-2 border rounded p-2 mb-1 bg-light">
    ${thumbnail(file)}
    <div class="flex-grow-1 text-truncate">
      <div class="small fw-bold text-truncate" title="${file.name}">${file.name}</div>
      <div class="small text-muted">${(file.size / 1024).toFixed(1)} KB</div>
    </div>
    <button type="button" class="btn btn-sm btn-outline-danger" data-file-index="${index}" data-dw-act="remove-file" data-dw-preview="${previewId}" data-dw-input="${inputId}">
      <i class="fas fa-times"></i>
    </button>
  </div>`;
}

function render(files: ArrayLike<File>, previewId: string, inputId: string): void {
  const preview = byId(previewId);
  if (!preview) return;
  preview.classList.toggle('d-none', !files.length);
  if (!files.length) {
    preview.textContent = '';
    return;
  }
  if (previewId === TRANSFER && ask<ItemLink>('FomsItemLink')?.render(true)) return;
  setHtml(preview, html`${Array.from(files, (file, index) => row(file, index, previewId, inputId))}`);
}

export function showTransferFiles(input: HTMLInputElement): void {
  render(input.files ?? [], TRANSFER, 'dw-transfer-files');
}

export function showRevisionFiles(input: HTMLInputElement): void {
  const files = input.files ?? [];
  if (files.length > MAX_REVISION_FILES) {
    notify(`참고 파일은 ${MAX_REVISION_FILES}개까지 올릴 수 있습니다. 지금 ${files.length}개를 골랐습니다.`, 'error');
  }
  render(files, 'dw-revision-preview', 'dw-revision-files');
}

/** 고른 파일에서 하나를 뺀다. 단추의 `data-file-index` 가 몇 번째 파일인지 말한다. */
export function removeFile(button: HTMLElement, previewId: string, inputId: string): void {
  const input = byId<HTMLInputElement>(inputId);
  const index = Number(button.dataset.fileIndex);
  if (input && Number.isInteger(index) && index >= 0) {
    if (!setFiles(input, Array.from(input.files ?? []).filter((_, at) => at !== index))) {
      notify('선택한 파일을 제거하지 못했습니다.', 'error');
      return;
    }
    render(input.files ?? [], previewId, inputId);
    return;
  }
  button.closest('.d-flex')?.remove();
  const preview = byId(previewId);
  if (preview && !preview.children.length) preview.classList.add('d-none');
}
