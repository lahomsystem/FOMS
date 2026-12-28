/** 도면 수정 요청 창에서 참고 파일을 고르고, 끌어다 놓고, 붙여넣는 칸. */
import { type Html, html, setHtml } from '../../shell/html';

const LABEL = '수정 요청 참고 파일 업로드 영역. 파일을 클릭, 드래그 또는 붙여넣기로 추가할 수 있습니다.';
const PASTED_ENDINGS: Record<string, string> = {
  'image/jpeg': 'jpg',
  'image/webp': 'webp',
  'image/gif': 'gif',
  'application/pdf': 'pdf',
};

export const DROP_BOX = html`<div class="mb-3">
  <label class="form-label fw-bold">참고 이미지/파일 (선택)</label>
  <div class="mytask-drop rounded p-4 text-center mb-2" role="button" tabindex="0" aria-label="${LABEL}" data-drop>
    <i class="fas fa-cloud-upload-alt fa-2x text-muted mb-2" aria-hidden="true"></i>
    <div class="text-muted">파일을 드래그하거나 클릭하여 선택하세요 · Ctrl+V 붙여넣기 가능</div>
  </div>
  <input type="file" class="d-none" multiple data-foms-no-capture data-drop-input>
  <div data-drop-list></div>
  <div class="progress mytask-progress mt-2" data-progress hidden>
    <div class="progress-bar progress-bar-striped progress-bar-animated" role="progressbar" aria-valuemin="0" aria-valuemax="100"></div>
  </div>
</div>`;

/** 붙여넣은 그림은 이름이 모두 같거나 없어, 붙여넣은 때로 이름을 짓는다. */
function namedPaste(file: File, index: number): File {
  if (file.name && file.name !== 'image.png') return file;
  const now = new Date();
  const parts = [now.getFullYear(), now.getMonth() + 1, now.getDate(), now.getHours(), now.getMinutes(), now.getSeconds(), index + 1];
  const stamp = parts.map((part) => String(part).padStart(2, '0')).join('');
  const type = file.type || 'image/png';
  return new File([file], `clipboard-${stamp}.${PASTED_ENDINGS[type] ?? 'png'}`, { type });
}

function sizeText(bytes: number): string {
  return bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function rowOf(file: File, picture: string | undefined, index: number): Html {
  const shown = picture
    ? html`<img class="mytask-ref-pic" src="${picture}" alt="">`
    : html`<div class="mytask-ref-pic"><i class="fas fa-file fa-2x text-muted" aria-hidden="true"></i></div>`;
  return html`<div class="d-flex align-items-center gap-2 border rounded p-2 mb-1 bg-light">
    ${shown}
    <div class="flex-grow-1 text-truncate"><div class="small fw-bold text-truncate" title="${file.name}">${file.name}</div><div class="small text-muted">${sizeText(file.size)}</div></div>
    <button type="button" class="btn btn-sm btn-outline-danger" aria-label="${file.name} 빼기" data-drop-out="${index}"><i class="fas fa-times" aria-hidden="true"></i></button>
  </div>`;
}

function watchDrag(drop: HTMLElement, add: (files: File[]) => void): void {
  const setActive = (active: boolean): void => void drop.classList.toggle('is-active', active);
  drop.addEventListener('dragover', (event) => {
    event.preventDefault();
    setActive(true);
  });
  drop.addEventListener('dragleave', () => setActive(false));
  drop.addEventListener('drop', (event) => {
    event.preventDefault();
    setActive(false);
    add([...(event.dataTransfer?.files ?? [])]);
  });
}

function watchPick(drop: HTMLElement, input: HTMLInputElement, add: (files: File[]) => void): void {
  drop.addEventListener('click', () => input.click());
  drop.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    input.click();
  });
  input.addEventListener('change', () => {
    add([...(input.files ?? [])]);
    input.value = '';
  });
}

function watchPaste(dialog: HTMLElement, add: (files: File[]) => void): void {
  dialog.addEventListener('paste', ({ target, clipboardData }) => {
    // 표나 글을 메모에 붙이면 그림도 함께 실려 오는 일이 있다. 그때는 글만 붙인다.
    if (target instanceof HTMLTextAreaElement && clipboardData?.types.includes('text/plain')) return;
    add([...(clipboardData?.files ?? [])].map(namedPaste));
  });
}

/** 참고 파일을 받는다. 지금 담긴 파일을 돌려주는 함수를 준다. */
export function watchFiles(dialog: HTMLElement): () => File[] {
  const drop = dialog.querySelector<HTMLElement>('[data-drop]');
  const input = dialog.querySelector<HTMLInputElement>('[data-drop-input]');
  const list = dialog.querySelector<HTMLElement>('[data-drop-list]');
  if (!drop || !input || !list) return () => [];
  const pictures = new Map<File, string | undefined>();

  const draw = (): void => setHtml(list, html`${[...pictures].map(([file, picture], i) => rowOf(file, picture, i))}`);
  const add = (files: File[]): void => {
    for (const file of files) pictures.set(file, file.type.startsWith('image/') ? URL.createObjectURL(file) : undefined);
    draw();
  };
  const remove = (file: File): void => {
    const picture = pictures.get(file);
    if (picture) URL.revokeObjectURL(picture);
    pictures.delete(file);
  };

  watchDrag(drop, add);
  watchPick(drop, input, add);
  watchPaste(dialog, add);
  list.addEventListener('click', ({ target }) => {
    const button = target instanceof Element ? target.closest<HTMLElement>('[data-drop-out]') : null;
    const file = button && [...pictures.keys()][Number(button.dataset.dropOut)];
    if (!file) return;
    remove(file);
    draw();
    drop.focus();
  });
  dialog.addEventListener('hidden.bs.modal', () => [...pictures.keys()].forEach(remove));
  return () => [...pictures.keys()];
}
