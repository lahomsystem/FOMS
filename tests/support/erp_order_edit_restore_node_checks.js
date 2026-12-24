/**
 * 저장된 주문을 열어 보기만 하고 나가면, 다시 열 때 '저장하지 않은 작성 내용이 있습니다' 안내가 뜨지 않는다.
 *
 * 실제 파일 둘을 함께 돌린다: 품목에 단가 묶음을 붙이는 erp-spec-calc.js 와 작업본을 남기는 erp-order-autosave.js.
 * 단가 묶음은 폼을 읽을 때마다 시각이 새로 찍히고, 계산기 제품 목록이 늦게 오면 나중에 붙는다.
 * 둘 다 사람이 고친 것이 아니다. 사람이 고친 것은 하나도 놓치지 않는지도 함께 본다.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const read = (name) => fs.readFileSync(path.join(__dirname, "..", "..", "static", "js", "orders", name), "utf8");
const SPEC_CALC = read("erp-spec-calc.js");
const AUTOSAVE = read("erp-order-autosave.js");
const SAVED_ORDER = { customer: "시험손님", product_name: "시험장", spec_width: "3000", option_detail: "", price: "100000" };

function assertEq(actual, expected, label) {
    if (actual !== expected) {
        throw new Error(`${label}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
    }
}

/**
 * 저장된 주문을 연다. `browser` 는 브라우저에 남는 저장소, `server` 는 지금 서버에 있는 주문 내용과 버전 번호다.
 * `products` 가 거짓이면 계산기 제품 목록이 아직 안 와서 단가 묶음이 붙지 않는다.
 */
function openOrder({ browser, server = {}, version = 5, products = true }) {
    const fields = { ...SAVED_ORDER, ...server };
    const onWindow = {};
    const cell = (name) => ({ get value() { return fields[name]; }, set value(next) { fields[name] = next; } });
    const plain = (extra) => ({ style: { display: "none" }, addEventListener() {}, textContent: "", ...extra });
    const elements = {
        "erp-order-config": plain({ getAttribute: (name) => (name === "data-current-user-id" ? "3" : "") }),
        "erp-order": plain(), "erp-orderer-select": { value: "라홈" }, "erp-customer-name": cell("customer"),
        "erp-restore-banner": plain(), "erp-restore-time": plain(), "erp-restore-resume": plain(), "erp-restore-discard": plain(),
    };
    const row = {
        __erpPricing: { enabled: products, product_id: products ? 1 : null, option_rows: [] },
        querySelector: (selector) => (selector.includes("spec_width") ? cell("spec_width") : selector.includes("price") ? cell("price") : null),
    };
    let reads = 0;
    class MovingClock extends Date {  // 폼을 읽을 때마다 시각이 다르다
        toISOString() { reads += 1; return new Date(1700000000000 + reads * 1000).toISOString(); }
    }
    const sandbox = {
        document: {
            readyState: "complete", visibilityState: "visible", addEventListener() {},
            getElementById: (id) => elements[id] || null, querySelector: () => null, querySelectorAll: () => [],
        },
        localStorage: {
            getItem: (key) => browser.get(key) ?? null, setItem: (key, value) => browser.set(key, String(value)),
            removeItem: (key) => browser.delete(key),
        },
        addEventListener: (type, handler) => { onWindow[type] = handler; },
        setTimeout: () => 1, clearTimeout() {}, console, Date: MovingClock,
        ORDER_ID: 7, ERP_ORDER_ENABLED: true, ERP_SPEC_PICKER_ENABLED: true, isErpOrderDraftMode: () => false,
        __erpStructuredLoadSucceeded: true, __erpLastMutationVersion: version,
        erpCollectStructured() {
            const { customer, ...item } = fields;
            sandbox.ErpSpecCalc.collectPricing(row, item);
            return { parties: { customer: { name: customer } }, items: [item] };
        },
    };
    sandbox.window = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(SPEC_CALC, sandbox, { filename: "erp-spec-calc.js" });
    vm.runInContext(AUTOSAVE, sandbox, { filename: "erp-order-autosave.js" });
    return {
        fields,
        productsArrive() { Object.assign(row.__erpPricing, { enabled: true, product_id: 1 }); },
        pricing: () => sandbox.erpCollectStructured().items[0].pricing,
        isDirty: () => sandbox.fomsErpAutosave.isDirty(),
        asks: () => elements["erp-restore-banner"].style.display !== "none",
        resume: () => elements["erp-restore-resume"].onclick(),
        savesWith: () => sandbox.__erpLastMutationVersion,
        leave: () => onWindow.beforeunload(),
    };
}

