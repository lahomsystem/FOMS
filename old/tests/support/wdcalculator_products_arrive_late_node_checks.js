/**
 * 계산기를 열자마자 [불러오기]와 [수정]을 이어 누르면 제품 칸이 비던 것(2026-12-25).
 *
 * 제품 목록이 오기 전에는 고를 제품이 없어 칸이 빈다. 고르려던 제품을 적어 두었다가 목록이 오면 고르고, 사람이 고른 것처럼 알려(change)
 * 칸 위의 제품 이름도 바뀌고 다시 셈하는지 진짜 스크립트(primary-form.js)로 본다. 선택 칸은 브라우저처럼 목록에 있는 값만 받는다.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const PRODUCTS = [{ id: 3, name: "시험 붙박이장" }, { id: 4, name: "시험 신발장" }];
const read = (name) => fs.readFileSync(path.join(__dirname, "..", "..", "static", "js", "wdcalculator", name), "utf8");

function assertEq(actual, expected, label) {
    const [got, want] = [JSON.stringify(actual), JSON.stringify(expected)];
    if (got !== want) throw new Error(`${label}: expected ${want}, got ${got}`);
}

function productSelect(html, changed) {
    let options = html;
    let value = "";
    const has = (wanted) => options.includes(`<option value="${wanted}">`);
    return {
        dataset: {},
        get value() { return value; },
        set value(wanted) { value = has(wanted) ? wanted : ""; },
        set innerHTML(next) { options = next; value = ""; },
        classList: { contains: () => false },
        closest: () => ({}),
        dispatchEvent(event) { changed(event.type, this); },
    };
}

/** 제품 칸만 진짜처럼 움직이는 계산기. `products` 는 지금까지 온 제품 목록이다. */
function openCalculator(products) {
    const page = { products, counted: [], told: [] };
    let rows = [];
    const heard = {};
    const container = {
        set innerHTML(html) {
            rows = html.split('base-component-row"').slice(1).map((part) => {
                const select = productSelect(part, (type, target) => {
                    page.told.push(target.value);
                    heard[type]({ target });
                });
                return { dataset: { mode: /^ data-mode="(\w+)"/.exec(part)[1] }, select,
                    querySelector: (selector) => (selector === ".base-product-select" ? select : null), querySelectorAll: () => [] };
            });
        },
        querySelectorAll: () => rows,
        addEventListener(type, listener) { heard[type] = listener; },
    };
    const document = {
        readyState: "loading", addEventListener() {}, getElementById: (id) => (id === "baseComponentsContainer" ? container : null),
        querySelector: () => null, querySelectorAll: () => rows.map((row) => row.select),
        createElement: () => ({ textContent: "", get innerHTML() { return this.textContent; } }), // 글자 바꾸기(escapeHtml)에만 쓴다
    };
    const sandbox = { document, console, Event, addEventListener() {}, setTimeout() {} };
    sandbox.window = sandbox;
    vm.createContext(sandbox);
    ["shared.js", "spec-width-eval.js", "primary-form.js"].forEach((name) => vm.runInContext(read(name), sandbox, { filename: name }));
    const ui = sandbox.WdCalculatorBaseComponentsUI;
    page.chosen = () => ui.readBaseComponentsFromUI().map((one) => one.productId);
    ui.configure({ documentRef: document, getProducts: () => page.products, getCalculateEstimate: () => () => page.counted.push(page.chosen()) });
    ui.initBaseComponentsLiveInteractions();
    return Object.assign(page, {
        edit: (components) => ui.ensureBaseComponentsUI(components),
        shown: () => rows.map((row) => row.select.value),
        pick(index, value) { rows[index].select.value = value; },
        arrive(list) { page.products = list; ui.updateBaseProductSelectOptions(); },
    });
}

const quote = [{ mode: "select", productId: 3, widthMm: 3000 }, { mode: "select", productId: 4, widthMm: 900 }, { mode: "select" }];

