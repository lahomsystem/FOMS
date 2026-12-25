/**
 * 주문 수정 화면의 스크립트를 진짜로 돌리는 가짜 화면과 가짜 서버. 주문 화면의 node 점검들이 함께 쓴다.
 *
 * 진짜: 주문 화면 · 자동 저장 · 단계 규칙 · 규격 셈(단가 묶음) · 할인 줄 · PUSH 표시 스크립트.
 * 가짜: 화면 칸(값 · 체크 · 이벤트만 움직인다), 시계(tick 으로 넘긴다), 브라우저 저장소(Map), 주문 하나를 가진 서버.
 */
const { webcrypto } = require("crypto");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ORDERS = path.join(__dirname, "..", "..", "static", "js", "orders");
const SCRIPTS = ["erp-discount-items.js", "erp-order-shared.js", "erp-stage-override.js", "erp-order-autosave.js", "erp-spec-calc.js", "erp-channel-push-confirm.js"]
    .map((name) => new vm.Script(fs.readFileSync(path.join(ORDERS, name), "utf8"), { filename: name }));
const ORDER_ID = 7;
const ITEM_CELLS = ["product_name", "spec", "option_detail", "color", "handle", "misc", "internal", "price"];
const SPEC_CELLS = ["spec_width", "spec_depth", "spec_height"];
const NAME = "erp-customer-name"; // 점검마다 고쳐 보는 칸
let now = 1700000000000; // 모든 화면이 함께 보는 시계

const copy = (value) => JSON.parse(JSON.stringify(value));

function assertEq(actual, expected, label) {
    const [got, want] = [JSON.stringify(actual), JSON.stringify(expected)];
    if (got !== want) throw new Error(`${label}: expected ${want}, got ${got}`);
}

/** 어떤 칸이든 받아 주는 가짜 요소. 값 · 체크 · 이벤트만 진짜처럼 움직인다. */
function fakeElement(id, extra) {
    const listeners = {};
    return Object.assign({
        id, value: "", checked: false, textContent: "", innerHTML: "", style: {}, dataset: {}, attributes: {}, children: [], options: [],
        selectedIndex: -1, type: "text", isConnected: true,
        classList: { add() {}, remove() {}, toggle() {}, replace() {}, contains: () => false },
        getAttribute(name) { return this.attributes[name] ?? null; },
        setAttribute(name, value) { this.attributes[name] = String(value); },
        removeAttribute(name) { delete this.attributes[name]; },
        hasAttribute(name) { return name in this.attributes; },
        appendChild(child) { this.children.push(child); return child; },
        insertBefore(child) { this.children.push(child); return child; },
        querySelector: () => null, querySelectorAll: () => [], closest: () => null, contains: () => false,
        remove() {}, focus() {}, scrollIntoView() {}, getClientRects: () => [],
        addEventListener(type, handler) { (listeners[type] ||= []).push(handler); },
        removeEventListener() {}, dispatchEvent() { return true; },
        /** 이벤트를 일으키고, 처리하는 함수들이 끝날 때까지 기다린다. */
        fire(type) {
            const event = { target: this, type, preventDefault() {}, stopPropagation() {} };
            return Promise.all((listeners[type] || []).map((handler) => handler.call(this, event)));
        },
    }, extra);
}

/** 제품 한 줄. 진짜 줄은 HTML 로 그리므로 여기서는 읽고 쓰는 칸만 둔다. `products` 가 거짓이면 단가 묶음이 안 붙는다. */
function fakeItemRow(item, products) {
    const cell = (name) => fakeElement(name, { dataset: { erp: name }, value: String(item[name] ?? "") });
    const cells = [...ITEM_CELLS.map(cell), fakeElement("no_drawing", { type: "checkbox", dataset: { erp: "no_drawing" }, checked: !!item.no_drawing })];
    const specs = SPEC_CELLS.map(cell);
    const find = (list) => (selector) => list.find((one) => selector.includes(`"${one.dataset.erp}"`)) || null;
    const specRow = fakeElement("spec-row", { querySelector: find(specs) });
    return fakeElement("item-row", {
        dataset: { itemUid: item.uid || "" },
        __erpPricing: { enabled: products, product_id: products ? 1 : null, option_rows: [] },
        querySelector: find([...cells, ...specs]),
        querySelectorAll: (selector) => (selector === ".erp-spec-row" ? [specRow] : selector === "[data-erp]" ? cells : []),
    });
}

