/** 전달 창의 [전달하기]. 고른 것을 살피고, 묻고, 올리고, 보낸다. */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';
import { notify, notifyError } from './notice';
import { all, byId, checkedValues, type Detail, filesIn, noteIn, reopen } from './page';
import { confirmText, HOTFIX_NOTICE, leftoverText, type Mode } from './transfer-words';
import { postJson } from './upload';
import { type Uploaded, uploadDrawings } from './upload-drawings';

/** 작업이 닿은 도면이라고 알고도 보내겠다고 한 것. */
interface Ack {
  idents: string[];
  orderMade: boolean;
}

interface Answer {
  success?: boolean;
  message?: unknown;
  /** 서버가 되물었을 때 그만두었다. 알릴 것이 없다. */
  cancelled?: boolean;
}

/** 생산 · 시공 단계의 전달 창(cards/transfer-fix.ts). */
interface WorkbenchFix {
  active(): boolean;
  check(note: string): string;
  confirmSend(oldText: string, extra: string): Promise<{ ok: boolean; ack: Ack }>;
  send(url: string, payload: object): Promise<Answer>;
}

/** 지금 도면과 새 도면을 견주며 바꿀 도면과 제품을 고르는 칸(drawing_base). 도면을 처음 보내는 주문에는 없기도 하다. */
interface Compare {
  active(): boolean;
  check(): boolean;
  targets(): string[];
  attach(created: Uploaded[], originals: ArrayLike<File>): Uploaded[];
  sheetTargets(): Record<string, string> | undefined;
  links(created: Uploaded[], originals: ArrayLike<File>): Record<string, string[]> | undefined;
}

/** 제품마다 시공일이 다른 주문에서 남는 도면의 제품을 묻는 줄(cards/item-link.ts). */
interface ItemLink {
  check(): boolean;
  links(): Record<string, string[]> | undefined;
}

/** 펜으로 적은 최종 도면이 빠지는 전달이면 묻고 보낸다. */
interface PenFinal {
  send(post: (body: object) => Promise<Answer>, body: object): Promise<Answer>;
}

/** 협력사 주문의 옵션 확인. */
interface OptionReview {
  collect(): { ok: true; data: unknown } | { ok: false; error: string };
}

/** 올린 파일마다 보낼 공장. */
interface HotfixFactory {
  collect(modal: Element | null, created: Uploaded[], originals: ArrayLike<File>): unknown[] | null;
}

/** 창에서 고른 것. */
interface Chosen {
  mode: Mode;
  note: string;
  files: ArrayLike<File>;
  sheets: string[];
  /** 이번에 바뀌는 지금 도면의 key. */
  targets: string[];
  options: unknown;
  compare: Compare | null;
  fix: WorkbenchFix | null;
}

const itemLink = (): ItemLink | null => ask<ItemLink>('FomsItemLink');
const isReplacing = (mode: Mode): boolean => mode === 'REPLACE' || mode === 'REPLACE_ALL';

function activeFix(): WorkbenchFix | null {
  const fix = ask<WorkbenchFix>('FomsWorkbenchFix');
  return fix?.active() ? fix : null;
}

function activeCompare(): Compare | null {
  const compare = ask<Compare>('FomsTransferCompare');
  return compare?.active() ? compare : null;
}

function readChosen(mode: Mode): Chosen {
  const isKeeping = mode === 'KEEP';
  const compare = activeCompare();
  return {
    mode,
    note: noteIn('dw-transfer-note'),
    files: isKeeping ? [] : filesIn('dw-transfer-files'),
    sheets: isKeeping ? [] : checkedValues('#dw-transfer-pending-cards .dw-pending-checkbox'),
    targets: compare?.targets() ?? [],
    options: null,
    compare,
    fix: null,
  };
}

/** 보낼 수 없는 까닭. 보낼 수 있으면 빈 글이고, 협력사 옵션을 `chosen` 에 채운다. */
function refusal(chosen: Chosen): string {
  if (chosen.mode !== 'KEEP' && !chosen.files.length && !chosen.sheets.length) {
    return '전달할 도면이 없습니다. 저장된 대기 도면을 선택하거나 파일을 추가해주세요.';
  }
  chosen.fix = activeFix();
  const fixText = chosen.fix?.check(chosen.note);
  if (fixText) return fixText;
  const review = ask<OptionReview>('FomsPartnerOptionReview')?.collect();
  if (review?.ok === false) return review.error;
  chosen.options = review?.data ?? null;
  return '';
}

