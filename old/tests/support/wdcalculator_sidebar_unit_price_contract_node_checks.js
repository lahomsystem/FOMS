/**
 * 계산기의 단가 줄은 제품 목록이 견적보다 늦게 와도 채워진다('저장된 견적' 목록 · '작성 중 견적' 카드).
 *
 * 제품과 견적은 서로 기다리지 않고 따로 받는다. 단가 셈(pricing-core) · 제품 받기(primary-form) ·
 * 목록 그리기(estimate-lifecycle)를 실제 파일 그대로 돌리고, 응답이 오는 차례만 바꿔 본다.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const repoRoot = path.join(__dirname, "..", "..");
const FILES = ["pricing-core.js", "primary-form.js", "estimate-lifecycle.js"];
const PRODUCTS_URL = "/api/wdcalculator/products";
const ESTIMATES_URL = "/api/wdcalculator/search-estimates";
const EMPTY_TEXT = "단가 정보 없음";
const HIDDEN_ON_PHONE = "saved-estimate-item--hidden-mobile";

const PRODUCTS = [
    { id: 1, name: "가짜 붙박이장", pricing_type: "30cm", price_30cm: 30000, price_1cm: 1000 },
    { id: 2, name: "가짜 하프장", pricing_type: "1m", price_1m: 200000 },
];
const select = (productId) => ({ mode: "select", productId, widthMm: 3000 });
const ESTIMATES = [
    { id: 11, customer_name: "시험손님1", estimate_data: { totalPrice: 300000, estimates: [
        { productName: "가짜 붙박이장", baseComponents: [select(1)] }] } },
    { id: 12, customer_name: "시험손님2", estimate_data: { totalPrice: 900000, estimates: [
        { productName: "가짜 붙박이장", baseComponents: [select(1)] },
        { productName: "가짜 하프장", baseComponents: [select(2)] }] } },
    { id: 13, customer_name: "시험손님3", estimate_data: { totalPrice: 50000, estimates: [
        { productName: "지운 제품", baseComponents: [select(99)] }] } },
];
const PRICE_1 = "30cm 30,000원 / 1cm 1,000원";
const PRICE_2 = "1m 200,000원";
const FILLED = [PRICE_1, `${PRICE_1} ${PRICE_2}`, EMPTY_TEXT];
const EMPTY = [EMPTY_TEXT, EMPTY_TEXT, EMPTY_TEXT];

function assertEq(actual, expected, label) {
    const [a, e] = [JSON.stringify(actual), JSON.stringify(expected)];
    if (a !== e) {
        throw new Error(`${label}: expected ${e}, got ${a}`);
    }
}

/** 이 화면이 쓰는 만큼만 흉내 낸 요소. 글자는 진짜처럼 자식 조각으로 든다. */
class FakeElement {
    constructor(tag) {
        this.tagName = String(tag).toUpperCase();
        this.childNodes = [];
        this.style = {};
        this.attributes = {};
        this.classes = new Set();
        this.html = "";
        this.classList = {
            add: (name) => this.classes.add(name),
            remove: (name) => this.classes.delete(name),
            contains: (name) => this.classes.has(name),
        };
    }
    get className() { return [...this.classes].join(" "); }
    set className(value) { this.classes = new Set(String(value).split(/\s+/).filter(Boolean)); }
    get firstChild() { return this.childNodes[0] || null; }
    get textContent() { return this.childNodes.map((node) => node.textContent).join(""); }
    set textContent(value) { this.childNodes = String(value) ? [{ textContent: String(value) }] : []; }
    get innerHTML() { return this.html; }
    set innerHTML(value) { this.childNodes = []; this.html = String(value); }
    appendChild(node) { this.childNodes.push(node); return node; }
    removeChild(node) { this.childNodes = this.childNodes.filter((child) => child !== node); return node; }
    setAttribute(name, value) { this.attributes[name] = String(value); }
    getAttribute(name) { return this.attributes[name]; }
    addEventListener() {}
    querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
    querySelectorAll(selector) {
        const found = [];
        const walk = (node) => (node.childNodes || []).forEach((child) => {
            if (child.classes && child.classes.has(selector.slice(1))) found.push(child);
            walk(child);
        });
        walk(this);
        return found;
    }
}

