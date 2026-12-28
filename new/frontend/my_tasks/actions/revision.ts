/** 도면팀에 도면을 고쳐 달라고 하는 창. */
import { html } from '../../shell/html';
import type { Confirm, DrawingFile } from '../lib/types';
import { type Answer, failed, send } from './call';
import { makeDialog, onSubmit, openDialog, showError, submit, writtenMemo } from './dialog';
import { DROP_BOX, watchFiles } from './revision-files';
import { targetsHtml, watchTargets } from './revision-targets';
import { type Uploaded, uploadAll } from './upload';

const MOST_FILES = 20;

function showProgress(dialog: HTMLElement, percent: number | null): void {
  const box = dialog.querySelector<HTMLElement>('[data-progress]');
  const bar = box?.querySelector<HTMLElement>('.progress-bar');
  if (!box || !bar) return;
  box.hidden = percent === null;
  const text = `${Math.round(percent ?? 0)}%`;
  bar.style.width = text;
  bar.textContent = text;
  bar.setAttribute('aria-valuenow', String(Math.round(percent ?? 0)));
}

interface Request {
  note: string;
  targets: DrawingFile[];
  files: File[];
}

/** 파일이 하나라도 못 올라가면 요청을 보내지 않는다. 도면팀이 빠진 줄 모르고 고치게 된다. */
async function sendRevision(dialog: HTMLElement, id: number, request: Request, uploaded: Uploaded): Promise<Answer> {
  const lost = await uploadAll(id, request.files, uploaded, (percent) => showProgress(dialog, percent));
  showProgress(dialog, null);
  if (lost.length) return failed(`${lost.join(', ')} 파일을 올리지 못했습니다. 다시 눌러 주세요.`);
  const keys = request.targets.map(({ key }) => key);
  return send(`/api/orders/${id}/request-revision`, {
    note: request.note,
    files: request.files.map((file) => uploaded.get(file)),
    target_drawing_keys: keys.length ? keys : null,
  });
}

function dialogFor({ files }: Confirm): HTMLElement {
  return makeDialog({
    size: 'modal-xl modal-fullscreen-sm-down modal-dialog-scrollable',
    title: html`<i class="fas fa-undo" aria-hidden="true"></i> <span>수정 요청</span>`,
    body: html`<div class="modal-body">
      ${targetsHtml(files)}
      <div class="mb-3">
        <label class="form-label fw-bold" for="mytask-memo">수정 요청 메모 (필수)</label>
        <textarea class="form-control" id="mytask-memo" rows="4" placeholder="예: 거실장 높이 2400으로 변경 필요"></textarea>
        <div class="mytask-err" data-mytask-error role="alert"></div>
      </div>
      ${DROP_BOX}
    </div>`,
    submit: html`<button type="button" class="btn btn-danger" data-mytask-submit>수정 요청 보내기</button>`,
  });
}

/** 보내기 전에 막을 까닭. 없으면 빈 글자. */
function problemOf(order: Confirm, { targets, files }: Request): string {
  if (files.length > MOST_FILES) return `참고 파일은 ${MOST_FILES}개까지 올릴 수 있습니다. 파일을 줄여 주세요.`;
  if (order.files.length > 1 && !targets.length) return '여러 도면이 있을 때는 대상 도면을 선택해야 합니다.';
  return '';
}

export function askRevision(order: Confirm, pressed: HTMLElement): void {
  const dialog = dialogFor(order);
  const targets = watchTargets(dialog, order.files);
  const files = watchFiles(dialog);
  const uploaded: Uploaded = new Map();
  onSubmit(dialog, () => {
    const note = writtenMemo(dialog, '수정 요청 메모를 입력해주세요.');
    if (!note) return;
    const request = { note, targets: targets(), files: files() };
    const problem = problemOf(order, request);
    if (problem) showError(dialog, problem);
    else void submit(dialog, () => sendRevision(dialog, order.id, request, uploaded), '수정 요청 전송 완료');
  });
  openDialog(dialog, pressed);
}
