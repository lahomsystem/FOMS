/** 주문을 손님과 현장에 보낼 글로 바꾸고 복사한다. */
import { buildFreeInputStored, buildTotals, defaultConsult, sumItemsTotal } from './amounts';
import {
  convAppendExtraInputLine,
  convAppendFreeInputBlock,
  convAppendLine,
  convAppendMoneyLine,
  convFormatDateToKorean,
  convHasValue,
  erpBalanceConfirmedSuffix,
} from './conversion-lines';
import { specDim } from './item-cards';
import type { Fields, Item } from './model';
import { flagValue, itemsList, notesValue, partyValue, scheduleValue, siteAddress } from './order-values';
import { formEl, setStatus, state } from './state';

/** 채널톡에 보낼 글. 채널톡에 따로 뜨는 실측일 · 시간과 특이사항 줄을 빼고, 제2공장 표시(★★)는 맨 위에 남긴다. */
export function sliceConversionTextForChannelPush(text: string): string {
  const raw = text.trim();
  if (!raw) return "";
  const hasFactory2Stars = raw.split("\n").some(function (line) {
    return /^\s*★★\s*$/.test(line);
  });
  const body = raw
    .split("\n")
    .filter(function (line) {
      return !/^\s*★★\s*$/.test(line) && !/^\s*실측일\s*:/.test(line) && !/^\s*시\s*간\s*:/.test(line)
        && !/^\s*(실측|주소|연락처) 특이사항\s*:/.test(line);
    })
    .join("\n")
    .replace(/^\n+/, "")
    .trim();
  if (!hasFactory2Stars) return body;
  if (!body) return "★★";
  return "★★\n" + body;
}

/** 발주사를 적지 않은 주문의 발주사. 회사마다 달라서 서버가 화면에 적어 준다. */
function defaultOrderer(): string {
  return document.querySelector<HTMLElement>("[data-default-orderer]")?.dataset.defaultOrderer ?? "";
}

function measurementLines(): string {
  let text = flagValue("factory2") ? "★★\n" : "";
  text = convAppendLine(text, "실측일", convFormatDateToKorean(scheduleValue("measurement", "date")));
  text = convAppendLine(text, "시   간", scheduleValue("measurement", "time"));
  text = convAppendLine(text, "실측 특이사항", notesValue("measurement_note"));
  return text ? text + "\n" : "";
}

/** 손님 · 시공 · 주소 · 연락처. 특이사항은 저마다 제 줄 바로 아래에 온다. */
function customerLines(): string {
  const orderer = String(partyValue("orderer", "name") || "").trim() || defaultOrderer();
  const constructionDate = scheduleValue("construction", "date");
  let text = convAppendLine("", "고객명", partyValue("customer", "name"));
  text = convAppendLine(text, "발주사", orderer);
  text = convAppendLine(text, "시공일", constructionDate ? convFormatDateToKorean(constructionDate) : "상담");
  text = convAppendLine(text, "시공 특이사항", notesValue("construction_note"));
  text = convAppendLine(text, "시공시간", scheduleValue("construction", "time"));
  text = convAppendLine(text, "주  소", siteAddress());
  text = convAppendLine(text, "주소 특이사항", notesValue("address_note"));
  text = convAppendLine(text, "연락처", partyValue("customer", "phone"));
  text = convAppendLine(text, "연락처 특이사항", notesValue("phone_note"));
  return text + "\n";
}

function specRowText(row: Fields): string {
  const width = String(specDim(row, "spec_width", "w")).trim();
  const depth = String(specDim(row, "spec_depth", "d")).trim();
  const height = String(specDim(row, "spec_height", "h")).trim();
  return [width, depth, height].filter(Boolean).join("*");
}

/** 직접 적은 규격이 있으면 그것을, 없으면 규격 줄들을 이어 쓴다. */
function specText(item: Item): string {
  const written = String(item.spec == null ? "" : item.spec).trim();
  if (written) return written;
  const rows: Fields[] = Array.isArray(item.spec_rows) ? item.spec_rows : [];
  return rows.map(specRowText).filter(Boolean).join(", ");
}