/** 고객 이름을 고치다 저장하지 않고 나간 브라우저. `old` 면 예전 화면이 남긴 작업본(형식 번호 · 버전 번호가 없다). */
function browserWithUnsavedName({ old = false, products = true } = {}) {
    const browser = new Map();
    const page = openOrder({ browser, products });
    page.fields.customer = "고치던이름";
    page.leave();
    assertEq(browser.size, 1, "고치다 나가면 작업본이 하나 남는다");
    if (old) {
        const [key, saved] = [...browser][0];
        const { format, base_version, ...before } = JSON.parse(saved);
        browser.set(key, JSON.stringify(before));
    }
    return browser;
}

function scenarioLookingLeavesNothing() {
    for (const late of [false, true]) {
        const label = late ? "제품 목록이 늦게 온 때" : "제때 온 때";
        const browser = new Map();
        const page = openOrder({ browser, products: !late });
        page.productsArrive();
        assertEq(page.pricing().computed_at === page.pricing().computed_at, false, "단가 묶음의 시각은 읽을 때마다 다르다");
        page.leave();
        assertEq(browser.size, 0, `열어 보기만 하고 나가면 작업본이 없다 · ${label}`);
        assertEq(openOrder({ browser, server: { customer: "다른직원이고친이름" } }).asks(), false, `다시 열어도 안내가 없다 · ${label}`);
    }
}

function scenarioEveryEditIsCaught() {
    const edits = { customer: "고친이름", product_name: "다른장", spec_width: "3100", option_detail: "조명", price: "120000" };
    for (const [field, value] of Object.entries(edits)) {
        const browser = new Map();
        const page = openOrder({ browser });
        page.fields[field] = value;
        page.leave();
        assertEq(openOrder({ browser }).asks(), true, `${field} 을 고치다 나갔으면 다시 열 때 묻는다`);
    }
}

/** 탭 왕복 · PUSH 가 묻는 '바뀜'. 단가 묶음이 붙은 주문은 늘 참이라, 폼을 다시 그리지 않고 PUSH 앞에서 먼저 저장한다. */
function scenarioOtherScreensStillSeeLahomOrdersAsChanged() {
    assertEq(openOrder({ browser: new Map() }).isDirty(), true, "단가 묶음이 붙은 주문은 열어 보기만 해도 '바뀜'이다");
    const plain = openOrder({ browser: new Map(), products: false });
    assertEq(plain.isDirty(), false, "단가 묶음이 없는 주문은 열어 보기만 하면 '바뀜'이 아니다");
    plain.fields.customer = "고친이름";
    assertEq(plain.isDirty(), true, "단가 묶음이 없는 주문은 고치면 '바뀜'이다");
}

function scenarioResumeSavesWithTheVersionItWasWrittenOn() {
    const page = openOrder({ browser: browserWithUnsavedName(), server: { price: "90000" }, version: 8 });
    assertEq(page.asks(), true, "고치던 내용이 있으면 묻는다");
    assertEq(page.savesWith(), 8, "이어쓰기 전에는 지금 버전으로 저장한다");
    page.resume();
    assertEq(page.fields.customer, "고치던이름", "이어쓰면 고치던 이름이 돌아온다");
    assertEq(page.savesWith(), 5, "이어쓴 뒤에는 고칠 때 본 버전으로 저장한다 — 그사이 누가 고쳤으면 서버가 알아챈다");
    assertEq(page.asks(), false, "이어쓰면 안내가 닫힌다");
}

function scenarioOldLeftovers() {
    const doubtful = browserWithUnsavedName({ old: true });
    assertEq(openOrder({ browser: doubtful }).asks(), false, "예전 화면이 단가 묶음과 함께 남긴 작업본은 묻지 않는다");
    assertEq(doubtful.size, 0, "묻지 않은 작업본은 지운다");

    const plain = openOrder({ browser: browserWithUnsavedName({ old: true, products: false }), products: false, version: 8 });
    assertEq(plain.asks(), true, "단가 묶음이 없는 예전 작업본은 진짜 고친 것이라 묻는다");
    plain.resume();
    assertEq(plain.savesWith(), null, "버전을 모르는 작업본은 번호 없이 저장해 덮어쓸지 늘 묻게 한다");
}

function scenarioSameAsServerIsDropped() {
    const browser = browserWithUnsavedName();
    assertEq(openOrder({ browser, server: { customer: "고치던이름" } }).asks(), false, "서버 내용과 같아졌으면 묻지 않는다");
    assertEq(browser.size, 0, "서버 내용과 같은 작업본은 지운다");
}

scenarioLookingLeavesNothing();
scenarioEveryEditIsCaught();
scenarioOtherScreensStillSeeLahomOrdersAsChanged();
scenarioResumeSavesWithTheVersionItWasWrittenOn();
scenarioOldLeftovers();
scenarioSameAsServerIsDropped();
console.log("ok");
