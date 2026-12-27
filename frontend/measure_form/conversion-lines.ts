/** 손님과 현장에 보낼 글의 한 줄 한 줄. PC 주문 화면이 만드는 글과 글자까지 같아야 한다. */
import { coerceAmount } from './amounts';
import type { Fields } from './model';

function convFormatMoneyKRW(num: number): string {
  const n = Number(num);
  if (!isFinite(n)) return "0원";
  return Math.round(n).toLocaleString("ko-KR") + "원";
}

export function convHasValue(value: unknown): boolean {
  return String(value == null ? "" : value).trim().length > 0;
}

/** '연-월-일'로 적힌 날짜를 'N월 N일'로 바꾼다. 쉼표로 여러 날을 적은 것은 하나씩 바꾼다. */
export function convFormatDateToKorean(dateStr: unknown): unknown {
  if (!dateStr) return "";
  const single = function (s: string) {
    const t = String(s).trim();
    const match = t.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (match) return Number(match[2]) + "월 " + Number(match[3]) + "일";
    return t || "";
  };
  const parts = String(dateStr).split(",").map(single).filter(Boolean);
  return parts.length ? parts.join(", ") : dateStr;
}

/** 값이 비었으면 줄을 넣지 않는다. 여러 줄이면 첫 줄에만 이름을 붙인다. */
export function convAppendLine(text: string, label: string, value: unknown): string {
  const raw = String(value == null ? "" : value).replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const trimmed = raw.trim();
  if (!trimmed) return text;
  if (trimmed.indexOf("\n") === -1) return text + label + " : " + trimmed + "\n";
  const lines = trimmed.split("\n");
  let out = text + label + " : " + String(lines[0] || "").trim() + "\n";
  for (const next of lines.slice(1)) {
    const line = next.trim();
    if (line) out += line + "\n";
  }
  return out;
}

export function convAppendExtraInputLine(text: string, value: unknown): string {
  const raw = String(value == null ? "" : value).trim();
  if (!raw) return text;
  const lines = raw.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
  const first = String(lines[0] || "").trim();
  if (!first) return text;
  let out = text + "추가 입력 : " + first + "\n";
  for (const next of lines.slice(1)) {
    const line = next.trim();
    if (line) out += line + "\n";
  }
  return out;
}

/** 자유 입력 한 줄. 금액이 숫자로만 적혀 있으면 쉼표와 '원'을 붙인다. */
function convFormatFreeInputLine(line: string): string {
  const trimmed = line.trim();
  if (!trimmed) return "";
  const colonMatch = trimmed.match(/^(.+?)[:：]\s*(.+)$/);
  if (colonMatch) {
    const label = String(colonMatch[1]).trim();
    const amountPart = String(colonMatch[2]).trim();
    if (/원$/.test(amountPart)) return label + " : " + amountPart;
    const amount = coerceAmount(amountPart);
    if (amount > 0) return label + " : " + convFormatMoneyKRW(amount);
    return trimmed;
  }
  if (/원$/.test(trimmed)) return trimmed;
  const asAmount = coerceAmount(trimmed);
  if (asAmount > 0) return convFormatMoneyKRW(asAmount);
  return trimmed;
}

function convFormatFreeInputForConversion(value: unknown): string {
  const raw = String(value == null ? "" : value).trim();
  if (!raw) return "";
  return raw
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .map(convFormatFreeInputLine)
    .filter(function (l) {
      return !!l;
    })
    .join("\n");
}

export function convAppendFreeInputBlock(text: string, value: unknown): string {
  const formatted = convFormatFreeInputForConversion(value);
  if (!formatted) return text;
  const withSuffix = formatted
    .split("\n")
    .map(function (l) {
      return l ? l + "(총견적 포함)" : l;
    })
    .join("\n");
  return text + withSuffix + "\n";
}

/** 잔금을 받은 방법. 서버의 balance_payment_method.py 와 같은 이름이어야 한다. */
const BALANCE_METHOD_PRESETS = ["네이버", "카드", "계좌입금"];

/** 잔금을 이미 받았으면 금액 뒤에 붙일 말. */
export function erpBalanceConfirmedSuffix(payment: Fields | null | undefined): string {
  if (!payment || !payment.balance_confirmed) return "";
  const method = String(payment.balance_method || "").trim();
  let label = "";
  if (BALANCE_METHOD_PRESETS.indexOf(method) >= 0) label = method;
  else if (method === "custom") label = String(payment.balance_method_text || "").trim().slice(0, 20);
  return label ? "(결제 완-" + label + ")" : "(결제 완)";
}

export function convAppendMoneyLine(text: string, label: string, amount: unknown, suffix = ""): string {
  const n = coerceAmount(amount);
  if (n <= 0) return text;
  return text + label + " : " + convFormatMoneyKRW(n) + suffix + "\n";
}
