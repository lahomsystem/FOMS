/** 저장하지 않은 것을 두고 화면을 떠나려 하면 먼저 묻는다. */

const LEAVE_QUESTION = '쓰던 내용이 아직 저장되지 않았어요. 나갈까요?';
/** 나가겠다고 답한 뒤 이 시간 안에는 다시 묻지 않는다. 한 번 나가는 동안 뒤로 가기와 문서 닫기가 잇달아 온다. */
const AGREED_MS = 3000;

/** `fomsUnsaved` 에는 화면마다 저장하지 않은 것이 있는지 답하는 함수를 걸고, 태블릿 앱은 먼저 물었으면 `leavingAt` 에 그때를 적는다. */
type Shared = Window & { fomsUnsaved?: Record<string, () => unknown>; FomsTabletApp?: { leavingAt?: number } };

let agreedAt = 0;

/** 답하다 오류가 난 화면 때문에 뒤로 가기까지 막히면 안 되므로, 그 화면은 없는 것으로 친다. */
function hasUnsaved(): boolean {
  return Object.values((window as Shared).fomsUnsaved ?? {}).some((dirty) => {
    try {
      return !!dirty();
    } catch {
      return false;
    }
  });
}

function mustAsk(): boolean {
  const agreed = Math.max(agreedAt, Number((window as Shared).FomsTabletApp?.leavingAt) || 0);
  return Date.now() - agreed >= AGREED_MS && hasUnsaved();
}

/** 떠나도 되면 true. */
export function mayLeave(): boolean {
  if (!mustAsk()) return true;
  if (!window.confirm(LEAVE_QUESTION)) return false;
  agreedAt = Date.now();
  return true;
}

/** 새로 읽거나 창을 닫을 때는 우리 글로 물을 수 없어 브라우저가 묻게 한다. */
export function onBeforeUnload(event: BeforeUnloadEvent): void {
  if (!mustAsk()) return;
  event.preventDefault();
  event.returnValue = '';
}
