/**
 * AS 접수 창을 여닫고 단추를 묶는다. 처음 접수 · 다시 접수 · 고치기에 같은 창을 쓴다.
 * 사진 단추는 직원 화면의 photo-capture.js 와 똑같이 움직인다. 그 파일은 화면의 모든 사진 칸에 카메라를 붙여
 * 협력사의 다른 칸에서 갤러리를 열지 못하게 하므로 불러오지 않고, 이 창 안에서만 같은 일을 한다.
 */
import { ask } from '../../shell/hub';
import { call, postJson } from './as-receive-call';
import { countPicks, fill, part, say } from './as-receive-form';
import { retry, submit } from './as-receive-send';
import type { AsView, AsWindow, Attachments, Mode } from './as-receive-form';

/** AS 를 받을 수 없는 주문이면 할 일(`mode`)이 비어 온다. */
type Opened = Omit<AsView, 'mode'> & { mode: Mode | null };

const canReceive = (view: Opened): view is AsView => Boolean(view.mode);

function windowOf(modal: HTMLElement): AsWindow {
  const order = ask<{ mount(box: HTMLElement): Attachments }>('fomsAsAttachmentOrder');
  return {
    modal,
    content: part(modal, '#ppAsContent'),
    note: part(modal, '#ppAsChangeNote'),
    recurrence: part(modal, '#ppAsRecurrence'),
    submit: part(modal, '[data-pp-asm-submit]'),
    retry: part(modal, '[data-pp-asm-retry]'),
    attachments: order?.mount(part(modal, '#ppAsPreview')) ?? null,
    base: '',
    view: null,
    busy: false,
    done: false,
    retryNote: '',
  };
}

async function openAs(as: AsWindow, base: string): Promise<void> {
  if (as.busy) return;
  as.base = base;
  say(as, '');
  try {
    const view = await call<Opened>(base);
    if (!canReceive(view)) {
      window.alert('지금은 AS 를 접수할 수 없습니다. 시공이 끝난 주문만 받습니다.');
      return;
    }
    as.view = view;
    fill(as, view);
    as.modal.hidden = false;
    document.body.classList.add('pp-asm-open');
    as.content.focus({ preventScroll: true });
  } catch (error) {
    window.alert((error as Error).message);
  }
}

function closeAs(as: AsWindow): void {
  if (as.busy) return;
  as.modal.hidden = true;
  document.body.classList.remove('pp-asm-open');
  if (as.done) window.location.reload();
}

/** 붙여넣은 그림. 화면을 찍어 붙이면 이름이 모두 `image.png` 라서 서로 다른 이름을 붙인다. */
function clipboardImages(event: ClipboardEvent): File[] {
  return Array.from(event.clipboardData?.items ?? []).flatMap((item, index) => {
    const file = item.kind === 'file' && item.type.startsWith('image/') ? item.getAsFile() : null;
    if (!file) return [];
    const name = file.name && file.name !== 'image.png' ? file.name : `paste-${Date.now()}-${index}.png`;
    return [new File([file], name, { type: file.type })];
  });
}

/** 글을 적는 칸에서는 붙여넣기를 가로채지 않는다. */
function onPaste(as: AsWindow, event: ClipboardEvent): void {
  if (document.activeElement === as.content || document.activeElement === as.note) return;
  const files = clipboardImages(event);
  if (!files.length) return;
  event.preventDefault();
  as.attachments?.addFiles(files);
}

function loadPrev({ modal, content, view }: AsWindow): void {
  if (!view?.prev?.symptom) return;
  content.value = view.prev.symptom;
  part(modal, '[data-pp-asm-load-hint]').hidden = false;
  content.focus();
}

function bindFiles({ modal, attachments }: AsWindow, action: string, selector: string): void {
  const input = part<HTMLInputElement>(modal, selector);
  part(modal, `[data-action="${action}"]`).addEventListener('click', () => { input.click(); });
  input.addEventListener('change', () => {
    if (input.files?.length) attachments?.addFiles(Array.from(input.files));
    input.value = ''; // 같은 파일을 다시 골라도 change 가 일어나게
  });
}

function bindWindow(as: AsWindow): void {
  const { modal } = as;
  bindFiles(as, 'camera', '#ppAsFiles');
  bindFiles(as, 'gallery', '.foms-photo-capture__gallery-input');
  modal.addEventListener('paste', (event) => { onPaste(as, event); });
  modal.addEventListener('change', ({ target }) => { if ((target as Element).closest('[data-pp-asm-pick-list]')) countPicks(modal); });
  modal.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeAs(as); });
  modal.addEventListener('click', ({ target }) => { if ((target as Element).closest('[data-pp-asm-close]')) closeAs(as); });
  part(modal, '[data-pp-asm-load-prev]').addEventListener('click', () => { loadPrev(as); });
  as.submit.addEventListener('click', () => { void submit(as); });
  as.retry.addEventListener('click', () => { void retry(as); });
  // 손가락으로 쓰는 기기에는 Ctrl+V 가 없다.
  if (window.matchMedia('(pointer: coarse)').matches) part(modal, '[data-pp-asm-paste]').hidden = true;
}

/** 창을 열지 않고 화면에 있는 단추로 AS방에 다시 보낸다. */
async function pushAgain(button: HTMLButtonElement): Promise<void> {
  button.disabled = true;
  try {
    const { push_note: note } = await postJson<{ push_note?: string }>(button.dataset.ppAsPush!, {});
    window.alert(note || 'AS방에 보냈습니다.');
    window.location.reload();
  } catch (error) {
    window.alert((error as Error).message);
    button.disabled = false;
  }
}

function onPageClick(as: AsWindow, event: MouseEvent): void {
  const target = event.target as Element;
  const opener = target.closest<HTMLElement>('[data-pp-as-open]');
  if (opener) {
    event.preventDefault();
    event.stopPropagation();
    void openAs(as, opener.dataset.ppAsOpen!);
    return;
  }
  const pusher = target.closest<HTMLButtonElement>('[data-pp-as-push]');
  if (!pusher || as.busy) return;
  event.preventDefault();
  void pushAgain(pusher);
}

/** 창이 있는 화면에서만 묶는다. 두 번 불러도 단추는 한 번만 묶인다. */
export function bindAsReceive(): void {
  const modal = document.querySelector<HTMLElement>('[data-pp-asm]');
  if (!modal || modal.dataset.started) return;
  modal.dataset.started = 'true';
  const as = windowOf(modal);
  bindWindow(as);
  document.addEventListener('click', (event) => { onPageClick(as, event); });
}
