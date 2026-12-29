/** 실측을 끝냈다고 알린다. */
import { load } from './load';
import { isMeasureStage } from './order-values';
import { saveNow } from './save';
import { chromeQuery, isEditable, isOpen, place, setStatus, state } from './state';

/** 단계를 넘겨 달라는 부탁에 서버가 주는 답. */
interface ApproveReply {
  success?: boolean;
  message?: string;
  error?: string;
  /** 보류한 주문이라 물었더니 그냥 닫았다. */
  left_as_is?: boolean;
}

// 저장하고 단계를 넘기는 중인가. 두 번 누르는 것을 막는다. 다른 주문을 열어도 끝날 때까지 남는다.
let completeBusy = false;

function setCompleteBusy(busy: boolean): void {
  completeBusy = !!busy;
  const btn = chromeQuery<HTMLButtonElement>("[data-foms-tablet-measure-complete]");
  if (btn) btn.disabled = completeBusy;
}

export function setCompleteVisible(on: boolean): void {
  const btn = chromeQuery("[data-foms-tablet-measure-complete]");
  if (btn) btn.hidden = !on;
}

function markCardCompleted(): void {
  const card = place().querySelector(".foms-tablet-measure-card.is-active");
  if (card) card.classList.add("is-completed");
}

// 단계를 도면으로 바꾸는 일은 서버가 한다. 누가 언제 넘겼는지도 서버가 함께 적는다. 여기서 단계를 직접 바꾸지 않는다.
function approveMeasureQuest(orderId: string): Promise<void> {
  setStatus("도면 단계로 넘기는 중…", "saving");
  // 실측 단계는 담당자가 바로 끝내므로 팀을 적지 않고 빈 묶음을 보낸다.
  return fetch("/api/orders/" + encodeURIComponent(orderId) + "/quest/approve", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  })
    .then(function (res) {
      return res.json().then(function (data: ApproveReply | null) {
        return { ok: res.ok, data: data || ({} as ApproveReply) };
      });
    })
    .then(function (result) {
      if (result.data.left_as_is) {
        setStatus("저장했습니다. 단계는 그대로입니다", "saved");
        return;
      }
      if (!result.ok || !result.data.success) {
        // 입력한 내용은 이미 저장됐으므로 되돌리지 않는다.
        setStatus(result.data.message || result.data.error || "넘기지 못했습니다", "error");
        return;
      }
      markCardCompleted();
      if (!isOpen(orderId)) return;
      // 주문을 다시 불러와 새 단계를 양식에 보인다.
      return load(orderId, state.ctx).then(function () {
        setStatus("도면 단계로 넘겼습니다", "saved");
      });
    })
    .catch(function () {
      setStatus("네트워크 오류 — 넘기지 못했습니다(입력 내용은 저장됨)", "error");
    });
}

// 저장이 된 때에만 단계를 넘긴다. 그동안 단추를 잠가 두 번 눌리지 않게 한다.
export function requestComplete(): void {
  if (!state || completeBusy) return;
  if (!isEditable()) {
    setStatus("이 주문은 실측 폼으로 완료할 수 없습니다.", "error");
    return;
  }
  // 실측 단계가 아니면 단추가 숨지만, 다른 길로 불릴 때도 막는다.
  if (!isMeasureStage()) {
    setStatus("실측 단계 주문만 도면으로 전달할 수 있습니다.", "error");
    return;
  }
  if (!window.confirm("실측을 완료하고 도면 단계로 전달하시겠습니까?")) return;
  const orderId = state.orderId;
  setCompleteBusy(true);
  saveNow({ explicit: true })
    .then(function (ok) {
      return ok ? approveMeasureQuest(orderId) : null;
    })
    .then(function () {
      setCompleteBusy(false);
    });
}
