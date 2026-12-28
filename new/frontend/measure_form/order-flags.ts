/** 긴급 · 지방 같은 주문 표시와 맨 위 손님 칸. */
import { html, setHtml } from '../shell/html';
import type { Html } from '../shell/html';
import { textField } from './fields';
import type { CheckLock } from './fields';
import { notesValue, partyValue, siteAddress } from './order-values';
import { formEl, injectEl, state } from './state';

/** 회사마다 다른 이름. 화면 템플릿이 양식 자리에 data-* 로 적어 준다. */
function companyName(key: "factory2-label" | "cs-team-short"): string {
  return injectEl()?.getAttribute("data-" + key) ?? "";
}

/** 제2공장 계약 표시의 이름. */
export function factory2Contract(): string {
  return companyName("factory2-label") + " 계약";
}

/** 바꾸기 전에 한 번 더 묻는 표시와 그 이름. */
const ORDER_FLAG_LABELS: Record<string, () => string> = {
  regional: () => "지방 주문",
  factory2: factory2Contract,
};

function orderFlagsEditable(field: string): boolean {
  if (!state) return true;
  // 제2공장 계약은 영업팀도 바꿀 수 있어 지방 주문과 따로 본다.
  if (field === "factory2") return state.canToggleFactory2 !== false;
  return state.canToggleFlags !== false;
}

export function orderFlagLock(field: string): CheckLock {
  if (orderFlagsEditable(field)) return {};
  const who = companyName("cs-team-short") + (field === "factory2" ? "·영업팀·관리자" : "·관리자");
  return { disabled: true, title: who + "만 변경할 수 있습니다." };
}

/** 표시를 바꿀지 묻는다. 그만두면 체크를 되돌리고 false 를 준다. */
export function confirmOrderFlagToggle(field: string, input: HTMLInputElement | HTMLSelectElement | null): boolean {
  const label = ORDER_FLAG_LABELS[field];
  if (!label || !input || input.type !== "checkbox") return true;
  const next = !!input.checked;
  if (window.confirm("'" + label() + "'을(를) " + (next ? "켤까요?" : "끌까요?"))) return true;
  input.checked = !next;
  return false;
}

/** 특이사항이 적힌 칸마다 하나씩 붙는 배지. */
function renderBadges(): Html {
  const badges = [["phone_note", "연락처 특이"], ["address_note", "주소 특이"], ["measurement_note", "실측 특이"]] as const;
  const written = badges.filter(([key]) => String(notesValue(key)).trim());
  if (!written.length) return html`<span class="foms-tmf__badge-none">특이사항 없음</span>`;
  return html`${written.map(([, name]) => html`<span class="foms-tmf__badge">${name}</span>`)}`;
}

export function refreshBadges(): void {
  const host = formEl()?.querySelector("[data-tmf-badges]");
  if (host) setHtml(host, renderBadges());
}

export function renderContextCard(): Html {
  return html`<section class="foms-tmf__section">
    <h5 class="foms-tmf__title">현장 컨텍스트</h5>
    <div class="foms-tmf__badges" data-tmf-badges>${renderBadges()}</div>
    <div class="foms-tmf__formgrid">
      ${textField("고객명", "customer_name", partyValue("customer", "name"))}
      ${textField("연락처", "customer_phone", partyValue("customer", "phone"), { inputmode: "tel" })}
      ${textField("현장 주소", "site_address", siteAddress(), { full: true, placeholder: "도로명/지번 주소" })}
    </div>
  </section>`;
}
