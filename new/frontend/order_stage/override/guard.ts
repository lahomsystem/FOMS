/** 주문 화면의 단계 칸을 지켜보다가, 되돌리거나 건너뛰면 까닭을 묻는 창을 띄운다. */
import { openModal } from './move';
import { canOverride, confirmForceMove, forceMoveNotice, needsOverride } from './rules';

let _guardLastOk = '';
// 서버에 저장된 본 단계. 서버는 저장된 값과 견준다. 발주사 · 실측일을 고치면 단계 칸이 저장 전에
// 먼저 바뀌어 보이는데, 그 값을 기준으로 삼으면 서버가 '지금과 같은 단계'라며 400 으로 거절한다.
// 그래서 저장하거나 다시 읽을 때만 고친다.
let _serverStage = '';

function stageField(): HTMLSelectElement | null {
  return document.getElementById('erp-workflow-stage') as HTMLSelectElement | null;
}

export function noteCurrentStage(code: string | null | undefined): void {
  const next = String(code || '').trim();
  if (next) _guardLastOk = next;
}

/**
 * 서버에 저장된 단계를 적어 둔다. 주문을 읽거나 저장하거나 단계를 옮긴 뒤에 부른다.
 * 새로 쓰는 주문처럼 비어 있으면 그냥 넘어간다.
 */
export function noteServerStage(code: string | null | undefined): void {
  const next = String(code || '').trim();
  if (!next) return;
  _serverStage = next;
  _guardLastOk = next;
}

/** 다른 주문을 열었을 때 앞 주문의 단계가 남지 않게 한다. */
export function forgetStages(): void {
  _serverStage = '';
  _guardLastOk = stageField()?.value ?? '';
}

function checkChange(stageEl: HTMLSelectElement): void {
  const next = stageEl.value;
  const from = _serverStage || _guardLastOk || next;
  // AS 접수는 asReceiveModal 창이 맡는다.
  // 저장된 단계를 다시 고른 것은 바꾼 것이 아니다. 저장 전에 바뀌어 보이던 칸만 되돌린다.
  // 서버에 보내면 같은 단계라며 400 으로 거절한다.
  const leaveAlone = ['AS_RECEIVED', 'AS_COMPLETED', 'AS'].includes(next) || next === _serverStage;
  if (leaveAlone || !needsOverride(from, next)) {
    _guardLastOk = next;
    return;
  }
  stageEl.value = from;
  if (!canOverride()) {
    window.alert(forceMoveNotice(from, next) + '\n관리자만 강제 변경할 수 있습니다.');
    return;
  }
  if (!confirmForceMove(from, next)) return;
  openModal({ fromStage: from, toStage: next, skipReload: false }).catch(() => {
    // 취소했거나 창을 열지 못했다. 단계 칸은 위에서 이미 되돌렸다
  });
}

/** 단계 칸마다 한 번만 묶는다. */
export function watchStageField(): void {
  const stageEl = stageField();
  if (!stageEl || stageEl.getAttribute('data-override-guard') === '1') return;
  stageEl.setAttribute('data-override-guard', '1');
  _guardLastOk = stageEl.value;
  stageEl.addEventListener('focus', () => { _guardLastOk = stageEl.value; });
  stageEl.addEventListener('change', () => checkChange(stageEl));
}
