/** 주문 마법사를 켠다. */
import { ask, offer } from '../../shell/hub';
import { bindWizardDepositInput, bindWizardPriceInputs, recalcWizardAmounts } from './amounts';
import { readValue } from './collect';
import { type Desk, type DraftClient, type RemoteDraft, moveTo } from './desk';
import { clearAlpineErrors, syncFlagFieldVisibility } from './fill';
import { buildPayload, mergeDraftPayload } from './merge';
import { bindProductToggles, renumberProductCards } from './product-cards';
import { bindAddProduct, bindProductClicks, bindProductTyping } from './product-events';
import { bindClose, offerSubmitOnly } from './register';
import { askConflict, bindConflict, bindRecovery, fillFromRemote, offerRecovery } from './remote-draft';
import { refreshSpecWidthPreviews, updateSpecDelVisibility } from './spec-rows';
import { bindStepButtons } from './step-buttons';
import { MAX_STEP, focusStepFirstField, isIosLike } from './steps';
import type { DraftPayload, Field, SaveDraft } from './types';

type DraftClientMaker = new (root: HTMLElement, options: {
  getStep: () => number;
  getPayload: () => DraftPayload;
  onConflict: (remote: RemoteDraft) => void;
  onRecovered: (remote: RemoteDraft) => void;
}) => DraftClient;

/** 첨부 스크립트가 내놓은 것 가운데 켤 때 쓰는 것. */
interface AttachmentBinder {
  bindAll: (root: Element, draftKey: string, scheduleSave: SaveDraft) => void;
}

function readFirstStep(root: Element): number {
  const step = parseInt(root.getAttribute("data-initial-step") || "1", 10) || 1;
  return Math.min(Math.max(step, 1), MAX_STEP);
}

function openDesk(root: HTMLElement, Client: DraftClientMaker): Desk {
  const desk: Desk = {
    root,
    draftKey: root.getAttribute("data-draft-key") || "",
    step: readFirstStep(root),
    client: new Client(root, {
      getStep: () => desk.step,
      getPayload: () => buildPayload(root, desk.step),
      onConflict: (remote) => askConflict(desk, remote),
      onRecovered: (remote) => fillFromRemote(desk, remote),
    }),
    save: () => desk.client.scheduleSave(),
  };
  return desk;
}

/** 첫 단계를 보인다. 아이폰은 여기서 커서를 미리 두면 그 칸을 눌러도 자판이 올라오지 않아 커서를 두지 않는다. */
function showFirstStep(desk: Desk): void {
  moveTo(desk, desk.step);
  if (!isIosLike()) focusStepFirstField(desk.root, desk.step);
}

/** 지방 주문과 긴급 주문을 고르면 딸린 칸을 보이고 저장한다. */
function bindFlags({ root, save }: Desk): void {
  syncFlagFieldVisibility(root);
  for (const selector of ["#wiz-flag-regional", "#wiz-flag-urgent"]) {
    root.querySelector(selector)?.addEventListener("change", () => {
      syncFlagFieldVisibility(root);
      save();
    });
  }
  const regionalType = root.querySelector<Field>("#wiz-regional-construction-type");
  regionalType?.addEventListener("change", () => {
    if (readValue(regionalType)) clearAlpineErrors(root);
    save();
  });
}

function bindProducts(desk: Desk): void {
  const { root, draftKey, save } = desk;
  ask<AttachmentBinder>('FomsWizardAttachments')?.bindAll(root, draftKey, save);
  bindProductToggles(root);
  bindWizardDepositInput(root, save);
  bindWizardPriceInputs(root, save);
  recalcWizardAmounts(root);
  bindAddProduct(desk);
  bindProductTyping(desk);
  bindProductClicks(desk);
  root.querySelectorAll("[data-product-index]").forEach(updateSpecDelVisibility);
  refreshSpecWidthPreviews(root);
  renumberProductCards(root.querySelector("#foms-wizard-products"));
}

function init(): void {
  const root = document.getElementById("foms-wizard-root");
  const Client = ask<DraftClientMaker>('FomsDraftClient');
  if (!root || !Client) return;
  const desk = openDesk(root, Client);
  offer('fomsWizardDraftClient', desk.client, { forOldScripts: true });
  desk.client.bindAutosave();
  showFirstStep(desk);
  bindProducts(desk);
  bindFlags(desk);
  // 여기까지가 막 연 화면이다. 이 뒤로 바뀐 것이 없으면 떠날 때 저장하지 않아 빈 초안이 생기지 않는다.
  desk.client.markBaseline();
  void offerRecovery(desk);
  bindRecovery(desk);
  bindConflict(desk);
  bindStepButtons(desk);
  offerSubmitOnly(desk);
  bindClose(desk);
}

export function startWizard(): void {
  offer('FomsWizardMergeDraftPayload', mergeDraftPayload, { forOldScripts: true });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  else init();
}
