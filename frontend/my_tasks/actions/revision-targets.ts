/** 도면 수정 요청 창에서 고칠 도면을 고르는 칸. */
import { type Html, NOTHING, html, setHtml } from '../../shell/html';
import { openBigPhotos } from '../../shell/shared-scripts';
import type { DrawingFile } from '../lib/types';

const EMPTY_STAGE = html`<div class="text-muted small py-4 text-center">아래 도면을 선택하면 크게 표시됩니다.</div>`;
const PICTURE = /\.(jpe?g|png|gif|webp|bmp|svg|heic|heif)$/i;

function isPicture({ name }: DrawingFile): boolean {
  return PICTURE.test(name);
}

function cardOf(file: DrawingFile): Html {
  const picture = file.thumb
    ? html`<img src="${file.thumb}" alt="" loading="lazy" decoding="async">`
    : html`<div class="d-flex align-items-center justify-content-center h-100"><i class="fas fa-file fa-2x text-muted" aria-hidden="true"></i></div>`;
  return html`<div class="col-6 col-md-4">
    <div class="mytask-target rounded p-2 text-center" role="button" tabindex="0" aria-pressed="false" data-target-no="${file.no}">
      <div class="mytask-target-pic mb-2">${picture}</div>
      <div class="mytask-target-no fw-bold small">${file.no}번</div>
      <div class="small text-muted text-truncate" title="${file.name}">${file.name}</div>
    </div>
  </div>`;
}

export function targetsHtml(files: DrawingFile[]): Html {
  const all = html`<button type="button" class="btn btn-sm btn-outline-secondary" data-target-all><i class="fas fa-check-square" aria-hidden="true"></i> 전체 선택</button>`;
  return html`<div class="mb-3" data-targets>
    <label class="form-label fw-bold">대상 도면 선택 (다중 선택 가능)</label>
    <div class="mb-2" data-target-stage>${EMPTY_STAGE}</div>
    <div class="row g-2 mb-2">${files.map(cardOf)}</div>
    ${files.length > 1 ? all : NOTHING}
    <div class="form-text">수정이 필요한 도면을 선택하세요. 도면이 2장 이상이면 꼭 골라요.</div>
  </div>`;
}

function stageOf(file: DrawingFile | undefined): Html {
  if (!file) return EMPTY_STAGE;
  if (isPicture(file)) return html`<img class="mytask-stage-img" src="${file.view}" alt="${file.name}" title="눌러서 크게 보기">`;
  return html`<div class="text-center py-4">
    <i class="fas fa-file-alt fa-3x text-secondary mb-2" aria-hidden="true"></i>
    <div class="small text-muted">${file.name}</div>
    <a class="btn btn-sm btn-outline-primary mt-2" href="${file.view}" target="_blank" rel="noopener">파일 열기</a>
  </div>`;
}

function openStage(files: DrawingFile[], shown: DrawingFile | undefined): void {
  const pictures = files.filter(isPicture);
  const photos = pictures.map(({ view, name, key }) => ({ view_url: view, filename: name, key }));
  openBigPhotos(photos, Math.max(0, pictures.findIndex((file) => file === shown)));
}

/** 카드를 고르게 한다. 고른 도면을 차례대로 돌려주는 함수를 준다. */
export function watchTargets(dialog: HTMLElement, files: DrawingFile[]): () => DrawingFile[] {
  const picked = new Set<DrawingFile>();
  let shown: DrawingFile | undefined;
  const box = dialog.querySelector<HTMLElement>('[data-targets]');
  const inOrder = (): DrawingFile[] => files.filter((file) => picked.has(file));

  function draw(): void {
    box?.querySelectorAll<HTMLElement>('[data-target-no]').forEach((card, i) => {
      const file = files[i];
      card.setAttribute('aria-pressed', String(file !== undefined && picked.has(file)));
    });
    const stage = box?.querySelector('[data-target-stage]');
    if (stage) setHtml(stage, stageOf(shown));
  }

  function toggle(file: DrawingFile): void {
    if (picked.delete(file)) shown = inOrder()[0];
    else {
      picked.add(file);
      shown = file;
    }
    draw();
  }

  function toggleAll(): void {
    const isAll = picked.size === files.length;
    picked.clear();
    if (!isAll) files.forEach((file) => picked.add(file));
    [shown] = inOrder();
    draw();
  }

  function press(target: Element): boolean {
    const no = target.closest<HTMLElement>('[data-target-no]')?.dataset.targetNo;
    const file = files.find((one) => String(one.no) === no);
    if (file) toggle(file);
    return file !== undefined;
  }

  box?.addEventListener('click', ({ target }) => {
    if (!(target instanceof Element) || press(target)) return;
    if (target.closest('[data-target-all]')) toggleAll();
    else if (target.matches('[data-target-stage] img')) openStage(files, shown);
  });
  box?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    if (event.target instanceof Element && press(event.target)) event.preventDefault();
  });
  return inOrder;
}