/**
 * 주문 하나를 가진 서버. 저장은 If-Match 가 지금 번호와 맞아야 받는다(없으면 428, 다르면 409).
 * AS 접수는 번호와 상관없이 받고, 시공 담당자를 비우고, 접수 바로 앞 번호를 함께 돌려준다 — 진짜 서버와 같다.
 * 새 주문은 초안 번호를 보내면 그 초안에, 안 보내면 새 초안에 적는다(진짜 서버의 규칙은 test_erp_waiting_drafts.py 가 본다).
 * `meanwhile` 을 넣으면 답하기 앞에 한 번씩 불린다 — 기다리는 동안 사람이 하는 일을 흉내 낸다.
 */
function makeServer(change = {}) {
    const server = {
        version: 5,
        calls: [],
        broken: false, // 참이면 주문을 다시 못 읽는다
        meanwhile: null,
        drafts: [], // 새 주문 초안. 새것이 앞이다
        lastDraftId: 100,
        promoted: 0, // 이미 [저장]한 초안의 번호. 자동 저장은 여기에 아무것도 적지 않는다
        order: {
            received_date: "2026-12-01", received_time: "", notes: "", is_self_measurement: false, is_regional: false,
            construction_type: "", shipping_scheduled_date: "",
            structured_data: {
                workflow: { stage: "CONSTRUCTION" }, schedule: {}, shipment: { construction_workers: ["본시공자"] },
                parties: { customer: { name: "시험손님", phone: "010-0000-0000" }, orderer: { name: "라홈" } },
                site: { address_full: "서울 어딘가 1" },
                items: [{ product_name: "시험장", spec: "3000", spec_width: "3000", price: 100000 }],
                ...change,
            },
        },
        /** 다른 직원이 주문을 고친다. */
        edit(write) { write(server.order.structured_data); server.version += 1; },
        customer: () => server.order.structured_data.parties.customer.name,
        read: () => ({ success: true, mutation_version: server.version, ...copy(server.order) }),
        /** 초안에 적기 · 안내할 초안 묻기 · 버리기. */
        answerDraft(url, asked) {
            const { drafts } = server;
            if (!asked) return { draft: drafts.length ? { order_id: drafts[0].id, draft_token: drafts[0].token, has_content: true, updated_at_ms: drafts[0].at } : null };
            if (url.endsWith("/discard")) {
                server.drafts = drafts.filter((one) => one.id !== asked.order_id);
                return {};
            }
            if (server.promoted && asked.order_id === server.promoted) return { order_id: null };
            const draft = drafts.find((one) => one.id === asked.order_id || one.token === asked.draft_token)
                || { id: (server.lastDraftId += 1) };
            asked.structured_data.meta = { ...asked.structured_data.meta, draft: true };
            Object.assign(draft, { token: asked.draft_token, written: asked, at: now });
            server.drafts = [draft, ...drafts.filter((one) => one !== draft)];
            return { order_id: draft.id, mutation_version: 1 };
        },
        answer(url, { method = "GET", headers = {}, body } = {}) {
            if (url.endsWith("/as/register")) {
                const base = server.version;
                const asked = JSON.parse(body);
                server.calls.push("접수");
                server.edit((sd) => { sd.shipment = { ...sd.shipment, construction_workers: [], as_content: asked.as_content }; });
                server.order.shipping_scheduled_date = asked.shipping_scheduled_date || server.order.shipping_scheduled_date;
                return [200, { success: true, mutation_version: server.version, base_mutation_version: base, new_status: "AS_RECEIVED", construction_workers: [] }];
            }
            if (url.endsWith("/channel/push-manual")) {
                const base = server.version;
                const kind = JSON.parse(body).push_kind;
                server.calls.push("PUSH");
                server.edit((sd) => { sd[kind === "as" ? "channeltalk_push_as" : "channeltalk_push"] = { pushed: true, message_id: `m${base}` }; });
                return [200, { success: true, base_mutation_version: base, mutation_version: server.version }];
            }
            if (url.includes("/erp/draft")) return [200, { success: true, ...server.answerDraft(url, body && JSON.parse(body)) }];
            const draft = server.drafts.find((one) => url.endsWith(`/api/orders/${one.id}/structured`));
            if (draft) return [200, { success: true, mutation_version: 1, ...copy(draft.written) }];
            if (!url.endsWith(`/api/orders/${ORDER_ID}/structured`)) return [200, { success: true }];
            if (method === "GET") {
                server.calls.push("읽기");
                if (server.broken) throw new Error("연결이 끊겼다");
                return [200, server.read()];
            }
            server.calls.push(`저장 ${headers["If-Match"] ?? "번호 없음"}`);
            if (!("If-Match" in headers)) return [428, { success: false }];
            if (headers["If-Match"] !== String(server.version)) {
                return [409, { success: false, current: { mutation_version: server.version } }];
            }
            Object.assign(server.order, JSON.parse(body));
            server.version += 1;
            return [200, { success: true, mutation_version: server.version }];
        },
    };
    return server;
}