function itemLines(item: Item): string {
  if (!item || typeof item !== "object") return "";
  const color = String(item.color == null ? "" : item.color).replace(/(\s+\(SK\))+$/g, "").trim() || "상담";
  let text = convAppendLine("", "제품명", item.product_name || item.name || "");
  text = convAppendLine(text, "규 격", specText(item));
  text = convAppendLine(text, "내 부", defaultConsult(item.internal));
  text = convAppendLine(text, "색 상", color);
  text = convAppendLine(text, "옵 션", defaultConsult(item.option_detail));
  text = convAppendLine(text, "손잡이", defaultConsult(item.handle));
  text = convAppendLine(text, "기 타", defaultConsult(item.misc));
  text = convAppendMoneyLine(text, "항목 견적", item.price);
  return convAppendExtraInputLine(text, item.extra_input);
}

/** 제품이 둘 이상이면 앞에 번호를 붙인다. */
function allItemLines(): string {
  const items = itemsList();
  return items
    .map(itemLines)
    .filter(Boolean)
    .map((lines, index) => (items.length >= 2 ? index + 1 + ".\n" : "") + lines + "\n")
    .join("");
}

function amountLines(): string {
  const a = state.amounts;
  const totals = buildTotals(sumItemsTotal(), a.deposit, a.discount, a.freeAmount);
  let text = convAppendLine("", "담당자", partyValue("manager", "name"));
  if (text) text += "\n";
  text = convAppendMoneyLine(text, "출고가", totals.shipping_price);
  text = convAppendMoneyLine(text, "예약금(선금)", totals.deposit_amount);
  text = convAppendFreeInputBlock(text, buildFreeInputStored(a.freeText, a.freeAmount));
  text = convAppendMoneyLine(text, "잔금", totals.final_amount, erpBalanceConfirmedSuffix(state.paymentBase));
  text = convAppendLine(text, "잔금메모", a.balanceNote);
  if (convHasValue(a.cashReceipt) && totals.final_amount > 0) text += "\n";
  return convAppendLine(text, "현금영수증", a.cashReceipt);
}

/** 지금 연 주문을 손님과 현장에 보낼 글로 바꾼다. PC 주문 화면이 만드는 글과 글자까지 같아야 한다. */
export function buildConversionText(): string {
  if (!state) return "";
  return (measurementLines() + customerLines() + allItemLines() + amountLines()).replace(/\n+$/, "");
}

/** 글을 새로 만들어 미리보기 칸에 넣는다. 탭을 옮겨 다시 그려도 남도록 따로 적어 둔다. */
export function refreshConversionText(): HTMLTextAreaElement | null {
  const form = formEl();
  const ta: HTMLTextAreaElement | null = form ? form.querySelector<HTMLTextAreaElement>("[data-tmf-conversion]") : null;
  const text = buildConversionText();
  if (state) state.convText = text;
  if (ta) ta.value = text;
  return ta;
}

export function copyConversionText(): void {
  const ta = refreshConversionText();
  const text = ta ? ta.value : buildConversionText();
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(
      function () {
        setStatus("변환 텍스트 복사됨", "saved");
      },
      function () {
        legacyCopy(ta);
      }
    );
    return;
  }
  legacyCopy(ta);
}

/** 클립보드에 바로 넣지 못하는 브라우저에서 미리보기 칸을 골라 복사한다. */
function legacyCopy(ta: HTMLTextAreaElement | null): void {
  if (ta && copySelected(ta)) setStatus("변환 텍스트 복사됨", "saved");
  else setStatus("복사 실패 — 텍스트를 직접 선택해 복사하세요.", "error");
}

function copySelected(ta: HTMLTextAreaElement): boolean {
  try {
    ta.removeAttribute("readonly");
    ta.select();
    document.execCommand("copy");
    ta.setAttribute("readonly", "readonly");
    return true;
  } catch {
    return false;
  }
}
