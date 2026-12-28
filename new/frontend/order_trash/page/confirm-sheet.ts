/** 지우기 전에 이유를 고르고 길게 눌러 확인하는 창. */
import { mount, qs } from './sheet';
import { showToast } from './toast';
import { postJson, writeUndo, type Reply, type Undo } from './undo';

const HOLD_MS = 1500;

/** 창 안에서 바꿔 가며 쓰는 것들. */
interface Parts {
  noteInput: HTMLInputElement;
  hold: HTMLButtonElement;
  fill: HTMLElement;
  holdLabel: HTMLElement;
}

/** 지금까지 고른 이유와 누르고 있는 상태. */
interface Choice {
  reason: string | null;
  note: string;
  raf: number | null;
  started: number;
  firing: boolean;
}

function fillTarget(host: Element, root: Element): void {
  const level = root.getAttribute('data-guard-level') || 'warn';
  qs('[data-mdel-target-name]', host)!.textContent = root.getAttribute('data-target-name') || '';
  qs('[data-mdel-target-meta]', host)!.textContent = root.getAttribute('data-target-meta') || '';

  const warn = qs('[data-mdel-warn]', host)!;
  if (level === 'warn') {
    warn.hidden = false;
    qs('[data-mdel-warn-text]', host)!.textContent = root.getAttribute('data-guard-label') || '';
    qs('[data-mdel-reason-label]', host)!.textContent = '삭제 이유 (필수)';
  }
}

function refresh(parts: Parts, choice: Choice): void {
  const ok = !!choice.reason && (choice.reason !== 'other' || choice.note.length > 0);
  parts.hold.disabled = !ok;
  parts.holdLabel.textContent = ok ? '길게 눌러 삭제' : (choice.reason === 'other' ? '이유를 적어주세요' : '이유를 먼저 선택하세요');
}

function bindReasons(host: Element, parts: Parts, choice: Choice): void {
  const { noteInput } = parts;
  host.querySelectorAll('[data-mdel-reason]').forEach(function (chip) {
    chip.addEventListener('click', function () {
      host.querySelectorAll('[data-mdel-reason]').forEach(function (c) {
        c.classList.remove('is-on');
        c.setAttribute('aria-checked', 'false');
      });
      chip.classList.add('is-on');
      chip.setAttribute('aria-checked', 'true');
      choice.reason = chip.getAttribute('data-mdel-reason');
      if (choice.reason === 'other') {
        noteInput.hidden = false;
        noteInput.focus();
      } else {
        noteInput.hidden = true;
      }
      refresh(parts, choice);
    });
  });
  noteInput.addEventListener('input', function () {
    choice.note = noteInput.value.trim();
    refresh(parts, choice);
  });
}

function stop(parts: Parts, choice: Choice): void {
  if (choice.raf) { cancelAnimationFrame(choice.raf); choice.raf = null; }
  parts.fill.style.width = '0%';
}

/** 길게 누르기. pointerdown 으로 시작하고 손을 떼거나 벗어나면 취소한다. */
function bindHold(parts: Parts, choice: Choice, fire: () => void): void {
  const { hold, fill } = parts;
  function tick(): void {
    const p = Math.min(1, (performance.now() - choice.started) / HOLD_MS);
    fill.style.width = (p * 100) + '%';
    if (p >= 1) { choice.raf = null; fire(); return; }
    choice.raf = requestAnimationFrame(tick);
  }
  hold.addEventListener('pointerdown', function (e) {
    if (hold.disabled || choice.firing) { return; }
    e.preventDefault();
    try { hold.setPointerCapture(e.pointerId); } catch (err) { /* 잡지 못해도 누르기는 된다. */ }
    choice.started = performance.now();
    choice.raf = requestAnimationFrame(tick);
  });
  ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (ev) {
    hold.addEventListener(ev, function () { if (!choice.firing) { stop(parts, choice); } });
  });
  hold.addEventListener('contextmenu', function (e) { e.preventDefault(); });
}

/** 다시 누를 수 있게 되돌린다. */
function release(parts: Parts, choice: Choice): void {
  choice.firing = false;
  stop(parts, choice);
  refresh(parts, choice);
}

function showFailure(data: Reply): void {
  let msg = data.error || data.message || '삭제하지 못했어요.';
  if (data.code === 'REVISION_CONFLICT') { msg = '다른 곳에서 바뀐 주문이에요. 새로고침 후 다시 해주세요.'; }
  if (data.__status === 403) { console.warn('[mobile-delete] 403 — 메뉴 노출과 서버 게이트 불일치', data); }
  showToast(msg, { duration: 3200 });
}

/** 되돌리기에 쓸 것을 적어 두고 다음 화면으로 간다. */
function leaveAfterDelete(root: Element, orderId: string | null, d: Undo): void {
  writeUndo({
    order_id: d.order_id || orderId,
    customer_name: d.customer_name || '',
    undo_seconds: d.undo_seconds || 5,
    until: Date.now() + ((d.undo_seconds || 5) * 1000)
  });
  const returnTo = root.getAttribute('data-return-to') || '/';
  window.location.assign(returnTo);
}

async function fire(root: Element, parts: Parts, choice: Choice): Promise<void> {
  if (choice.firing) { return; }
  choice.firing = true;
  parts.hold.disabled = true;
  parts.holdLabel.textContent = '삭제 중…';
  if (navigator.vibrate) { try { navigator.vibrate(30); } catch (e) { /* 진동이 막혀도 삭제는 이어 간다. */ } }
  const orderId = root.getAttribute('data-order-id');
  const version = parseInt(root.getAttribute('data-mutation-version') || '0', 10);
  try {
    const data = await postJson('/api/orders/' + orderId + '/mobile-delete', {
      reason_code: choice.reason,
      reason_note: choice.reason === 'other' ? choice.note : '',
      mutation_version: version || undefined
    });
    if (!data.success) {
      release(parts, choice);
      showFailure(data);
      return;
    }
    leaveAfterDelete(root, orderId, data.data || {});
  } catch (e) {
    release(parts, choice);
    showToast('네트워크 오류로 삭제하지 못했어요.', { duration: 3200 });
  }
}

export function openConfirm(root: Element): void {
  const host = mount('foms-mdel-confirm-tpl');
  if (!host) { return; }
  fillTarget(host, root);
  const parts: Parts = {
    noteInput: qs<HTMLInputElement>('[data-mdel-note]', host)!,
    hold: qs<HTMLButtonElement>('[data-mdel-hold]', host)!,
    fill: qs('[data-mdel-fill]', host)!,
    holdLabel: qs('[data-mdel-hold-label]', host)!,
  };
  const choice: Choice = { reason: null, note: '', raf: null, started: 0, firing: false };
  bindReasons(host, parts, choice);
  bindHold(parts, choice, function () { fire(root, parts, choice); });
}
