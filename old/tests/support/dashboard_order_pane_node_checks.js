/**
 * 대시보드 나눠 보기 — 목록에서 주문을 누르면 옆 칸(iframe)에 주문 화면이 열리고, 저장하면 바깥 창이 새로 열린다.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { NAME, assertEq, fakeElement, openOrder } = require("./erp_order_page_sandbox.js");

const SOURCE = fs.readFileSync(path.join(__dirname, "../../static/js/foms/split-shell.js"), "utf8");
const DASHBOARD = "http://foms.test/erp/dashboard";

function classes(...names) {
    const set = new Set(names);
    return { add: (name) => set.add(name), remove: (name) => set.delete(name), contains: (name) => set.has(name) };
}

function openDashboard({ canOpen = true } = {}) {
    const card = (id) => fakeElement(id, { classList: classes(), attributes: { "data-order-id": id, "data-detail-href": canOpen ? `/edit/${id}?open=erp-order&pane=1` : "" } });
    const cards = [card("7"), card("8")];
    const line = fakeElement("line");
    const detail = fakeElement("detail", { classList: classes(), querySelector: (selector) => (selector.endsWith(" p") ? line : null) });
    const at = { href: "about:blank", search: "", pathname: "blank", replace(href) {
        const { search, pathname } = new URL(href, DASHBOARD);
        Object.assign(at, { href, search, pathname });
    } };
    const frame = fakeElement("frame", { contentWindow: { location: at } });
    const list = fakeElement("list", { querySelector: () => cards[0], querySelectorAll: () => cards });
    const parts = { "[data-foms-master-list]": list, "[data-foms-split-detail]": detail, "[data-foms-split-frame]": frame };
    const root = fakeElement("root", { offsetParent: {}, querySelector: (selector) => parts[selector] });
    const window = { location: { href: DASHBOARD, search: "", replace(href) { this.href = href; } }, history: { replaceState: (_s, _t, href) => { window.location.href = href; } } };
    const click = (one, keys = {}) => {
        const event = { target: { closest: () => one }, stopped: false, preventDefault() { this.stopped = true; }, ...keys };
        list.onClick(event);
        return event.stopped;
    };
    list.addEventListener = (_type, handler) => { list.onClick = handler; };
    cards.forEach((one) => { one.click = () => click(one); });
    vm.runInNewContext(SOURCE, { window, document: { readyState: "complete", querySelector: () => root }, URL, URLSearchParams });
    return { cards, detail, frame, line, window, click };
}

async function scenarioPane() {
    const page = openDashboard();
    const inFrame = () => page.frame.contentWindow.location.href;
    assertEq(inFrame(), "/edit/7?open=erp-order&pane=1", "들어오면 첫 주문을 연다");
    await page.frame.fire("load");
    assertEq(page.detail.classList.contains("is-loaded"), true, "다 열리면 보여 준다");
    page.click(page.cards[1]);
    assertEq([inFrame(), page.window.location.href], ["/edit/8?open=erp-order&pane=1", `${DASHBOARD}?order=8`], "고른 주문을 열고 주소에 적는다");
    assertEq(page.detail.classList.contains("is-loaded"), false, "열리는 동안은 주문 요약을 보여 준다");
    assertEq([page.click(page.cards[0], { ctrlKey: true }), inFrame()], [false, "/edit/8?open=erp-order&pane=1"], "Ctrl 을 누르고 누르면 브라우저가 새 탭에 연다");
    await page.frame.fire("load");
    page.frame.contentWindow.location.replace("http://foms.test/wdcalculator?order_id=8");
    await page.frame.fire("load");
    assertEq(page.window.location.href, "http://foms.test/wdcalculator?order_id=8", "칸 안에서 다른 화면으로 가면 창 전체가 간다");
}

/** 주문 화면을 못 여는 사람 · 그사이 지워진 주문 — 목록은 그대로 쓸 수 있어야 한다. 로그인이 풀렸으면 창 전체가 간다. */
async function scenarioCannotOpen() {
    const page = openDashboard({ canOpen: false });
    assertEq([page.click(page.cards[1]), page.frame.contentWindow.location.href], [true, "about:blank"], "권한이 없으면 칸도 창도 안 움직인다");
    assertEq(page.line.textContent, "주문 화면을 열 권한이 없어 요약만 보여 줍니다.", "까닭을 알린다");

    const gone = openDashboard();
    gone.frame.contentWindow.location.replace("http://foms.test/");
    await gone.frame.fire("load");
    assertEq(gone.window.location.href, `${DASHBOARD}?order=7`, "주문이 안 열리고 되돌려져도 창은 그대로다");
    gone.frame.contentWindow.location.replace("http://foms.test/login?next=x");
    await gone.frame.fire("load");
    assertEq(gone.window.location.href, "http://foms.test/login?next=x", "로그인이 풀렸으면 창 전체가 로그인 화면으로 간다");
}

async function scenarioSave() {
    const page = await openOrder();
    const { sandbox } = page;
    const own = sandbox.location.href;
    sandbox.parent = { location: { href: "" } };
    sandbox.document.body.classList = classes("foms-edit-pane");
    sandbox.document.referrer = `${DASHBOARD}?order=7`;
    await page.edit(NAME, "고친이름");
    await sandbox.erpSaveStructured({ redirect: true });
    assertEq([sandbox.parent.location.href, sandbox.location.href], [`${DASHBOARD}?order=7&focus_order=7`, own], "저장하면 칸이 아니라 바깥 창이 목록으로 돌아간다");
}

(async () => {
    await scenarioPane();
    await scenarioCannotOpen();
    await scenarioSave();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
