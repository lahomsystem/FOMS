/** 완료일을 지울 때 다시 열지, 새로 접수할지 묻는 창. */
import { getDateFieldSaveState } from './date-fields';
import { orderIdOf } from './orders';

// ───────── 완료일 비우기 확인 팝업 (AS 건 상태별) ─────────
// 서버는 완료일이 비워질 때 그 AS 건 상태로 길이 갈린다
// (foms/api/orders/field_update.py _bridge_as_completed_date):
//   RECEIVED/IN_PROGRESS → clear_as_completed_date (잘못 남은 날짜만 삭제)
//   그 외(COMPLETED·건 없음) → reopen_as_cycle (완료 되돌리기)
// 화면이 한 가지 질문만 하면 열린 건에서 "되돌릴까요"라는 거짓말을 하게 되므로
// 서버와 **같은 술어**로 가른다. 판정값은 행이 실어 준다(data-as-cycle-status, 추가 fetch 0).
const AS_OPEN_CYCLE_STATUSES = ['RECEIVED', 'IN_PROGRESS'];

/**
 * 완료일 비우기에 확인이 필요한 유형을 판정한다.
 * @param {HTMLInputElement} input .editable-date-as
 * @returns {'reopen'|'clear'|null} null = 확인 없이 기존 저장 경로 그대로
 */
export function getAsCompletedClearKind(input) {
  if (!input || input.dataset.field !== 'as_completed_date') return null;
  if ((input.value || '').trim() !== '') return null;
  // 건 상태를 안 실어 주는 표면(모바일/태블릿 대조 등)은 기존 동작을 그대로 둔다.
  const status = (input.dataset.asCycleStatus || '').trim();
  if (!status) return null;
  // 원래 비어 있던 칸은 지울 것이 없다(saveDateField 도 skip 한다).
  if (!getDateFieldSaveState(input).savedValue) return null;
  return AS_OPEN_CYCLE_STATUSES.indexOf(status) >= 0 ? 'clear' : 'reopen';
}

// 팝업 마크업. 문구는 목업(docs/design/mockups/as-reintake-workbench.html §1-C) 그대로.
// .alert 를 쓰지 않는다 — 전역 자동 닫힘(5초)이 확인 팝업을 삼킨다.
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

/** 팝업 부제("주문 #123 · 김서연 · 2번째 AS · 2026-06-11 완료"). 값은 전부 textContent 로 넣는다. */
function buildAsClearDialogWho(input) {
  const parts = ['주문 #' + (orderIdOf(input) || '')];
  const name = (input.dataset.asCustomerName || '').trim();
  if (name) parts.push(name);
  const no = parseInt(input.dataset.asCycleNo || '0', 10);
  if (no > 0) parts.push(no + '번째 AS');
  const saved = getDateFieldSaveState(input).savedValue;
  if (saved) parts.push(saved + ' 완료');
  return parts.join(' · ');
}

function closeAsClearDialog() {
  document.querySelectorAll('.erp-as-clear-dialog').forEach((el) => el.remove());
}

/**
 * 완료일 비우기 확인 팝업을 띄우고 사용자의 선택을 돌려준다.
 * @param {HTMLInputElement} input 완료일 인풋
 * @param {'reopen'|'clear'} kind getAsCompletedClearKind 판정값
 * @returns {Promise<'reopen'|'new'|'clear'|'cancel'>}
 */
export function openAsCompletedClearDialog(input, kind) {
  closeAsClearDialog();
  const overlay = document.createElement('div');
  overlay.className = 'erp-as-clear-dialog';
  // 상시 안내 블록이라 전역 .alert 자동 닫힘 대상이 되면 안 된다(방어적 표식).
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
  // 편집 권한이 없으면 딥링크가 안 실린다 → '새로 접수' 갈래 자체를 내지 않는다.
  const newChoice = overlay.querySelector('[data-as-clear-choice="new"]');
  if (newChoice && !input.dataset.asReintakeUrl) newChoice.remove();
  document.body.appendChild(overlay);
  return waitForAsClearDialogChoice(overlay);
}

/** 팝업 이벤트(선택/배경 클릭/Esc)를 한 번만 해소해 선택 문자열로 resolve 한다. */
function waitForAsClearDialogChoice(overlay) {
  return new Promise((resolve) => {
    let settled = false;
    function finish(choice) {
      if (settled) return;
      settled = true;
      document.removeEventListener('keydown', onKeydown, true);
      closeAsClearDialog();
      resolve(choice);
    }
    function onKeydown(e) {
      if (e.key !== 'Escape') return;
      e.preventDefault();
      finish('cancel');
    }
    overlay.addEventListener('click', (e) => {
      const btn = e.target && e.target.closest('[data-as-clear-choice]');
      if (btn) { finish(btn.dataset.asClearChoice || 'cancel'); return; }
      if (e.target === overlay) finish('cancel');
    });
    document.addEventListener('keydown', onKeydown, true);
    const first = overlay.querySelector('[data-as-clear-choice]');
    if (first && first.focus) first.focus();
  });
}
