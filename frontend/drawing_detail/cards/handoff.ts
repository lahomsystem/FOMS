/** 휴대폰 작업실 상세에서 도면과 참고 사진을 크게 보고, PC 화면에 있는 단추를 대신 누르고, 수정 요청을 반영했다고 적는다. */
import { reasonText } from '../../shell/api';
import { openBigPhotos, toast } from '../../shell/shared-scripts';
import { askServer } from './server';

interface Picture {
  view_url: string;
  download_url?: string;
  filename?: string;
  key?: string;
}

/** 휴대폰 단추가 대신 누르는 PC 단추. 묻기와 저장과 안내는 PC 단추가 맡는다. */
const PC_BUTTONS: Record<string, string | undefined> = {
  confirm: 'btn-confirm-receipt',
  cancel: 'btn-cancel-transfer',
  'cancel-revision': 'btn-cancel-revision',
  'drawing-room-push': 'dw-btn-drawing-room-push',
};

/** 이 주문의 도면 전체. 읽을 수 없으면 비운다. 그때는 누른 도면 한 장만 연다. */
function allPictures(root: Element | null): Picture[] {
  const text = root?.getAttribute('data-foms-drawing-handoff-files');
  if (!text) return [];
  try {
    const list = JSON.parse(text) as unknown;
    return Array.isArray(list) ? list as Picture[] : [];
  } catch (error) {
    console.warn('[drawing-handoff] 도면 목록 파싱 실패 — 단일 도면으로 열기', error);
    return [];
  }
}

function pictureOf(button: Element): Picture {
  const read = (name: string): string => button.getAttribute(`data-handoff-${name}`) || '';
  return { view_url: read('view-url'), download_url: read('download-url'), filename: read('filename') || 'drawing', key: read('key') };
}

/** 크게 본다. 도면은 이 주문의 도면끼리, 수정 요청의 참고 사진은 그 말풍선의 사진끼리 넘겨 본다. */
function openPicture(button: Element): void {
  const picture = pictureOf(button);
  if (!picture.view_url) return;
  const group = button.closest('[data-handoff-ref-group]');
  const pictures = group
    ? Array.from(group.querySelectorAll('[data-drawing-handoff-open]'), pictureOf).filter((one) => one.view_url)
    : allPictures(button.closest('[data-foms-drawing-handoff-files]'));
  const index = pictures.findIndex(({ key, view_url: url }) => (key && key === picture.key) || url === picture.view_url);
  if (index < 0) openBigPhotos([picture], 0);
  else openBigPhotos(pictures, index);
}

/** 수정 요청 창에서 지금 보던 도면만 골라 둔다. */
function chooseRevisionTarget(key: string): void {
  if (!key) return;
  document.querySelectorAll('#dw-revision-target-cards .drawing-target-card').forEach((card) => {
    const box = card.querySelector<HTMLInputElement>('.revision-target-checkbox');
    const isChosen = box?.value === key;
    card.classList.toggle('selected', isChosen);
    if (box) box.checked = isChosen;
  });
}

/** 수정 요청을 반영했는지 적는다. 저장되면 새로 읽어 아래쪽 단추를 서버가 정한 대로 바꾼다. */
async function saveRevisionCheck(button: HTMLButtonElement): Promise<void> {
  const { orderId, requestAt, byUserId, nextChecked } = button.dataset;
  if (button.disabled || !orderId || !requestAt) return;
  button.disabled = true;
  const { body } = await askServer(`/api/orders/${encodeURIComponent(orderId)}/request-revision-check`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ request_at: requestAt, by_user_id: byUserId ? Number(byUserId) : null, checked: nextChecked === 'true' }),
  });
  if (body?.success) {
    window.location.reload();
    return;
  }
  toast(!body
    ? '반영 체크 저장 중 오류가 발생했습니다. 잠시 후 다시 눌러 주세요.'
    : reasonText(body.message) || '반영 체크 저장에 실패했습니다.');
  button.disabled = false;
}

/** 알림을 눌러 들어왔을 때 짚어 준 수정 요청으로 옮긴다. PC 화면에서는 휴대폰 화면이 숨어 있으니 옮기지 않는다. */
export function scrollToHighlighted(): void {
  const message = document.querySelector<HTMLElement>('.foms-drawing-handoff .foms-drawing-thread__msg.is-highlight');
  if (message?.offsetParent) message.scrollIntoView({ block: 'center' });
}

function act(name: string, button: HTMLButtonElement): void {
  if (name === 'revision-check') void saveRevisionCheck(button);
  else document.getElementById(PC_BUTTONS[name] ?? '')?.click();
}

function onClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;
  const picture = event.target.closest('[data-drawing-handoff-open]');
  const button = event.target.closest<HTMLButtonElement>('[data-drawing-handoff-action]');
  const name = button?.getAttribute('data-drawing-handoff-action') ?? '';
  if (!picture && name === 'revision') {
    // 수정 요청 창은 부트스트랩이 연다. 막지 않는다.
    chooseRevisionTarget(button?.getAttribute('data-drawing-key') ?? '');
    return;
  }
  // 옛 스크립트가 남은 탭에서는 그것이 먼저 일하고 막아 둔다.
  if (event.defaultPrevented || (!picture && !button)) return;
  event.preventDefault();
  if (picture) openPicture(picture);
  else if (button) act(name, button);
}

/** 옛 스크립트는 문서에서 듣는다. 그보다 나중에 듣도록 창에 건다. */
export function startHandoff(): void {
  window.addEventListener('click', onClick); // perf-ok: handoff-main.ts 의 startOnce 가 탭마다 한 번만 부른다
}
