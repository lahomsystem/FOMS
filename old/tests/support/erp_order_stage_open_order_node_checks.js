/**
 * 저장된 주문을 열면 '본공정 단계'는 서버 단계 그대로다 — 스크립트가 늦게 와도.
 *
 * 주문 화면 스크립트(erp-order-shared.js)를 통째로 돌린다. 화면을 열 때 단계 칸에 손대는 곳은 둘이다.
 *   ① 서버 값 채우기(화면을 한 번 그린 뒤)  ② 발주사에 맞추기(화면이 다 열렸다는 신호 때)
 * 스크립트가 빨리 끝나면 ② → ①, 늦으면 ① → ② 로 돈다. 두 차례 모두에서 같은 답이 나와야 한다.
 * '발주사가 라홈이 아니면 실측'은 새 주문을 쓸 때의 기본값이라, 그 규칙이 그대로 남는지도 함께 본다.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const FILE = path.join(__dirname, "..", "..", "static", "js", "orders", "erp-order-shared.js");
const SOURCE = fs.readFileSync(FILE, "utf8");

function assertEq(actual, expected, label) {
    if (actual !== expected) {
        throw new Error(`${label}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    }
}

/** 어떤 칸이든 받아 주는 가짜 요소. 값 · 체크 · 이벤트만 진짜처럼 움직인다. */
function fakeElement(id, extra) {
    const listeners = {};
    return Object.assign({
        id, value: "", checked: false, textContent: "", innerHTML: "", style: {}, dataset: {}, attributes: {}, children: [], options: [],
        selectedIndex: -1,
        classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
        getAttribute(name) { return this.attributes[name] ?? null; },
        setAttribute(name, value) { this.attributes[name] = String(value); },
        removeAttribute(name) { delete this.attributes[name]; },
        appendChild(child) { this.children.push(child); return child; },
        insertBefore(child) { this.children.push(child); return child; },
        querySelector: () => null, querySelectorAll: () => [], closest: () => null, contains: () => false, remove() {}, focus() {},
        addEventListener(type, handler) { (listeners[type] ||= []).push(handler); },
        fire(type) { (listeners[type] || []).forEach((handler) => handler.call(this, { target: this, type })); },
    }, extra);
}

/**
 * 주문 화면을 연다. `late` 면 서버 값을 채운 뒤에 '다 열림' 신호가 온다.
 * `isNew` 는 주문 추가 화면(저장된 주문이 없다), `draft` 는 쓰다 만 초안을 수정 화면에서 연 것이다.
 */
