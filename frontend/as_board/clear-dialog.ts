/** 완료일을 지울 때 다시 열지, 새로 접수할지 묻는 창. */
import { getDateFieldSaveState } from './date-fields';
import { closestOf } from './listen';
import { orderIdOf } from './orders';

/** 무엇을 물을지. 끝난 건은 되돌릴지, 열린 건은 날짜만 지울지 묻는다. */
type ClearKind = 'reopen' | 'clear';

export type ClearChoice = ClearKind | 'new' | 'cancel';

// 서버도 완료일이 비면 같은 상태 이름으로 길을 가른다. 다르면 열린 건에 되돌릴지 묻게 된다.
const AS_OPEN_CYCLE_STATUSES = ['RECEIVED', 'IN_PROGRESS'];

/** 묻지 않고 바로 저장할 때는 null 이다. */
export function getAsCompletedClearKind(input: HTMLInputElement): ClearKind | null {
  if (input.dataset.field !== 'as_completed_date') return null;
  if ((input.value || '').trim() !== '') return null;
  // 휴대폰 카드와 태블릿 견주기는 건의 상태를 싣지 않는다. 묻지 않고 저장한다.
  const status = (input.dataset.asCycleStatus || '').trim();
  if (!status) return null;
  if (!getDateFieldSaveState(input).savedValue) return null;
  return AS_OPEN_CYCLE_STATUSES.indexOf(status) >= 0 ? 'clear' : 'reopen';
}

// alert 클래스를 쓰면 5초 뒤 저절로 닫힌다.
const AS_CLEAR_DIALOG_HTML = {
  reopen: [
    '<div class="erp-as-clear-dialog__card" role="dialog" aria-modal="true" aria-labelledby="as-clear-dialog-title">',
    '<p class="erp-as-clear-dialog__title" id="as-clear-dialog-title">⚠ 완료일을 지웠어요. 어떻게 할까요?</p>',
    '<p class="erp-as-clear-dialog__who"></p>',
    '<div class="erp-as-clear-dialog__body">',
    '<button type="button" class="erp-as-clear-choice" data-as-clear-choice="reopen">',
    '<span class="erp-as-clear-choice__n">①</span>',
    '<span class="erp-as-clear-choice__text">',
    '<span class="erp-as-clear-choice__t">실수로 완료를 눌렀어요 → 되돌리기</span>',
    '<span class="erp-as-clear-choice__d">지난 기록이 그대로 이어져요. 건은 늘지 않아요.</span>',
    '</span></button>',
    '<button type="button" class="erp-as-clear-choice erp-as-clear-choice--new" data-as-clear-choice="new">',
    '<span class="erp-as-clear-choice__n">②</span>',
    '<span class="erp-as-clear-choice__text">',
    '<span class="erp-as-clear-choice__t">AS가 또 생겼어요 → 새로 접수 <span class="erp-as-cycle-badge" data-as-next-badge></span></span>',
    '<span class="erp-as-clear-choice__d">새 접수 화면이 열려요. 지난 건은 기록으로 남고, 이 행은 미완료 탭으로 옮겨져요.</span>',
    '</span></button>',
    '</div>',
    '<div class="erp-as-clear-dialog__foot">',
    '<span class="erp-as-clear-dialog__hint">잘못 눌렀으면 취소하세요.</span>',
    '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ghost" data-as-clear-choice="cancel">취소</button>',
    '</div></div>'
  ].join(''),
  clear: [
    '<div class="erp-as-clear-dialog__card" role="dialog" aria-modal="true" aria-labelledby="as-clear-dialog-title">',
    '<p class="erp-as-clear-dialog__title" id="as-clear-dialog-title">🧹 잘못 남은 완료 날짜만 지울게요</p>',
    '<p class="erp-as-clear-dialog__who"></p>',
    '<div class="erp-as-clear-dialog__body">',
    '<p class="erp-as-clear-dialog__say">이 AS는 <b>아직 진행 중</b>이에요. 잘못 남은 완료 날짜만 지울게요.',
    '<span class="erp-as-clear-dialog__muted">상태는 그대로 «AS 접수»예요. 새 건도 안 생기고, 되돌릴 것도 없어요.</span></p>',
    '</div>',
    '<div class="erp-as-clear-dialog__foot">',
    '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ghost" data-as-clear-choice="cancel">취소</button>',
    '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ok" data-as-clear-choice="clear">확인 — 날짜만 지우기</button>',
    '</div></div>'
  ].join('')
};

/** 어느 주문인지 적은 줄("주문 #123 · 홍길동 · 2번째 AS · 2026-01-02 완료"). */
function buildAsClearDialogWho(input: HTMLInputElement): string {
  const parts = ['주문 #' + (orderIdOf(input) || '')];
  const name = (input.dataset.asCustomerName || '').trim();
  if (name) parts.push(name);
  const no = parseInt(input.dataset.asCycleNo || '0', 10);
  if (no > 0) parts.push(no + '번째 AS');
  const saved = getDateFieldSaveState(input).savedValue;
  if (saved) parts.push(saved + ' 완료');
  return parts.join(' · ');
}

function closeAsClearDialog(): void {
  document.querySelectorAll('.erp-as-clear-dialog').forEach((el) => el.remove());
}

/** 창을 띄우고 고른 것을 돌려준다. */
export function openAsCompletedClearDialog(input: HTMLInputElement, kind: ClearKind): Promise<ClearChoice> {
  closeAsClearDialog();
  const overlay = document.createElement('div');
  overlay.className = 'erp-as-clear-dialog';
  overlay.dataset.fomsNoAutodismiss = '1';
  overlay.innerHTML = AS_CLEAR_DIALOG_HTML[kind];
  const who = overlay.querySelector('.erp-as-clear-dialog__who');
  if (who) who.textContent = buildAsClearDialogWho(input);
  const nextBadge = overlay.querySelector('[data-as-next-badge]');
  if (nextBadge) {
    const no = parseInt(input.dataset.asCycleNo || '0', 10);
    if (no > 0) nextBadge.textContent = (no + 1) + '번째 AS';
    else nextBadge.remove();
  }
  // 고칠 권한이 없으면 접수 화면 주소가 안 실린다. 새로 접수하는 길을 보이지 않는다.
  const newChoice = overlay.querySelector('[data-as-clear-choice="new"]');
  if (newChoice && !input.dataset.asReintakeUrl) newChoice.remove();
  document.body.appendChild(overlay);
  return waitForAsClearDialogChoice(overlay);
}

/** 단추, 바깥, Esc 가운데 먼저 온 것을 고른 것으로 친다. */
function waitForAsClearDialogChoice(overlay: HTMLElement): Promise<ClearChoice> {
  return new Promise((resolve) => {
    let settled = false;
    function finish(choice: ClearChoice): void {
      if (settled) return;
      settled = true;
      document.removeEventListener('keydown', onKeydown, true);
      closeAsClearDialog();
      resolve(choice);
    }
    function onKeydown(e: KeyboardEvent): void {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      finish('cancel');
    }
    overlay.addEventListener('click', (e) => {
      const btn = closestOf(e, '[data-as-clear-choice]');
      if (btn) finish((btn.dataset.asClearChoice || 'cancel') as ClearChoice);
      else if (e.target === overlay) finish('cancel');
    });
    document.addEventListener('keydown', onKeydown, true);
    overlay.querySelector<HTMLElement>('[data-as-clear-choice]')?.focus();
  });
}
