/** 주문서의 칸을 고치면 그 자리에서 바로 저장한다. */
import { ask } from '../../shell/hub';

/**
 * 화면에 열린 주문 하나. 화면을 열 때마다 새로 만들어 넘긴다.
 * 그래야 다른 주문으로 옮긴 뒤에 끝난 저장이나 그때 누른 [실행 취소]가 처음 주문에 남는다.
 */
interface OpenOrder {
  id: number;
  /** 서버가 마지막으로 알려 준 고친 때. 그사이 다른 사람이 고쳤는지 서버가 이것으로 안다. */
  updatedAt: string | null;
}

/** 고친 칸 하나를 서버에 보낸 답. */
interface FieldAnswer {
  success?: boolean;
  structured_updated_at?: string | null;
  change_reason_required?: boolean;
  change_set?: unknown;
}

const DEBOUNCE_MS = 400;
const UNDO_MS = 5000;

/** [저장]을 눌러야 저장하는 칸과 서버가 아는 자리. */
const FIELD_MAP = {
  "erp-customer-phone": "parties.customer.phone",
  "erp-address": "site.address_full",
  "erp-measurement-date": "schedule.measurement.date",
  "erp-construction-date": "schedule.construction.date",
};

/** 품목 줄에서 저장하는 칸. critical 이면 [저장]을 눌러야 저장한다. */
const ITEM_FIELDS: Record<string, { critical: boolean } | undefined> = {
  internal: { critical: false },
  color: { critical: false },
  option_detail: { critical: false },
  handle: { critical: false },
  misc: { critical: false },
  extra_input: { critical: false },
  price: { critical: true },
  measurement_date: { critical: true },
  construction_date: { critical: true },
};

/** 알림 띠를 찾고, 없으면 만든다. 화면을 옮겨도 남게 body 에 둔다. */
function toastBox(): HTMLElement {
  const found = document.getElementById("foms-inline-toast");
  if (found) return found;
  const el = document.createElement("div");
  el.id = "foms-inline-toast";
  el.className = "foms-inline-toast";
  document.body.appendChild(el);
  return el;
}

/** 알림 띠를 잠깐 띄운다. undoFn 을 주면 [실행 취소]를 달고 조금 더 오래 둔다. */
function toast(message: string, undoFn?: () => void): void {
  const el = toastBox();
  el.innerHTML = "";
  el.appendChild(document.createTextNode(message));
  if (undoFn) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "foms-inline-toast__undo";
    btn.textContent = "실행 취소";
    btn.addEventListener("click", function () {
      undoFn();
      el.classList.remove("is-visible");
    });
    el.appendChild(btn);
  }
  el.classList.add("is-visible");
  setTimeout(function () {
    el.classList.remove("is-visible");
  }, undoFn ? UNDO_MS : 2200);
}

/** 연결이 끊겼을 때 줄을 세워 두는 함수. 오프라인 저장을 켠 화면에만 있다. */
const offlineQueue = () => ask<(url: string, options: RequestInit) => Promise<unknown>>('fomsOfflineEnqueueRequest');

/** 고친 칸 하나를 저장한다. previousValue 를 주면 [실행 취소]로 되돌릴 수 있다. */
async function patchField(order: OpenOrder, fieldPath: string, value: string, previousValue?: string): Promise<void> {
  const url = "/api/orders/" + order.id + "/structured/fields";
  const options: RequestInit = {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-If-Match": order.updatedAt || "",
    },
    body: JSON.stringify({ field: fieldPath, value: value }),
  };
  const keepForLater = async (enqueue: NonNullable<ReturnType<typeof offlineQueue>>): Promise<void> => {
    await enqueue(url, options);
    toast("오프라인 저장됨 · 연결 시 동기화");
  };
  const queue = offlineQueue();
  if (!navigator.onLine && queue) return keepForLater(queue);
  try {
    const res = await fetch(url, options);
    takeAnswer(order, fieldPath, previousValue, res.status, await res.json());
  } catch {
    const queueNow = offlineQueue();
    if (queueNow) return keepForLater(queueNow);
    toast("저장 실패");
  }
}

/** 서버의 답을 받아 알리고, 저장됐으면 고친 때를 새로 적는다. */
function takeAnswer(order: OpenOrder, fieldPath: string, previousValue: string | undefined, status: number, data: FieldAnswer | null): void {
  if (status === 409) {
    window.alert("다른 기기에서 변경되었습니다. 새로고침 후 다시 시도해주세요.");
    return;
  }
  if (!data || !data.success) {
    toast("저장 실패");
    return;
  }
  order.updatedAt = data.structured_updated_at || order.updatedAt;
  toast("저장됨", previousValue === undefined ? undefined : () => { patchField(order, fieldPath, previousValue); });
  tellSaved(order, fieldPath, data);
}

/** 저장됐다고 다른 스크립트에 알린다. */
function tellSaved(order: OpenOrder, fieldPath: string, data: FieldAnswer): void {
  // 칸을 떠나면 저절로 저장되므로 바꾼 까닭을 창으로 막아 묻지 않는다. 듣는 쪽이 띠로 묻는다.
  if (data.change_reason_required === true && data.change_set) {
    document.dispatchEvent(new CustomEvent("foms:change-reason-required", {
      detail: { orderId: order.id, changeSet: data.change_set, mode: "inline" },
    }));
  }
  if (fieldPath.indexOf("items.") === 0) {
    document.dispatchEvent(
      new CustomEvent("foms-inline-saved", { detail: { field: fieldPath, itemIndex: Number(fieldPath.split(".")[1]) } })
    );
  }
}

