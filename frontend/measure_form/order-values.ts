/** 주문 문서에서 칸 값을 꺼내고 빈 묶음을 채운다. */
import { defaultConsult } from './amounts';
import { POST_DRAWING_STAGES } from './choices';
import type { Fields, Item } from './model';
import { state } from './state';

// 시공 담당자 글을 줄바꿈이나 쉼표로 나눠 이름 목록으로 만든다. 같은 이름은 한 번만 남긴다.
export function normalizeConstructionWorkers(value: unknown): string[] {
  let rawValues: unknown[];
  if (Array.isArray(value)) rawValues = value;
  else rawValues = String(value || "").replace(/\n/g, ",").split(",");
  const workers: string[] = [];
  rawValues.forEach(function (item) {
    let rawName = item;
    if (item && typeof item === "object") rawName = (item as Fields).name || (item as Fields).text || (item as Fields).value || "";
    const name = String(rawName || "").trim();
    if (name && workers.indexOf(name) === -1) workers.push(name);
  });
  return workers;
}

function formatConstructionWorkers(value: unknown): string {
  return normalizeConstructionWorkers(value).join("\n");
}

// ── 주문 문서의 묶음을 꺼낸다. 없거나 모양이 다르면 빈 묶음을 새로 넣는다 ───────────────────────────────────────────
function ensureObj(parent: Fields, key: string): Fields {
  if (!parent[key] || typeof parent[key] !== "object" || Array.isArray(parent[key])) {
    parent[key] = {};
  }
  return parent[key] as Fields;
}

export function ensureParty(kind: string): Fields {
  const parties = ensureObj(state.structured, "parties");
  return ensureObj(parties, kind);
}

export function ensureSite(): Fields {
  return ensureObj(state.structured, "site");
}

export function ensureFlags(): Fields {
  return ensureObj(state.structured, "flags");
}

export function ensureWorkflow(): Fields {
  return ensureObj(state.structured, "workflow");
}

export function ensureNotesObj(): Fields {
  return ensureObj(state.structured, "notes");
}

export function ensureShipment(): Fields {
  return ensureObj(state.structured, "shipment");
}

export function ensureMeasurementSchedule(): Fields {
  const sch = ensureObj(state.structured, "schedule");
  return ensureObj(sch, "measurement");
}

export function ensureConstructionSchedule(): Fields {
  const sch = ensureObj(state.structured, "schedule");
  return ensureObj(sch, "construction");
}

// 이름 · 전화 · 날짜 · 메모는 서버가 글로 준다. 아래 값 꺼내는 함수들은 비었으면 빈 글을 준다.
export function partyValue(kind: string, key: string): string {
  const p = state.structured.parties && state.structured.parties[kind];
  return p && typeof p === "object" ? (p[key] as string) || "" : "";
}

export function siteAddress(): string {
  const s = state.structured.site;
  if (!s || typeof s !== "object") return "";
  const full = (s.address_full || s.address_main || "").trim();
  const detail = (s.address_detail || "").trim();
  // 전체 주소에 상세 주소가 이미 들어 있는 주문이 있다. 그대로 이어 붙이면 동 · 호수가
  // 두 번 적히고, 저장하면 그 글이 주소로 남는다.
  if (!detail) return full;
  if (!full) return detail;
  return full.endsWith(detail) ? full : full + " " + detail;
}

export function scheduleValue(group: string, key: string): string {
  const g = state.structured.schedule && (state.structured.schedule[group] as Fields | undefined);
  return g && typeof g === "object" ? (g[key] as string) || "" : "";
}

export function flagValue(key: string): unknown {
  const f = state.structured.flags;
  return f && typeof f === "object" ? f[key] : undefined;
}

export function notesValue(key: string): string {
  const n = state.structured.notes;
  return n && typeof n === "object" && !Array.isArray(n) ? (n[key] as string) || "" : "";
}

export function workflowStage(): string {
  const w = state.structured.workflow;
  return w && typeof w === "object" ? w.stage || "" : "";
}

