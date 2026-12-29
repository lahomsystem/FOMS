/** 실측을 끝내고 도면으로 넘긴다. 저장 → 도면 단계 → 영발방 보내기를 한 번에 한다. */
import { ask } from '../../shell/hub';
import { erpAppendFocusOrderParam, erpSaveStructured } from '../shared/save';
import { erpHasPriorChannelPush, erpPromptChannelPushResendNote } from './push-confirm';

declare global {
  interface Window {
    __FOMS_ERP_MEASURE_DONE_BOUND?: boolean;
  }
}

/** 도면 단계로 넘기는 서버의 답. */
interface ApproveReply {
  success?: boolean;
  code?: string;
  message?: string;
  error?: string;
  auto_transitioned?: boolean;
  /** 보류한 주문이라 물었더니 그냥 닫았다. */
  left_as_is?: boolean;
}

/** 방금 저장했으니 다시 저장하지 않고 보낸다. changeNote 가 있으면 다시 보내는 것이다. */
type RunPush = (
  btn: HTMLButtonElement,
  pushKind: string,
  retryState: { resendRecoveryUsed: boolean; changeNote: string | null },
) => Promise<true | undefined>;

/** 발송 기록 화면이 쓰는 셈. 칩 하나가 보낸 것 하나다. */
type TraceModel = (data: unknown, nowMs: number) => { chips?: unknown[] } | null;

/** 제품명은 있는데 가로 치수 칸이 다 빈 제품 이름들(지금 화면 기준). */
function productsWithoutWidth(): string[] {
  const names: string[] = [];
  document.querySelectorAll('#erp-items .erp-item-row').forEach((row) => {
    const nameInput = row.querySelector<HTMLInputElement>('[data-erp="product_name"]');
    const name = String((nameInput && nameInput.value) || '').trim();
    if (!name) return;
    const widths = row.querySelectorAll<HTMLInputElement>('[data-erp="spec_width"]');
    const hasWidth = Array.from(widths).some((input) => String(input.value || '').trim() !== '');
    if (!hasWidth) names.push(name);
  });
  return names;
}

async function readApproveReply(res: Response): Promise<ApproveReply> {
  try {
    return (await res.json()) as ApproveReply;
  } catch (e) {
    throw new Error(res.redirected || res.status === 401 || res.status === 403
      ? '로그인이 만료되었습니다. 새로고침 후 다시 시도하세요.'
      : '서버 응답을 읽을 수 없습니다 (HTTP ' + res.status + ')');
  }
}