/** 한 번 묻는다. 그만두면 null 이다. 남는 도면을 알릴 때는 그 글이 끝에서 물으므로 앞 글의 물음을 뗀다. */
async function confirmSend({ mode, files, sheets, targets, fix }: Chosen, { drawings, drawingStatus }: Detail): Promise<Ack | null> {
  const leftover = leftoverText(mode, targets, drawings);
  const isHotfix = all('#dwTransferModal .dw-transfer-hotfix-notice').length > 0;
  const text = confirmText({ mode, added: files.length + sheets.length, targets }, drawings, drawingStatus) + (isHotfix ? HOTFIX_NOTICE : '');
  const question = leftover ? `${text.replace(' 진행할까요?', '')}\n\n${leftover}` : text;
  if (!fix) return window.confirm(question) ? { idents: [], orderMade: false } : null;
  const asked = await fix.confirmSend(question, leftover);
  return asked.ok ? asked.ack : null;
}

/** 서버에 보낼 글. 칸의 차례까지 옛 화면과 같다. */
function payloadOf(chosen: Chosen, { drawingStatus }: Detail, created: Uploaded[], ack: Ack): object {
  const { mode, note, files, sheets, options, compare, fix } = chosen;
  const links = { ...itemLink()?.links(), ...compare?.links(created, files) };
  const sheetTargets = compare?.sheetTargets();
  const factories = fix && ask<HotfixFactory>('FomsHotfixFactory')?.collect(byId('dwTransferModal'), created, files);
  return {
    note,
    files: compare ? compare.attach(created, files) : created,
    mode: mode === 'KEEP' ? 'APPEND' : mode,
    is_retransfer: drawingStatus === 'RETURNED' || isReplacing(mode),
    pending_sheet_ids: sheets.length ? sheets : null,
    partner_options: options,
    ack_worked: ack.idents,
    ack_order_made: ack.orderMade,
    ...(mode === 'KEEP' ? { keep_current: true } : {}),
    ...(sheetTargets ? { sheet_targets: sheetTargets } : {}),
    ...(Object.keys(links).length ? { item_links: links } : {}),
    ...(factories?.length ? { sheet_factories: factories } : {}),
  };
}

async function send(chosen: Chosen, detail: Detail, ack: Ack): Promise<Answer> {
  const { files, note, fix } = chosen;
  const created = files.length ? await uploadDrawings(detail, files, `[도면 전달] ${note}`) : [];
  const url = `/api/orders/${detail.orderId}/transfer-drawing`;
  const payload = payloadOf(chosen, detail, created, ack);
  if (fix) return fix.send(url, payload);
  const post = async (body: object): Promise<Answer> => await (await postJson(url, body)).json() as Answer;
  return ask<PenFinal>('FomsPenFinal')?.send(post, payload) ?? post(payload);
}

/** 보내고 결과를 알린다. 보냈으면 참이다. */
async function sendAndTell(chosen: Chosen, detail: Detail, ack: Ack): Promise<boolean> {
  try {
    const answer = await send(chosen, detail, ack);
    if (!answer.success) {
      if (!answer.cancelled) notify(reasonText(answer.message) || '도면 전달 실패', 'error');
      return false;
    }
    notify(reasonText(answer.message) || '도면 전달 완료', 'success');
    reopen(detail.orderId, 'timeline');
    return true;
  } catch (error) {
    notifyError(error, '도면 전달 중 오류가 발생했습니다.');
    return false;
  }
}

/** 이미 보낸 주문은 전달 모드가 비어 있다. 직접 골라야 보낸다. */
function chosenMode(): Mode | null {
  const select = byId<HTMLSelectElement>('dw-transfer-mode');
  if (!select || select.value) return (select?.value ?? 'APPEND').toUpperCase() as Mode;
  notify('전달 모드를 골라 주세요.', 'error');
  select.focus();
  return null;
}

export async function submitTransfer(detail: Detail): Promise<void> {
  // 묻는 사이 다른 주문으로 옮겨 가도 누른 단추만 건드린다.
  const button = byId<HTMLButtonElement>('btn-submit-transfer');
  const mode = chosenMode();
  if (!mode) return;
  const chosen = readChosen(mode);
  const why = refusal(chosen);
  if (why) {
    notify(why, 'error');
    return;
  }
  // 아직 정하지 않은 도면이 있으면 그 칸이 스스로 알린다.
  if (chosen.compare?.check() === false || itemLink()?.check() === false) return;
  const ack = await confirmSend(chosen, detail);
  if (!ack) return;
  if (button) {
    button.disabled = true;
    button.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>업로드 중...';
  }
  if (await sendAndTell(chosen, detail, ack) || !button) return;
  button.disabled = false;
  button.textContent = '전달하기';
}
