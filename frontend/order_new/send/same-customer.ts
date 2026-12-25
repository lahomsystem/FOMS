/**
 * 마지막 확인 단계에 들어오면 같은 고객의 진행 중인 주문을 물어 맨 위에 알려 준다. 등록은 막지 않는다.
 * 고객 이름은 보내지 않는다(찾는 데 쓰지 않고, 주소창 기록과 접속 기록에 남는다).
 * 자리는 화면 낭독기가 읽도록 늘 두고 비었을 때는 눈에만 숨긴다. 주소는 저장된 값이라 글로만 넣는다.
 */

const TITLE = "이 고객의 진행 중인 주문이 있습니다";
const OPEN_LABEL = "그 주문 열기";
const CONFIRM_STEP = "4";
const EMPTY_CLASS = "visually-hidden";

/** 서버가 알려 주는 진행 중 주문 한 건. */
interface SameOrder {
  order_id: number | string;
  stage_label?: string;
  construction_dates?: unknown;
  address?: string;
  url?: string;
  mobile_url?: string;
}

interface Found {
  orders?: unknown;
  more?: number | string;
}

interface LookupReply {
  success?: boolean;
  data?: Found;
}

/** 화면 하나를 지켜보는 동안의 값. 화면을 새로 열면 처음부터 다시다. */
interface Watch {
  root: Element;
  box: Element;
  lookupUrl: string;
  lastKey: string | null;
  requestSeq: number;
  denied: boolean;
}

function fieldValue(id: string): string {
  const el = document.getElementById(id) as HTMLInputElement | null;
  return el ? String(el.value || "").trim() : "";
}

/** 연-월-일 꼴의 날은 월/일로 줄인다. 꼴이 다르면 그대로 둔다. */
function shortDate(value: unknown): string {
  const match = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(String(value || ""));
  // 꼴이 맞으면 묶음 셋이 늘 있다.
  return match ? parseInt(match[2]!, 10) + "/" + parseInt(match[3]!, 10) : String(value || "");
}

/** 주문 한 줄 글. 번호 · 단계 · 시공일 · 주소를 차례로 잇는다. */
function orderText(order: SameOrder): string {
  const parts = ["주문 #" + order.order_id];
  if (order.stage_label) parts.push(order.stage_label + " 단계");
  const dates: unknown[] = Array.isArray(order.construction_dates) ? order.construction_dates : [];
  if (dates.length) parts.push("시공 " + dates.map(shortDate).join(", "));
  if (order.address) parts.push(order.address);
  return parts.join(" · ");
}

function hide({ box }: Watch): void {
  box.classList.add(EMPTY_CLASS);
  box.textContent = "";
}

/** JSON 이 아닌 답(권한 밖 역할이 받는 로그인 화면 따위)이면 null. */
async function readJson(response: Response): Promise<LookupReply | null> {
  const type = response.headers.get("Content-Type") || "";
  if (type.indexOf("application/json") === -1) return null;
  try {
    return (await response.json()) as LookupReply;
  } catch (parseError) {
    return null;
  }
}

function orderRow(order: SameOrder): HTMLSpanElement {
  const row = document.createElement("span");
  row.appendChild(document.createTextNode(orderText(order) + " "));
  const href = order.mobile_url || order.url;
  if (href) {
    const link = document.createElement("a");
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = OPEN_LABEL;
    link.setAttribute("aria-label", OPEN_LABEL + " (주문 #" + order.order_id + ")");
    row.appendChild(link);
  }
  return row;
}

function render(watch: Watch, data: Found): void {
  const orders: SameOrder[] = Array.isArray(data.orders) ? data.orders : [];
  if (!orders.length) {
    hide(watch);
    return;
  }
  const title = document.createElement("strong");
  title.textContent = TITLE;
  const nodes: Node[] = [title];
  orders.forEach(function (order) {
    nodes.push(orderRow(order));
  });
  const more = parseInt(String(data.more), 10) || 0;
  if (more > 0) {
    const rest = document.createElement("span");
    rest.textContent = "외 " + more + "건";
    nodes.push(rest);
  }
  // 새로 만든 줄을 다 만든 다음에 한 번에 갈아 끼운다.
  watch.box.textContent = "";
  watch.box.append(...nodes);
  watch.box.classList.remove(EMPTY_CLASS);
}

/** 서버에 묻고 답을 보여 준다. `mine` 은 몇 번째 물음인지다. */
async function lookUp(watch: Watch, params: URLSearchParams, mine: number): Promise<void> {
  try {
    const response = await fetch(watch.lookupUrl + "?" + params.toString(), {
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
    const data = response.status === 403 ? null : await readJson(response);
    if (response.status === 403 || data === null) {
      watch.denied = true; // 막힌 역할 — 이 화면에서는 다시 묻지 않는다
      hide(watch);
      return;
    }
    if (mine !== watch.requestSeq) return; // 늦게 온 옛 답은 버린다
    if (!response.ok || !data || !data.success) {
      hide(watch);
      return;
    }
    render(watch, data.data || {});
  } catch (error) {
    if (mine === watch.requestSeq) hide(watch);
    console.warn("[wizard-same-customer] 진행 중 주문 확인 실패", error);
  }
}

/** 확인 단계에 들어올 때 묻는다. 같은 입력이면 다시 묻지 않는다. */
async function check(watch: Watch): Promise<void> {
  if (watch.denied) return;
  const phone = fieldValue("wiz-phone");
  const address = fieldValue("wiz-address");
  const key = phone + "|" + address;
  if (key === watch.lastKey) return;
  watch.lastKey = key;
  const mine = ++watch.requestSeq;
  if (!phone && !address) {
    hide(watch);
    return;
  }
  await lookUp(watch, new URLSearchParams({ phone: phone, address: address }), mine);
}

function onStepChange(watch: Watch): void {
  if (watch.root.getAttribute("data-current-step") === CONFIRM_STEP) check(watch);
}

export function startWizardSameCustomer(): void {
  const root = document.getElementById("foms-wizard-root");
  const box = document.getElementById("foms-wizard-same-customer");
  if (!root || !box) return;
  const lookupUrl = box.getAttribute("data-lookup-url") || "";
  if (!lookupUrl) return;

  const watch: Watch = { root, box, lookupUrl, lastKey: null, requestSeq: 0, denied: false };
  new MutationObserver(function () {
    onStepChange(watch);
  }).observe(root, { attributes: true, attributeFilter: ["data-current-step"] });
  onStepChange(watch);
}