{
    const page = openCalculator([]);
    page.edit(quote);
    assertEq(page.chosen(), [3, 4, null], "목록이 오기 전에 [견적 수정 적용]을 눌러도 제품을 잃지 않는다");
    page.arrive(PRODUCTS);
    assertEq(page.shown(), ["3", "4", ""], "목록이 오면 제품 칸이 채워진다");
    assertEq(page.told, ["3", "4"], "채운 칸만, 채운 뒤에 알린다(칸 위의 제품 이름이 이 알림으로 바뀐다)");
    assertEq(page.counted.pop(), [3, 4, null], "채운 뒤 다시 셈한다");
    page.pick(0, "");
    page.pick(1, "3");
    page.arrive(PRODUCTS);
    assertEq(page.chosen(), [null, 3, null], "그 뒤에 사람이 비우거나 바꾼 것은 되살리지 않는다");
}
{
    const page = openCalculator([]);
    page.edit([{ mode: "select", productId: 99 }]);
    page.arrive(PRODUCTS);
    assertEq(page.chosen(), [null], "목록에 없는 제품은 전처럼 빈칸으로 둔다");
}
{
    const page = openCalculator(PRODUCTS);
    page.edit([{ mode: "select", productId: 99 }, quote[0]]);
    assertEq(page.chosen(), [null, 3], "목록이 먼저 왔으면 전과 같다");
    page.arrive(PRODUCTS);
    assertEq([page.told, page.counted], [[], []], "기다린 칸이 없으면 알리지도 다시 셈하지도 않는다");
}

/** 수정 중인 견적 카드. 카드에 적힌 금액이 [견적 저장]에 그대로 실린다. */
function openCard(components) {
    const page = { products: [], cards: [{ id: "e1", basePrice: 780000 }], shown: 0 };
    let arrived = () => {};
    const document = { readyState: "complete", addEventListener() {}, getElementById: () => null };
    const sandbox = { document, console, setTimeout: (run) => run(), clearTimeout() {} };
    sandbox.window = sandbox;
    sandbox.WdCalculatorProductsState = { getProducts: () => page.products, onProductsChange: (listener) => { arrived = listener; } };
    sandbox.WdCalculatorEditingEstimateId = { getEditingEstimateId: () => "e1" };
    sandbox.WdCalculatorEstimatesState = { getEstimates: () => page.cards };
    sandbox.WdCalculatorAddEstimate = { updateExistingEstimate: (list, index, next) => { list[index] = { id: "e1", basePrice: next.basePrice }; } };
    sandbox.WdCalculatorRenderEstimatesList = { refreshEstimateCard: () => { page.shown += 1; } };
    vm.createContext(sandbox);
    ["pricing-core.js", "multi-add-picker.js"].forEach((name) => vm.runInContext(read(name), sandbox, { filename: name }));
    const current = sandbox.WdCalculatorCurrentEstimateOrchestration;
    current.configure({ documentRef: document, getProducts: () => page.products, readBaseComponentsFromUI: () => components,
        resolveCurrentEstimateMath: sandbox.WdCalculatorCalculationResolvers.resolveCurrentEstimateMath });
    return Object.assign(page, { current, arrive(list) { page.products = list; arrived(list); } });
}

const PRICED = [{ id: 3, name: "시험 붙박이장", pricing_type: "30cm", price_30cm: 30000, price_1cm: 1000 }];
const fee = { name: "시험 추가금", amount: 480000 };

{
    const page = openCard([{ mode: "select", productId: 3, widthMm: 3000, widthInput: "3000", additionalFees: [fee] }]);
    assertEq([page.current.isWaitingForProducts(), page.current.collectCurrentEstimate()], [true, null], "목록이 오기 전에는 추가금만 셈한 견적을 내주지 않는다");
    page.arrive(PRICED);
    assertEq([page.current.isWaitingForProducts(), page.cards, page.shown], [false, [{ id: "e1", basePrice: 780000 }], 1], "목록이 오면 카드를 제품 값까지 셈해 맞춘다");
}
{
    const page = openCard([{ mode: "direct", productId: null, widthMm: 0, additionalFees: [fee] }]);
    assertEq([page.current.isWaitingForProducts(), page.current.collectCurrentEstimate().basePrice], [false, 480000], "직접 적은 견적은 목록을 기다리지 않는다");
}
console.log("ok");
