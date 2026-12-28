/** 저장해 둔 초안을 되살리고, 다른 기기에서 고친 것과 부딪히면 무엇을 남길지 묻는다. */
import { type Desk, type RemoteDraft, moveTo } from './desk';
import { applyPayload } from './fill';
import { buildPayload, mergeDraftPayload } from './merge';

/** 물어보는 동안 상대 초안을 물음 상자에 맡겨 둔다. */
interface AskingBox extends HTMLElement {
  remoteDraft?: RemoteDraft;
}

const recoverBox = ({ root }: Desk): AskingBox | null => root.querySelector<AskingBox>("#foms-wizard-recover");
const conflictBox = ({ root }: Desk): AskingBox | null => root.querySelector<AskingBox>("#foms-wizard-conflict");

export function askConflict(desk: Desk, remote: RemoteDraft): void {
  const box = conflictBox(desk);
  if (!box) return;
  box.classList.add("is-open");
  box.remoteDraft = remote;
}

export function fillFromRemote(desk: Desk, remote: RemoteDraft): void {
  const payload = remote.payload || {};
  applyPayload(desk.root, payload, desk.draftKey, desk.save);
  if (payload.step) moveTo(desk, payload.step);
}

/** 남아 있던 초안이 있으면 되살릴지 묻는 띠를 띄운다. */
export async function offerRecovery(desk: Desk): Promise<void> {
  const remote = await desk.client.load();
  const box = recoverBox(desk);
  if (!remote?.payload || !box) return;
  const words = box.querySelector("span");
  if (remote.kept && words) words.textContent = "저장하지 못한 내용이 있습니다.";
  box.classList.add("is-visible");
  box.remoteDraft = remote;
}

export function bindRecovery(desk: Desk): void {
  desk.root.querySelector("#foms-wizard-recover-btn")?.addEventListener("click", () => {
    const box = recoverBox(desk);
    if (box?.remoteDraft) desk.client.applyRemote(box.remoteDraft);
    box?.classList.remove("is-visible");
  });
}

function keepMine({ client }: Desk, remote: RemoteDraft): void {
  if (!remote.updated_at) return;
  client.updatedAt = remote.updated_at;
  void client.flush();
}

function keepBoth(desk: Desk, remote: RemoteDraft): void {
  const { root, client } = desk;
  const merged = mergeDraftPayload(buildPayload(root, desk.step), remote.payload || {});
  applyPayload(root, merged, desk.draftKey, desk.save);
  moveTo(desk, merged.step || desk.step);
  client.updatedAt = remote.updated_at || client.updatedAt;
  void client.flush();
}

/** 부딪혔을 때 고른 대로 한다. '나중에'는 창만 닫는다. */
export function bindConflict(desk: Desk): void {
  const box = conflictBox(desk);
  box?.addEventListener("click", (event) => {
    const button = (event.target as Element).closest("[data-conflict]");
    if (!button) return;
    const remote = box.remoteDraft || {};
    const choice = button.getAttribute("data-conflict");
    if (choice === "remote") desk.client.applyRemote(remote);
    if (choice === "mine") keepMine(desk, remote);
    if (choice === "merge") keepBoth(desk, remote);
    box.classList.remove("is-open");
  });
}