/**
 * 저장된 주문을 연다(`isNew` 면 새 주문 화면). `browser` 는 브라우저에 남는 저장소다.
 * `products` 가 거짓이면 계산기 제품 목록이 아직 안 와서 단가 묶음이 안 붙는다.
 */
async function openOrder({ server = makeServer(), browser = new Map(), products = true, isNew = false } = {}) {
    const elements = {};
    const reads = new Set();
    const element = (id, extra) => (elements[id] = fakeElement(id, extra));
    element("erp-order-config", { attributes: {
        "data-order-id": isNew ? "0" : String(ORDER_ID), "data-current-user-id": "3", "data-erp-order-enabled": "true",
        "data-use-direct-upload": "false", "data-erp-order-draft-mode": String(isNew) } });
    if (!isNew) element("erp-order-bootstrap", { textContent: JSON.stringify(server.read()) });
    element("erp-order-tab", { classList: { contains: () => true, add() {}, remove() {}, toggle() {} } });
    element("erp-restore-banner", { style: { display: "none" } });
    element("erp-orderer-select", { options: ["라홈", "하우드"].map((value) => ({ value })) });
    element("erp-construction-workers", { parentNode: fakeElement("workers-box") });
    const items = element("erp-items", {
        querySelectorAll: (selector) => (selector.includes(".erp-item-row") ? items.children
            : items.children.map((row) => row.querySelector(selector)).filter(Boolean)) });
    Object.defineProperty(items, "innerHTML", { get: () => "", set() { items.children = []; } });

    const handlers = {};
    const listen = (type, handler) => { (handlers[type] ||= []).push(handler); };
    const announce = (type) => (handlers[type] || []).forEach((handler) => handler({ type }));
    let timers = [];
    let lastTimer = 0;
    class Clock extends Date { constructor(...given) { given.length ? super(...given) : super(now); } static now() { return now; } }
    const storage = (map) => ({
        getItem: (key) => map.get(key) ?? null, setItem: (key, value) => map.set(key, String(value)), removeItem: (key) => map.delete(key) });
    const page = { asked: [], told: [], agree: true, elements, reads };
    const modal = { show() {}, hide() {} };
    const sandbox = {
        document: {
            readyState: "interactive", visibilityState: "visible", activeElement: null, cookie: "", referrer: "",
            getElementById: (id) => { reads.add(id); return elements[id] || element(id); },
            querySelector: (selector) => elements[selector] || null,
            querySelectorAll: (selector) => (selector === "#erp-items .erp-item-row" ? items.children : []),
            createElement: (tag) => fakeElement(tag), createTextNode: (text) => fakeElement("#text", { textContent: text }),
            addEventListener: listen, dispatchEvent: (event) => announce(event.type),
            body: fakeElement("body"), documentElement: fakeElement("html"),
        },
        location: { href: `http://foms.test/edit/${ORDER_ID}`, pathname: `/edit/${ORDER_ID}`, search: "", origin: "http://foms.test" },
        localStorage: storage(browser), sessionStorage: storage(new Map()), crypto: webcrypto,
        addEventListener: listen, matchMedia: () => ({ matches: false, addEventListener() {} }),
        requestAnimationFrame: (run) => sandbox.setTimeout(run, 0), setInterval: () => 1, clearInterval() {},
        setTimeout(run, wait = 0) { timers.push({ id: ++lastTimer, at: now + wait, run }); return lastTimer; },
        clearTimeout(id) { timers = timers.filter((one) => one.id !== id); },
        async fetch(url, options = {}) {
            if (server.meanwhile) await server.meanwhile(`${options.method || "GET"} ${url}`, options);
            const [status, body] = server.answer(url, options);
            return { status, ok: status < 400, json: async () => copy(body) };
        },
        confirm(text) { page.asked.push(text.split("\n")[0]); return page.agree; },
        alert(text) { page.told.push(text); },
        bootstrap: { Modal: Object.assign(function Modal() { return modal; }, { getInstance: () => modal, getOrCreateInstance: () => modal }) },
        console: { log() {}, info() {}, warn() {}, error(...words) { if (!server.broken) throw new Error(words.map(String).join(" ")); } },
        URLSearchParams, URL, Intl, FormData, Blob, Date: Clock, navigator: { userAgent: "node" },
        Event: class { constructor(type) { this.type = type; } }, CustomEvent: class { constructor(type, init) { Object.assign(this, init, { type }); } },
        MutationObserver: class { observe() {} disconnect() {} },
        ERP_SPEC_PICKER_ENABLED: true,
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);

    /** 시계를 `ms` 만큼 돌린다. 그 안에 울릴 것은 차례로 울린다. */
    async function tick(ms) {
        const end = now + ms;
        for (;;) {
            const due = timers.filter((one) => one.at <= end).sort((a, b) => a.at - b.at)[0];
            if (!due) break;
            sandbox.clearTimeout(due.id);
            now = Math.max(now, due.at);
            await due.run();
            await settle();
        }
        now = end;
        await settle();
    }
    const settle = async () => { for (let i = 0; i < 6; i += 1) await new Promise((resolve) => setImmediate(resolve)); };

    SCRIPTS.forEach((script) => {
        script.runInContext(sandbox);
        sandbox.erpNewItemRow = (item) => fakeItemRow(item, products); // 제품 줄을 HTML 로 그리는 일은 이 점검의 몫이 아니다
    });
    announce("DOMContentLoaded");
    await tick(1000);
    if (!isNew) assertEq(sandbox.__erpStructuredLoadSucceeded, true, "서버 값을 채웠다");

    /** 사람이 칸을 고친다(글자면 값, 참 · 거짓이면 체크). */
    async function edit(target, value) {
        const cell = typeof target === "string" ? sandbox.document.getElementById(target) : target;
        cell[typeof value === "boolean" ? "checked" : "value"] = value;
        await cell.fire("input");
        await cell.fire("change");
        await elements["erp-order"].fire("input");
    }
    return Object.assign(page, {
        sandbox, tick, edit,
        value: (id) => elements[id].value,
        item: (name) => items.children[0].querySelector(`"${name}"`),
        productsArrive() { items.children.forEach((row) => Object.assign(row.__erpPricing, { enabled: true, product_id: 1 })); },
        asks: () => elements["erp-restore-banner"].style.display !== "none",
        async resume() {
            elements["erp-restore-resume"].onclick();
            await settle();
        },
        discard: () => elements["erp-restore-discard"].onclick(),
        savesWith: () => sandbox.__erpLastMutationVersion,
        save: () => sandbox.erpSaveStructured({ redirect: false }),
        leave() {
            announce("beforeunload");
            sandbox.document.visibilityState = "hidden";
            announce("visibilitychange");
        },
        /** [AS 접수]를 열어 접수한다. `more` 는 접수 창에 더 넣을 칸이다(사진은 `files`). */
        async registerAs(more = {}) {
            sandbox.erpOpenAsReceiveModal(ORDER_ID, "CONSTRUCTION");
            elements["as-receive-content"].value = "문이 안 닫힘";
            Object.entries(more).forEach(([id, given]) => { elements[id][Array.isArray(given) ? "files" : "value"] = given; });
            await elements["as-receive-submit-btn"].fire("click");
        },
        /** PUSH 를 보낸다. 서버는 보낸 기록을 적고 번호를 올리는데, 화면은 보냈다는 표시만 한다. */
        push(key, kind) {
            server.edit((sd) => { sd[key] = { pushed: true, sent_at: "2026-12-24T01:00:00+00:00" }; });
            sandbox.erpMarkChannelPushSent(kind, "2026-12-24T01:00:01.000Z");
        },
    });
}

/** 고객 이름을 고치다 저장하지 않고 나간 브라우저. `old` 면 예전 화면이 남긴 작업본(형식 번호 · 버전 번호가 없다). */
async function browserWithUnsavedName({ old = false, products = true, server } = {}) {
    const browser = new Map();
    const page = await openOrder({ browser, products, server });
    await page.edit(NAME, "고치던이름");
    page.leave();
    assertEq(browser.size, 1, "고치다 나가면 작업본이 하나 남는다");
    if (old) {
        const [key, saved] = [...browser][0];
        const { format, base_version, ...before } = JSON.parse(saved);
        browser.set(key, JSON.stringify(before));
    }
    return browser;
}

module.exports = { NAME, assertEq, browserWithUnsavedName, fakeElement, makeServer, openOrder };