/** 도면 단계로 넘긴다. 보류 창을 그냥 닫아 넘기지 않았으면 거짓을 준다. */
async function approveToDrawing(orderId: string): Promise<boolean> {
  const res = await fetch('/api/orders/' + orderId + '/quest/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  const data = await readApproveReply(res);
  if (data.left_as_is) return false;
  if (!data.success) {
    const detail = data.code ? ' (' + data.code + ')' : '';
    throw new Error((data.message || data.error || '도면 단계로 넘기지 못했습니다') + detail);
  }
  if (!data.auto_transitioned) throw new Error('승인은 기록됐지만 단계가 넘어가지 않았습니다. 관리자에게 확인하세요.');
  return true;
}

/** 대시보드로 돌아간다. 방금 넘긴 주문 줄이 보이게 주소에 주문 번호를 붙인다. */
function goDashboard(orderId: string): void {
  window.location.href = erpAppendFocusOrderParam('/erp/dashboard', Number(orderId));
}

/** 정말 넘길지 묻는다. 가로 치수가 빈 제품은 막지 않고 묻는 창에 적는다. */
function confirmRun(btn: HTMLButtonElement): boolean {
  const missing = productsWithoutWidth();
  const text = (btn.getAttribute('data-confirm') || '실측을 완료하고 도면 단계로 넘길까요?')
    + '\n\n저장하고 도면 단계로 넘긴 뒤 영발방에 보냅니다.'
    + (missing.length ? '\n\n가로 치수가 빈 제품: ' + missing.join(', ') : '');
  return window.confirm(text);
}

/** 저장하고 도면 단계로 넘긴다. 어느 쪽이든 안 되면 단추를 다시 살리고 거짓을 준다. */
async function saveAndApprove(btn: HTMLButtonElement, orderId: string): Promise<boolean> {
  btn.disabled = true;
  const saved = await erpSaveStructured({ redirect: false });
  if (!saved || saved.success !== true) {
    btn.disabled = false;
    return false;
  }
  try {
    if (!await approveToDrawing(orderId)) {
      btn.disabled = false;
      window.alert('저장했습니다. 단계는 넘기지 않고 그대로 두었습니다.');
      return false;
    }
  } catch (err) {
    btn.disabled = false;
    const reason = err instanceof Error && err.message ? err.message : err;
    window.alert('저장은 됐지만 도면 단계로 넘기지 못했습니다.\n' + String(reason));
    return false;
  }
  return true;
}

async function sendMeasurePush(btn: HTMLButtonElement, changeNote: string | null): Promise<void> {
  const runPush = ask<RunPush>('erpRunChannelPush');
  const pushed = runPush ? await runPush(btn, 'measurement', { resendRecoveryUsed: false, changeNote }) : false;
  if (!pushed) window.alert('도면 단계로 넘겼습니다. 영발방 전송은 되지 않았으니 PUSH 에서 영발로 다시 보내 주세요.');
}

async function run(btn: HTMLButtonElement): Promise<void> {
  const orderId = btn.getAttribute('data-order-id');
  if (!orderId || btn.disabled) return;
  if (!confirmRun(btn)) return;

  // 영발을 보낸 적 있으면 바뀐 내용을 먼저 묻는다. 취소하면 저장도 넘기기도 하지 않는다.
  let changeNote: string | null = null;
  if (erpHasPriorChannelPush('measurement')) {
    changeNote = await erpPromptChannelPushResendNote('measurement');
    if (!changeNote) return;
  }

  if (!(await saveAndApprove(btn, orderId))) return;
  await sendMeasurePush(btn, changeNote);
  goDashboard(orderId);
}

/* 단추 묶음 접기. 실측 끝 단추가 있을 때만 서버가 손잡이를 그린다.
   기본은 접힘이고 기억하지 않는다. 손잡이의 aria-expanded 와 몸통의 hidden 을 함께 바꾼다. */
function setFold(toggle: Element, open: boolean): void {
  const body = document.getElementById(toggle.getAttribute('aria-controls') ?? '');
  toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  if (body) body.hidden = !open;
}

function sentCount(): number {
  const model = ask<TraceModel>('erpSendTraceModel');
  if (!model) return 0;
  try {
    const result = model(window.__erpLastStructuredData, Date.now());
    return result && result.chips ? result.chips.length : 0;
  } catch (e) {
    // 셈이 안 되면 숫자만 감춘다. 단추 쓰는 데에는 지장이 없다.
    return 0;
  }
}

/** 손잡이 오른쪽 "발송 N". 발송 기록이 다시 그려질 때마다 같은 규칙으로 센다. */
function updateFoldCount(): void {
  const count = document.querySelector<HTMLElement>('[data-erp-action-fold-count]');
  if (!count) return;
  const n = sentCount();
  count.textContent = n ? '발송 ' + n : '';
  count.hidden = !n;
}

function bindFoldCount(): void {
  const slot = document.querySelector('[data-erp-action-fold-body] [data-erp-send-trace="fold"]');
  if (!slot) return;
  updateFoldCount();
  if (typeof MutationObserver === 'function') new MutationObserver(updateFoldCount).observe(slot, { childList: true });
}

function onClick(event: MouseEvent): void {
  const target = event.target instanceof Element ? event.target : null;
  if (!target) return;
  const toggle = target.closest('[data-erp-action-fold-toggle]');
  if (toggle) {
    event.preventDefault();
    setFold(toggle, toggle.getAttribute('aria-expanded') !== 'true');
    return;
  }
  const btn = target.closest<HTMLButtonElement>('[data-erp-measure-done]');
  if (!btn) return;
  event.preventDefault();
  void run(btn);
}

export function startMeasureDone(): void {
  if (window.__FOMS_ERP_MEASURE_DONE_BOUND) return; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
  window.__FOMS_ERP_MEASURE_DONE_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
  document.addEventListener('click', onClick); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bindFoldCount); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  else bindFoldCount();
}
