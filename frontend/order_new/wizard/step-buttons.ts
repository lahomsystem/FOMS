/** 이전 · 다음 단추와 요약의 고치기 단추로 단계를 옮긴다. */
import { type Desk, moveTo } from './desk';
import { passesCheck, register } from './register';
import { MAX_STEP, focusStepFirstField } from './steps';

/** 단추를 누른 그 자리에서 커서까지 둔다. 미루면 아이폰에서 자판이 올라오지 않는다. */
function goTo(desk: Desk, step: number): void {
  moveTo(desk, step);
  focusStepFirstField(desk.root, step);
  desk.save();
}

function goNext(desk: Desk): void {
  if (!passesCheck(desk.root, desk.step)) return;
  if (desk.step >= MAX_STEP) register(desk);
  else goTo(desk, desk.step + 1);
}

export function bindStepButtons(desk: Desk): void {
  const { root } = desk;
  root.querySelector("#foms-wizard-prev")?.addEventListener("click", () => {
    if (desk.step > 1) goTo(desk, desk.step - 1);
  });
  root.querySelector("#foms-wizard-next")?.addEventListener("click", () => goNext(desk));
  root.querySelectorAll("[data-wizard-goto]").forEach((button) => {
    button.addEventListener("click", () => {
      const step = parseInt(button.getAttribute("data-wizard-goto") ?? "", 10);
      if (step >= 1 && step <= MAX_STEP) goTo(desk, step);
    });
  });
}