/** 품목 줄이 몇 번째인지 센다. 못 찾으면 첫 줄로 본다. */
function itemIndexFromRow(row: Element): number {
  const rows = Array.from(
    document.querySelectorAll("#erp-items .card, #erp-items .erp-item-row, #erp-items > div")
  );
  return Math.max(0, rows.indexOf(row));
}

/** 연락처 · 주소 · 실측일 · 시공일 칸 옆에 [저장]을 단다. */
function bindHeaderFields(order: OpenOrder): void {
  Object.entries(FIELD_MAP).forEach(function ([id, path]) {
    const el = document.querySelector<HTMLInputElement>("#" + id);
    if (!el) return;
    el.setAttribute("data-foms-inline", path);
    el.setAttribute("data-foms-inline-critical", "1");
    const wrap = el.closest(".col-md-6, .col-md-4, .col-12") || el.parentElement;
    if (wrap && !wrap.querySelector(".foms-inline-save-btn")) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "foms-btn foms-btn--sm foms-inline-save-btn";
      btn.textContent = "저장";
      btn.addEventListener("click", function () {
        patchField(order, path, el.value, el.dataset.fomsInlinePrev || el.defaultValue);
      });
      wrap.appendChild(btn);
    }
    el.addEventListener("focus", function () {
      el.dataset.fomsInlinePrev = el.value;
    });
  });
}

/** 품목 줄에서 바로 저장하는 칸이면 그 칸과 저장하는 법을 준다. */
function itemCell(target: EventTarget | null) {
  const el = target as HTMLInputElement | null;
  const key = el?.dataset?.erp;
  const field = key ? ITEM_FIELDS[key] : undefined;
  return el && key && field ? { el, key, critical: field.critical } : null;
}

/** 칸을 떠나면 조금 기다렸다가 저장한다. [저장]을 눌러야 하는 칸에는 표시만 단다. */
function saveOnLeave(order: OpenOrder, waiting: Map<string, ReturnType<typeof setTimeout>>, ev: Event): void {
  const cell = itemCell(ev.target);
  if (!cell) return;
  const { el } = cell;
  const row =
    el.closest(".card") ||
    el.closest(".erp-item-row") ||
    el.closest("[data-item-index]") ||
    el.closest("#erp-items > div");
  if (!row) return;
  const path = "items." + itemIndexFromRow(row) + "." + cell.key;
  el.setAttribute("data-foms-inline", path);
  if (cell.critical) {
    el.setAttribute("data-foms-inline-critical", "1");
    return;
  }
  clearTimeout(waiting.get(path));
  waiting.set(path, setTimeout(function () {
    patchField(order, path, el.value);
  }, DEBOUNCE_MS));
}

/** 품목 줄의 [저장]을 누르면 그 줄의 금액과 날짜를 하나씩 저장한다. */
function saveRow(order: OpenOrder, ev: Event): void {
  const btn = (ev.target as Element).closest("[data-foms-inline-save-item]");
  const row = btn?.closest(".card, .erp-item-row, #erp-items > div");
  if (!row) return;
  const idx = itemIndexFromRow(row);
  row.querySelectorAll("[data-erp]").forEach(function (input) {
    const cell = itemCell(input);
    if (!cell?.critical) return;
    patchField(order, "items." + idx + "." + cell.key, cell.el.value, cell.el.dataset.fomsInlinePrev || "");
  });
}

/** 나중에 더하는 품목 줄까지 들리게 목록에서 한꺼번에 듣는다. */
function bindItemDelegation(order: OpenOrder): void {
  const wrap = document.getElementById("erp-items");
  if (!wrap) return;
  const waiting = new Map<string, ReturnType<typeof setTimeout>>();
  wrap.addEventListener("blur", (ev) => { saveOnLeave(order, waiting, ev); }, true);
  wrap.addEventListener("click", (ev) => { saveRow(order, ev); });
  wrap.addEventListener("focusin", function (ev) {
    const cell = itemCell(ev.target);
    if (cell?.critical) cell.el.dataset.fomsInlinePrev = cell.el.value;
  });
}

/** 마지막으로 고친 때를 받아 둔다. 못 받아도 저장은 할 수 있다. */
function loadUpdatedAt(order: OpenOrder): Promise<void> {
  return fetch("/api/orders/" + order.id + "/structured", { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (body: FieldAnswer | null) {
      if (body && body.success) {
        order.updatedAt = body.structured_updated_at || null;
      }
    })
    .catch(function () {
      // 고친 때를 모르면 빈 채로 보내고, 서버는 겹쳤는지 묻지 않고 받는다.
    });
}

/** 어느 칸이 저절로 저장되는지 폼 맨 위에 한 번 적는다. */
function showGuide(root: ParentNode): void {
  if (document.getElementById("foms-inline-onboarding")) return;
  const onboarding = document.createElement("div");
  onboarding.id = "foms-inline-onboarding";
  onboarding.className = "foms-inline-onboarding";
  onboarding.textContent =
    "일반 필드는 입력 후 자동 저장됩니다. 금액·일정·연락처·주소는 저장 버튼을 눌러주세요.";
  root.querySelector("#erp-form")?.prepend(onboarding);
}

function init(): void {
  const config = document.getElementById("erp-order-config");
  if (!config || config.getAttribute("data-foms-inline-enabled") !== "true") {
    return;
  }
  const order: OpenOrder = { id: Number(config.getAttribute("data-order-id") || 0), updatedAt: null };
  if (!order.id) return;

  document.body.classList.add("foms-inline-enabled");
  const root = document.getElementById("erp-order") || document;
  showGuide(root);

  loadUpdatedAt(order).then(function () {
    bindHeaderFields(order);
    bindItemDelegation(order);
    ask<{ init?: (root: ParentNode) => void }>('fomsProductItem')?.init?.(root);
  });
}

export function startInlineEdit(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    init();
  }
}
