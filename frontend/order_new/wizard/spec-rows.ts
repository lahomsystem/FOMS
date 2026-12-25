/** 제품 카드의 규격 줄(가로 · 깊이 · 높이)을 늘리고, 가로를 더한 값을 옆에 보여 준다. */
import { ask } from '../../shell/hub';
import type { Field } from './types';

const ROW = "[data-spec-row]";
const PREVIEW = "[data-spec-w-preview]";

/** 음성 입력 스크립트가 내놓은 것 가운데 여기서 쓰는 것. */
interface VoiceInput {
  attachWizard?: (scope: Element) => void;
}

export function attachVoice(scope: Element): void {
  ask<VoiceInput>('FomsVoiceInput')?.attachWizard?.(scope);
}

/** 요소를 베낀 뒤 적힌 값을 비운다. 베낀 마이크 단추는 눌러도 듣지 않으므로 지우고, 붙일 때 새로 단다. */
export function clearCopy(copy: Element): void {
  copy.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("input, textarea").forEach((field) => { field.value = ""; });
  copy.querySelectorAll(PREVIEW).forEach((preview) => showPreview(preview, ""));
  copy.querySelectorAll(".foms-voice-btn").forEach((button) => button.remove());
  copy.querySelectorAll("[data-foms-voice-bound]").forEach((field) => field.removeAttribute("data-foms-voice-bound"));
}

/** 규격 줄이 하나뿐이면 지우는 단추를 숨긴다. */
export function updateSpecDelVisibility(card: Element): void {
  const rows = card.querySelector("[data-spec-rows]")?.querySelectorAll(ROW) ?? [];
  rows.forEach((row) => {
    const del = row.querySelector<HTMLElement>("[data-spec-del]");
    if (del) del.hidden = rows.length <= 1;
  });
}

function showPreview(preview: Element, text: string, invalid = false): void {
  preview.textContent = text;
  preview.classList.toggle("is-invalid", invalid);
}

/** 가로 칸에 적은 식을 더해 옆에 보여 준다. 더하는 규칙은 견적 계산기의 것을 그대로 부른다. */
export function updateSpecWidthPreview(field: Field): void {
  const preview = field.closest(ROW)?.querySelector(PREVIEW);
  if (!preview) return;
  const raw = field.value.trim();
  const evalWidth = ask<(text: string) => number>('evalSpecWidthMm');
  if (!raw || !evalWidth) {
    showPreview(preview, "");
    return;
  }
  const mm = Math.round(evalWidth(raw));
  if (!mm) {
    // 숫자를 하나도 못 읽으면 0mm 로 저장되고 출고 계산까지 틀어지므로 알려 준다.
    showPreview(preview, "가로 표기를 확인하세요", true);
    return;
  }
  // 숫자만 적었으면 같은 값을 되풀이하지 않는다. 그 밖에는 읽어 낸 값을 늘 보여 준다.
  // 57OO(영문 O)처럼 잘못 적어 57mm 로 읽혀도 직원이 그 자리에서 알아챈다.
  showPreview(preview, /^[\d\s]+$/.test(raw) ? "" : `총 ${mm.toLocaleString("ko-KR")}mm`);
}

export function refreshSpecWidthPreviews(scope: Element): void {
  scope.querySelectorAll<Field>('[data-product-field="spec_width"]').forEach(updateSpecWidthPreview);
}

/** 첫 줄을 베껴 빈 규격 줄을 하나 더한다. */
export function addSpecRow(card: Element): Element | null {
  const wrap = card.querySelector("[data-spec-rows]");
  const first = wrap?.querySelector(ROW);
  if (!wrap || !first) return null;
  const copy = first.cloneNode(true) as Element;
  clearCopy(copy);
  wrap.appendChild(copy);
  attachVoice(copy);
  updateSpecDelVisibility(card);
  return copy;
}

/** 규격 줄이 `count` 개를 넘으면 뒤에서부터 지운다. 마지막 한 줄은 지우지 않는다. */
export function trimSpecRows(card: Element, count: number): void {
  const rows = [...card.querySelectorAll(`[data-spec-rows] ${ROW}`)];
  rows.slice(Math.max(count, 1)).forEach((row) => row.remove());
  updateSpecDelVisibility(card);
}

export function setSpecRowCount(card: Element, count: number): void {
  const wrap = card.querySelector("[data-spec-rows]");
  if (!wrap) return;
  while (wrap.querySelectorAll(ROW).length < count) addSpecRow(card);
  trimSpecRows(card, count);
}
