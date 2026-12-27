/** 고르는 칸의 보기와 단계 이름. */
import { state } from './state';

/** 고르는 칸의 보기 하나. 저장하는 값과 화면에 보이는 글. */
export type Choice = [value: string, label: string];

// 도면팀이 일을 시작한 뒤의 단계. 이때 고치면 도면팀에 알림이 간다.
export const POST_DRAWING_STAGES = [
  "DRAWING",
  "CONFIRM",
  "PRODUCTION",
  "CONSTRUCTION",
  "CS",
  "COMPLETED",
];

// 컴퓨터 화면의 주문 편집(erp_order_tab.html)과 같은 보기.
export const WORKFLOW_STAGE_OPTIONS: Choice[] = [
  ["", "-"],
  ["RECEIVED", "주문접수"],
  ["MEASURE", "실측"],
  ["DRAWING", "도면"],
  ["CONFIRM", "고객컨펌"],
  ["PRODUCTION", "생산"],
  ["CONSTRUCTION", "시공"],
  ["CS", "CS"],
  ["AS_RECEIVED", "AS접수"],
  ["AS_COMPLETED", "AS완료"],
  ["COMPLETED", "완료"],
  ["AS", "AS처리"],
];
export const CONSTRUCTION_TYPE_OPTIONS: Choice[] = [
  ["", "하우드/협력사 선택"],
  ["하우드 시공", "하우드"],
  ["협력사 시공", "협력사"],
];

// 발주사 보기는 출고 설정에 적은 목록이다. 서버가 화면에 적어 주며, 설정이 비었으면 서버가 기본 이름을 채운다.
export function ordererSelectOptions(): Choice[] {
  let names: unknown = null;
  try {
    const host = document.querySelector("[data-orderer-options]");
    names = host ? JSON.parse(host.getAttribute("data-orderer-options") || "null") : null;
  } catch (e) {
    names = null;
  }
  if (!Array.isArray(names)) return [];
  return names.map(function (n: unknown): Choice {
    return [String(n), String(n)];
  });
}

export const TIME_SELECT_OPTIONS: Choice[] = [
  ["", "시간 선택"],
  ["오전", "오전"],
  ["오후", "오후"],
  ["종일", "종일"],
  ["__direct__", "직접 입력"],
];
export const ATTACHMENT_CATEGORY_OPTIONS: Choice[] = [
  ["measurement", "실측"],
  ["drawing", "도면"],
  ["construction", "시공"],
  ["as", "AS"],
];
export const TIME_PRESETS = ["오전", "오후", "종일"];

export function normalizedConstructionType(): string {
  return String(state.top.construction_type || "").trim();
}