// 도면 단계에 들어갔거나 지난 주문인가. 그렇다면 '고치면 도면팀에 알림이 간다'는 띠를 보인다.
export function isPostDrawingStage(): boolean {
  return POST_DRAWING_STAGES.indexOf(String(workflowStage()).toUpperCase()) !== -1;
}

// 왼쪽 목록에는 실측이 아닌 단계의 주문도 있다. 서버는 지금 단계를 끝내고 다음으로 넘기므로, 실측 단계가 아닐 때
// 누르면 단추에 적힌 '도면 단계로 넘기기'와 다른 단계로 넘어간다. 그래서 실측 단계에서만 단추를 보인다.
export function isMeasureStage(): boolean {
  return String(workflowStage()).toUpperCase() === "MEASURE";
}

export function constructionWorkersText(): string {
  const sh = state.structured.shipment;
  return formatConstructionWorkers(sh && typeof sh === "object" ? sh.construction_workers : []);
}

// 제품마다 시공자를 다르게 정한 주문인가. 그렇다면 시공 담당자 칸을 잠근다. 시공자는 출고표에서 고친다.
export function constructionWorkersSplit(): boolean {
  const sh = state.structured.shipment;
  const map = sh && typeof sh === "object" ? sh.item_workers : null;
  return !!(map && typeof map === "object" && !Array.isArray(map) && Object.keys(map).length);
}

export function itemsList(): Item[] {
  return Array.isArray(state.structured.items) ? state.structured.items : [];
}

interface SpecRow extends Fields {
  spec_width: string;
  spec_depth: string;
  spec_height: string;
}

// 예전 주문은 규격을 w · d · h 라는 짧은 이름으로 저장했다.
function specText(row: Fields, key: string, olderKey: string): string {
  return String(row[key] != null ? row[key] : row[olderKey] || "").trim();
}

// 가로 · 세로 · 높이 가운데 하나라도 적은 줄만 남긴다.
function filledSpecRows(rows: unknown): SpecRow[] {
  const kept: SpecRow[] = [];
  (Array.isArray(rows) ? rows : []).forEach(function (r: Fields | null) {
    if (!r || typeof r !== "object") return;
    const w = specText(r, "spec_width", "w");
    const d = specText(r, "spec_depth", "d");
    const h = specText(r, "spec_height", "h");
    if (w || d || h) kept.push({ spec_width: w, spec_depth: d, spec_height: h });
  });
  return kept;
}

function specLine(row: SpecRow): string {
  return [row.spec_width, row.spec_depth, row.spec_height].filter(Boolean).join("x");
}

// 첫 줄은 제품의 가로 · 세로 · 높이에도 적고, 모든 줄을 이은 글은 규격 칸에 적는다.
function writeSpec(item: Item): void {
  const kept = filledSpecRows(item.spec_rows);
  const first = kept[0] || { spec_width: "", spec_depth: "", spec_height: "" };
  item.spec_rows = kept;
  item.spec_width = first.spec_width;
  item.spec_depth = first.spec_depth;
  item.spec_height = first.spec_height;
  item.spec = kept.map(specLine).join(", ") || String(item.spec || "");
}

function normalizeItem(item: Item): void {
  ["option_detail", "handle", "internal", "misc"].forEach(function (k) {
    item[k] = defaultConsult(item[k]);
  });
  const colorRaw = String(item.color == null ? "" : item.color).replace(/(\s+\(SK\))+$/g, "").trim();
  item.color = colorRaw || "상담";
  const pd = String(item.price == null ? "" : item.price).replace(/[^0-9]/g, "");
  item.price = pd ? parseInt(pd, 10) : "";
  writeSpec(item);
}

// 저장하기 바로 전에 제품을 다듬는다. 빈칸은 '상담'으로, 금액은 숫자로, 규격은 이은 글로 적는다.
export function normalizeItemsForSave(): void {
  itemsList().forEach(function (item) {
    if (item && typeof item === "object") normalizeItem(item);
  });
}