const settle = () => new Promise((resolve) => setImmediate(() => setImmediate(resolve)));

/** 화면 하나를 연다. 응답은 `answer(주소, 내용)` 을 부를 때 온다. */
function openCalculator({ switchedOn = true, phone = false } = {}) {
    const elements = {
        savedEstimatesList: new FakeElement("div"),
        savedEstimatesListContainer: new FakeElement("div"),
        savedEstimatesMoreWrap: new FakeElement("div"),
        productSelect: new FakeElement("select"),
    };
    const waiting = [];
    const asked = [];
    const errors = [];
    const sandbox = {
        document: {
            readyState: "complete",
            getElementById: (id) => elements[id] || null,
            createElement: (tag) => new FakeElement(tag),
            createTextNode: (text) => ({ textContent: String(text) }),
            querySelector: () => null,
            querySelectorAll: () => [],
            addEventListener() {},
        },
        localStorage: { getItem: () => (switchedOn ? null : "0"), setItem() {} },
        matchMedia: () => ({ matches: phone }),
        confirm: () => true,
        alert(message) { throw new Error(`알림 창이 떴다: ${message}`); },
        fetch(url) {
            asked.push(String(url).split("?")[0]);
            return new Promise((resolve) => waiting.push({ url: String(url), resolve }));
        },
        console: { log() {}, warn() {}, error: (...words) => errors.push(words.map(String).join(" ")) },
        setTimeout, clearTimeout, setInterval, clearInterval,
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    FILES.forEach((name) => {
        const file = path.join(repoRoot, "static", "js", "wdcalculator", name);
        vm.runInContext(fs.readFileSync(file, "utf8"), sandbox, { filename: file });
    });

    const state = sandbox.WdCalculatorProductsState;
    sandbox.WdCalculatorProductCatalogUI.configure({ getProducts: state.getProducts, setProducts: state.setProducts });
    const formatNumber = (value) => Number(value).toLocaleString("ko-KR");
    const sidebar = sandbox.initWdCalculatorSidebarEstimates({ loadEstimateToForm() {}, formatNumber });
    const list = elements.savedEstimatesList;
    return {
        asked,
        errors,
        elements,
        state,
        formatNumber,
        cards: sandbox.WdCalculatorRenderEstimatesList,
        loadProducts: () => { sandbox.WdCalculatorProductCatalogUI.loadProducts(); },
        loadEstimates: () => { sidebar.loadSidebarEstimates(""); },
        rows: () => list.querySelectorAll(".saved-estimate-row"),
        unitLines: () => list.querySelectorAll(".saved-estimate-unit-meta").map((row) => row.textContent),
        async answer(url, body) {
            const index = waiting.findIndex((request) => request.url.startsWith(url));
            if (index < 0) throw new Error(`기다리는 요청이 없다: ${url}`);
            const [request] = waiting.splice(index, 1);
            request.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
            await settle();
        },
    };
}

const productsCame = (page) => page.answer(PRODUCTS_URL, { success: true, products: PRODUCTS });
const estimatesCame = (page) => page.answer(ESTIMATES_URL, { success: true, estimates: ESTIMATES });

async function scenarioProductsFirst() {
    const page = openCalculator();
    page.loadProducts();
    page.loadEstimates();
    await productsCame(page);
    await estimatesCame(page);
    assertEq(page.unitLines(), FILLED, "제품이 먼저 온 때");
}

async function scenarioProductsLate() {
    const page = openCalculator();
    page.loadProducts();
    page.loadEstimates();
    await estimatesCame(page);
    assertEq(page.unitLines(), EMPTY, "제품이 오기 전");
    const before = page.rows();
    await productsCame(page);
    assertEq(page.unitLines(), FILLED, "제품이 늦게 온 때");
    assertEq(page.rows().every((row, i) => row === before[i]), true, "견적 줄은 다시 그리지 않는다");
    assertEq(page.asked, [PRODUCTS_URL, ESTIMATES_URL], "견적을 다시 받지 않는다");
    assertEq(page.errors, [], "오류 없음");
}

async function scenarioSearchAgainWhileProductsAreLate() {
    const page = openCalculator();
    page.loadProducts();
    page.loadEstimates();
    await estimatesCame(page);
    page.loadEstimates();
    await estimatesCame(page);
    await productsCame(page);
    assertEq(page.unitLines(), FILLED, "제품이 오기 전에 다시 찾은 때");
}

async function scenarioPhoneListStaysAsItWas() {
    const page = openCalculator({ phone: true });
    page.loadProducts();
    page.loadEstimates();
    await estimatesCame(page);
    const hidden = () => page.rows().map((row) => row.classList.contains(HIDDEN_ON_PHONE));
    assertEq(hidden(), [false, true, true], "휴대폰은 하나만 보인다");
    page.elements.savedEstimatesMoreWrap.onclick();
    await productsCame(page);
    assertEq(hidden(), [false, false, false], "펼쳐 둔 목록은 그대로다");
    assertEq(page.unitLines(), FILLED, "휴대폰에서 제품이 늦게 온 때");
}

async function scenarioSwitchedOffShowsNoUnitLine() {
    const page = openCalculator({ switchedOn: false });
    page.loadProducts();
    page.loadEstimates();
    await estimatesCame(page);
    await productsCame(page);
    assertEq(page.rows().length, 3, "견적 줄");
    assertEq(page.unitLines(), [], "단가 표시를 끄면 줄이 생기지 않는다");
}

async function scenarioProductsNeverCome() {
    const page = openCalculator();
    page.loadProducts();
    page.loadEstimates();
    await estimatesCame(page);
    await page.answer(PRODUCTS_URL, { success: false });
    assertEq(page.unitLines(), EMPTY, "제품을 못 받은 때");
}

/** 카드 그리기는 글로 된 HTML 을 통째로 넣으므로, 카드 틀 하나를 세워 두고 안쪽 글만 본다. */
async function scenarioCardUnitLine() {
    const page = openCalculator();
    const estimate = Object.assign({ id: 7, displayName: "가짜 붙박이장", widthMm: 3000, basePrice: 300000,
        additionalPrice: 0, totalPrice: 300000 }, { baseComponents: [select(1)] });
    const body = new FakeElement("div");
    const card = new FakeElement("div");
    card.setAttribute("data-estimate-id", "7");
    card.querySelector = (selector) => (selector === ".card-body" ? body : null);
    page.elements.estimatesListContainer = Object.assign(new FakeElement("div"), {
        querySelectorAll: (selector) => (selector === ".card[data-estimate-id]" ? [card] : []) });
    page.cards.configure({ getEstimates: () => [estimate], formatNumber: page.formatNumber, setTimeoutImpl: (run) => run() });
    page.loadProducts();
    page.cards.renderEstimatesList();
    page.cards.renderEstimatesList();
    assertEq(page.elements.estimatesListContainer.innerHTML.includes(EMPTY_TEXT), true, "제품이 오기 전 카드");
    await productsCame(page);
    assertEq(body.innerHTML.includes(PRICE_1), true, "제품이 늦게 온 카드");
    assertEq(body.innerHTML.includes(EMPTY_TEXT), false, "비었다는 글은 사라진다");
}

async function scenarioProductSelectSurvivesBrokenListener() {
    const page = openCalculator();
    page.state.onProductsChange(() => { throw new Error("받는 쪽이 넘어졌다"); });
    page.loadProducts();
    await productsCame(page);
    assertEq(page.elements.productSelect.childNodes.map((option) => option.textContent),
        PRODUCTS.map((product) => product.name), "제품 고르기 칸");
    assertEq(page.errors.length, 1, "넘어진 것은 콘솔에 남는다");
}

async function main() {
    await scenarioProductsFirst();
    await scenarioProductsLate();
    await scenarioSearchAgainWhileProductsAreLate();
    await scenarioPhoneListStaysAsItWas();
    await scenarioSwitchedOffShowsNoUnitLine();
    await scenarioProductsNeverCome();
    await scenarioCardUnitLine();
    await scenarioProductSelectSurvivesBrokenListener();
    process.stdout.write("wdcalculator_sidebar_unit_price_contract_node_checks: ok\n");
}

main().catch((error) => {
    console.error(error);
    process.exit(1);
});