async function openOrder({ stage, orderer, late = false, isNew = false, draft = false }) {
    const elements = {};
    const element = (id, extra) => (elements[id] = fakeElement(id, extra));
    element("erp-order-config", { attributes: {
        "data-order-id": isNew ? "0" : "7", "data-erp-order-enabled": "true",
        "data-use-direct-upload": "false", "data-erp-order-draft-mode": String(isNew) } });
    element("erp-workflow-stage", {
        value: isNew ? "RECEIVED" : "", querySelector: (selector) => (selector.includes("MEASURE") ? {} : null) });
    element("erp-orderer-select", { value: isNew ? orderer : "라홈", options: ["라홈", "하우드"].map((value) => ({ value })) });
    element("erp-order-tab", { classList: { contains: () => true, add() {}, remove() {}, toggle() {} } });
    if (!isNew) {
        element("erp-order-bootstrap", { textContent: JSON.stringify({ success: true, mutation_version: 1, structured_data: {
            workflow: { stage }, parties: { orderer: { name: orderer } }, items: [], meta: { draft } } }) });
    }
    element("erp-items", { children: [{}] });
    const painted = [];
    const opened = [];
    const matched = [];
    const sandbox = {
        document: {
            readyState: "interactive",
            getElementById: (id) => elements[id] || element(id),
            querySelector: () => null, querySelectorAll: () => [], createElement: (tag) => fakeElement(tag),
            addEventListener: (type, handler) => { if (type === "DOMContentLoaded") opened.push(handler); },
            dispatchEvent() {}, body: fakeElement("body"), documentElement: fakeElement("html"),
        },
        requestAnimationFrame: (callback) => painted.push(callback),
        fetch: () => new Promise(() => {}),
        bootstrap: { Modal: function Modal() { return { show() {}, hide() {} }; } },
        localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
        sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
        location: { href: "http://foms.test/edit/1", pathname: "/edit/1", search: "", origin: "http://foms.test" },
        console: { log() {}, info() {}, warn() {}, error(...words) { throw new Error(words.map(String).join(" ")); } },
        addEventListener() {}, setInterval: () => 1, clearInterval() {}, setTimeout: () => 1, clearTimeout() {},
        matchMedia: () => ({ matches: false, addEventListener() {} }), confirm: () => true, alert() {},
        URLSearchParams, URL, Event: class {}, CustomEvent: class {}, MutationObserver: class { observe() {} }, Intl,
        ErpSpecCalc: { refreshForOrderer: () => matched.push(elements["erp-orderer-select"].value) },
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(SOURCE, sandbox, { filename: FILE });
    sandbox.erpNewItemRow = () => fakeElement("item-row");  // 제품 줄 그리기는 이 시험의 일이 아니다

    const settle = async () => { for (let i = 0; i < 4; i += 1) await new Promise((resolve) => setImmediate(resolve)); };
    const fillFromServer = async () => { while (painted.length) { painted.shift()(); await settle(); } };
    const allOpened = () => opened.forEach((handler) => handler());
    if (late) { await fillFromServer(); allOpened(); } else { allOpened(); await fillFromServer(); }
    if (!isNew) assertEq(sandbox.__erpStructuredLoadSucceeded, true, "서버 값을 채웠다");
    return {
        matched,
        stage: () => elements["erp-workflow-stage"].value,
        pickOrderer(name) {
            elements["erp-orderer-select"].value = name;
            elements["erp-orderer-select"].fire("change");
        },
    };
}

const when = (late) => (late ? "스크립트가 늦게 온 때" : "제때 온 때");

async function scenarioSavedOrderKeepsServerStage() {
    for (const late of [false, true]) {
        for (const stage of ["RECEIVED", "MEASURE", "CONSTRUCTION", "COMPLETED"]) {
            for (const orderer of ["라홈", "하우드"]) {
                const page = await openOrder({ stage, orderer, late });
                assertEq(page.stage(), stage, `저장된 주문 · ${orderer} · ${when(late)}`);
            }
        }
    }
}

async function scenarioSpecCalcStillMatchesOrderer() {
    const page = await openOrder({ stage: "CONSTRUCTION", orderer: "하우드", late: true });
    assertEq(page.matched.join(), "하우드", "늦게 온 때도 규격 셈은 발주사에 맞춘다");
}

async function scenarioPickingOrdererOnSavedOrder() {
    for (const late of [false, true]) {
        const building = await openOrder({ stage: "CONSTRUCTION", orderer: "라홈", late });
        building.pickOrderer("하우드");
        assertEq(building.stage(), "CONSTRUCTION", `시공 주문의 발주사를 바꾼 때 · ${when(late)}`);
        assertEq(building.matched.at(-1), "하우드", "바꾼 발주사로 규격 셈을 맞춘다");

        const received = await openOrder({ stage: "RECEIVED", orderer: "라홈", late });
        received.pickOrderer("하우드");
        assertEq(received.stage(), "MEASURE", `주문접수 주문의 발주사를 바꾼 때 · ${when(late)}`);
    }
}

async function scenarioNewOrderKeepsTheDefault() {
    assertEq((await openOrder({ orderer: "하우드", isNew: true })).stage(), "MEASURE", "새 주문 · 하우드");
    const page = await openOrder({ orderer: "라홈", isNew: true });
    assertEq(page.stage(), "RECEIVED", "새 주문 · 라홈");
    page.pickOrderer("하우드");
    assertEq(page.stage(), "MEASURE", "새 주문에서 하우드로 바꾼 때");
}

async function scenarioDraftOpenedForEditing() {
    const page = await openOrder({ stage: "DRAWING", orderer: "라홈", late: true, draft: true });
    assertEq(page.stage(), "DRAWING", "초안을 연 때");
    page.pickOrderer("하우드");
    assertEq(page.stage(), "MEASURE", "초안은 새 주문과 같은 규칙이다");
}

async function main() {
    await scenarioSavedOrderKeepsServerStage();
    await scenarioSpecCalcStillMatchesOrderer();
    await scenarioPickingOrdererOnSavedOrder();
    await scenarioNewOrderKeepsTheDefault();
    await scenarioDraftOpenedForEditing();
    process.stdout.write("erp_order_stage_open_order_node_checks: ok\n");
}

main().catch((error) => {
    console.error(error);
    process.exit(1);
});
