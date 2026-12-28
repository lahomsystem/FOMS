/** 주문을 등록하고 마법사에서 나간다. */
import { ask, offer } from '../../shell/hub';
import { toast } from '../../shell/shared-scripts';
import { validateStep } from './check';
import type { Desk } from './desk';
import { MAX_STEP } from './steps';

const DEFAULT_EXIT_HREF = "/erp/dashboard";

function readWizardExitHref(root: Element): string {
  return (root.getAttribute("data-exit-href") ?? "").trim() || DEFAULT_EXIT_HREF;
}

/** 빠진 칸이 있으면 알리고 false 를 준다. */
export function passesCheck(root: Element, step: number): boolean {
  const problem = validateStep(root, step);
  if (problem) toast(problem);
  return !problem;
}

/** 등록이 끝나면 화면을 떠나고, 안 되면 까닭을 알린다. 떠났으면 true 다. */
async function submitAndLeave({ root, client }: Desk): Promise<boolean> {
  try {
    const { data } = await client.submitOrder();
    if (data?.success) {
      // 뒤로 가기로 빈 마법사가 다시 열리지 않게 방문 기록에서 뺀다.
      window.location.replace(readWizardExitHref(root));
      return true;
    }
    window.alert(data?.error || "주문 등록에 실패했습니다.");
  } catch {
    window.alert(
      "주문 등록에 실패했습니다 — 통신이 끊겼습니다.\n연결을 확인하고 아래 등록 버튼을 다시 눌러 주세요. 입력한 내용은 그대로 남아 있습니다.",
    );
  }
  return false;
}

/**
 * 실측방에 알리지 않고 주문만 등록한다.
 * 누르는 즉시 단추를 잠그고, 실패하면 꼭 알린 뒤 다시 누를 수 있게 푼다. 말없이 실패하면 등록된 줄 알고 떠난다.
 */
export async function submitOrderWithFeedback(desk: Desk): Promise<void> {
  const button = desk.root.querySelector<HTMLButtonElement>("#foms-wizard-next");
  if (!button) {
    await submitAndLeave(desk);
    return;
  }
  if (button.disabled) return;
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "등록 중…";
  if (await submitAndLeave(desk)) return;
  button.disabled = false;
  button.textContent = label;
}

/** 실측방에 알리고 등록한다. 알리는 스크립트가 없으면 주문만 등록한다. */
export function register(desk: Desk): void {
  const registerWithPush = ask<() => void>('FomsWizardRegisterWithPush');
  if (registerWithPush) registerWithPush();
  else void submitOrderWithFeedback(desk);
}

/** 실측방에 알리지 못했을 때 보내기 창이 부르는 비상 등록을 내놓는다. */
export function offerSubmitOnly(desk: Desk): void {
  offer('FomsWizardSubmitOnly', () => {
    if (passesCheck(desk.root, MAX_STEP)) void submitOrderWithFeedback(desk);
  }, { forOldScripts: true });
}

/** 알림만 보내고 등록하지 않은 채 나가면 주문이 남지 않으므로 한 번 묻는다. */
function mayLeave(): boolean {
  if (!ask<() => boolean>('FomsWizardHasPendingSend')?.()) return true;
  return window.confirm(
    "발송은 끝났지만 주문은 아직 등록되지 않았습니다.\n지금 나가면 주문이 저장되지 않습니다. 나갈까요?",
  );
}

export function bindClose({ root, client }: Desk): void {
  root.querySelector("#foms-wizard-close")?.addEventListener("click", () => {
    if (!mayLeave()) return;
    const exitHref = readWizardExitHref(root);
    void client.flush().finally(() => { window.location.href = exitHref; });
  });
}
