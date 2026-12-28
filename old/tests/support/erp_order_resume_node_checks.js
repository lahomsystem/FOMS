/**
 * [이어쓰기] — 쓰던 칸이 하나도 빠지지 않고 돌아오고, 그사이 서버에서 바뀐 것은 옛 값으로 되돌아가지 않는다.
 * 안내가 언제 뜨는지는 erp_order_edit_restore_node_checks.js 가 본다.
 */
const { NAME, assertEq, browserWithUnsavedName, fakeElement, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

/**
 * 자동 저장이 읽는 칸마다 사람이 넣을 값(위에서부터 차례로 넣는다). 칸이 늘면 여기에도 적는다 — 빠지면 아래 점검이 멈춘다.
 * 할인 합계(erp-discount-amount)는 할인 줄로, 제품 칸(erp-items)은 ITEM_EDITS 로 고친다.
 */
const EDITS = {
    "erp-regional-order": true, "erp-regional-construction-type": "협력사 시공", "erp-partner-load-date": "2026-12-27",
    "erp-manual-phone-input": true, "erp-customer-phone": "010-0000-0000 남편분", "erp-customer-name": "고친이름", "erp-phone-note": "연락처 메모",
    "erp-address": "서울 다른 곳 2", "erp-address-note": "주소 메모", "erp-manager": "시험담당", "erp-construction-workers": "시험기사",
    "erp-orderer-direct": true, "erp-orderer": "직접쓴발주사", "erp-workflow-stage": "DRAWING", "erp-notes": "비고",
    "erp-received-date": "2026-12-20", "erp-received-time": "14:30", "erp-happy-call": "부재",
    "erp-measurement-date": "2026-12-21", "erp-measurement-time-select": "__direct__", "erp-measurement-time": "두 시 이후", "erp-measurement-note": "실측 메모",
    "erp-construction-date": "2026-12-28, 2026-12-29", "erp-construction-time-select": "오전", "erp-construction-note": "시공 메모",
    "erp-urgent-flag": true, "erp-urgent-reason": "이사 날짜", "erp-factory2": true, "erp-self-measurement": true,
    "erp-deposit-amount": "200,000원", "erp-free-input-text": "추가비", "erp-free-input-amount": "15,000원", "erp-cash-receipt": "010-0000-0000", "erp-balance-note": "잔금은 현장에서",
};
const ITEM_EDITS = { product_name: "다른장", option_detail: "조명", color: "흰색", handle: "없음", misc: "기타", internal: "안쪽", price: "120000", spec_width: "3100", spec_depth: "600", spec_height: "2300" };
const NOT_TYPED = ["erp-items", "erp-discount-amount", "erp-orderer-select", "erp-construction-time"];

async function scenarioResumeBringsBackEveryField() {
    const browser = new Map();
    const server = makeServer({ workflow: { stage: "MEASURE" }, channeltalk_push_drawing_room: { sent_at: "어제" } });
    const page = await openOrder({ browser, server });
    page.reads.clear();
    page.sandbox.fomsErpAutosave.isDirty();
    const unknown = [...page.reads].filter((id) => !(id in EDITS) && !NOT_TYPED.includes(id));
    assertEq(unknown, [], "자동 저장이 읽는 칸이 늘었으면 EDITS 에 넣는다");

    for (const [id, value] of Object.entries(EDITS)) await page.edit(id, value);
    for (const [name, value] of Object.entries(ITEM_EDITS)) await page.edit(page.item(name), value);
    await page.edit(page.item("no_drawing"), true);
    page.sandbox.erpSetDiscountItems([{ label: "현장할인", amount: 5000 }]);
    page.sandbox.__erpLastStructuredData.estimate_preview = { manual_rows: [{ product_name: "견적서에 손으로 쓴 줄" }] };
    page.sandbox.erpRecalcItemsTotal();
    const written = (from) => ({
        칸: Object.keys(EDITS).map((id) => [id, from.elements[id][typeof EDITS[id] === "boolean" ? "checked" : "value"]]),
        제품: Object.keys(ITEM_EDITS).map((name) => [name, String(from.item(name).value)]),
        도면없음: from.item("no_drawing").checked,
        할인: from.sandbox.erpGetDiscountItems(),
        견적서: from.sandbox.__erpLastStructuredData.estimate_preview,
        합계: from.elements["erp-items-total"].textContent,
    });
    const before = written(page);
    assertEq(before.칸, Object.entries(EDITS), "넣은 그대로 있다");
    await page.tick(10000);
    assertEq(server.calls, [], "고치는 동안 서버에는 아무것도 보내지 않는다");
    page.leave();

    server.edit((sd) => { sd.payment = { deposit_confirmed: true, balance_confirmed: true, balance_method: "카드" }; });  // 그사이 입금을 확인했다
    const again = await openOrder({ browser, server });
    await again.resume();
    assertEq(written(again), before, "이어쓰면 쓰던 칸이 하나도 빠짐없이 돌아온다");
    const screen = again.sandbox.erpCollectStructured();
    assertEq([screen.payment.deposit_confirmed, screen.payment.balance_method], [true, "카드"], "입금 확인은 작업본의 옛 값이 아니라 서버 값이다");
    assertEq(again.sandbox.__erpLastStructuredData.channeltalk_push_drawing_room, { sent_at: "어제" }, "도면방에 보낸 기록이 남아 있다");
    assertEq(browser.size, 1, "이어쓰자마자 브라우저가 꺼져도 작업본이 남아 있다");
    again.leave();
    const last = await openOrder({ browser, server });
    assertEq(last.asks(), true, "이어쓰고 저장하지 않은 채 나가면 다시 묻는다");
    last.discard();
    assertEq([last.asks(), browser.size], [false, 0], "같은 작업본을 두 번 묻지 않는다");
}

/** 이어쓴 뒤에도 서버가 정한 잠금과 단계는 서버 값이다. */
async function scenarioServerOwnedStateWins() {
    const server = makeServer({ workflow: { stage: "MEASURE" } });
    const browser = await browserWithUnsavedName({ server });
    server.edit((sd) => {
        sd.workflow.stage = "PRODUCTION";
        sd.drawing_status = "CONFIRMED";
        sd.shipment = { construction_workers: [], item_workers: { a: ["시험기사"] } };
    });
    const page = await openOrder({ browser, server });
    await page.resume();
    assertEq(page.value("erp-workflow-stage"), "PRODUCTION", "그사이 단계가 넘어갔으면 넘어간 단계를 보여 준다");
    assertEq([page.item("no_drawing").disabled, page.elements["erp-construction-workers"].readOnly], [true, true], "도면 없음 칸과 시공 담당자 칸을 서버 상태대로 잠근다");

    const producing = makeServer({ workflow: { stage: "PRODUCTION" } });
    const kept = await browserWithUnsavedName({ server: producing });
    producing.edit((sd) => { sd.workflow.stage = "CONFIRM"; });
    const pulledBack = await openOrder({ browser: kept, server: producing });
    await pulledBack.resume();
    assertEq(pulledBack.value("erp-workflow-stage"), "CONFIRM", "그사이 단계를 되돌렸으면 되돌린 단계를 보여 준다. 쓰던 사람이 올려 둔 것이 아니다");

    const [measuring, moved] = [makeServer({ workflow: { stage: "MEASURE" } }), new Map()];
    const first = await openOrder({ browser: moved, server: measuring });
    await first.edit("erp-workflow-stage", "DRAWING");
    first.leave();
    const next = await openOrder({ browser: moved, server: measuring });
    await next.resume();
    await next.edit("erp-workflow-stage", "CONFIRM");
    assertEq(next.value("erp-workflow-stage"), "MEASURE", "이어쓴 단계에서 또 한 칸 올리면, 저장된 단계에서 두 칸이라 막는다");
}

async function scenarioClearedFieldsStayCleared() {
    const browser = new Map();
    const server = makeServer({ schedule: { construction: { date: "2026-12-30", time: "오전" }, measurement: { date: "2026-12-20" } }, shipment: { construction_time: "오전" } });
    const page = await openOrder({ browser, server });
    await page.edit("erp-construction-date", "");
    await page.edit("erp-construction-time-select", "");
    await page.edit("erp-measurement-date", "날짜 협의");
    page.leave();
    const again = await openOrder({ browser, server });
    const [built, measured] = [again.elements["erp-construction-date"], again.elements["erp-measurement-date"]];
    const calendar = (input) => ({ selectedDates: [input.value], setDate(dates) { this.selectedDates = dates; }, clear() { this.selectedDates = []; input.value = ""; } });
    again.sandbox._erpConstructionDatePicker = calendar(built);
    again.sandbox._erpMeasurementDatePicker = calendar(measured);
    await again.resume();
    assertEq([built.value, again.value("erp-construction-time-select"), again.sandbox._erpConstructionDatePicker.selectedDates], ["", "", []], "지운 시공일 · 시간은 이어써도 비어 있고 달력도 비어 있다");
    assertEq([measured.value, again.sandbox._erpMeasurementDatePicker.selectedDates], ["날짜 협의", []], "날짜 대신 쓴 글은 달력을 비워도 남는다");
}

/** 모든 칸이 찬 주문에서 한 칸만 고쳐도 '고친 것'이다. 견줄 때 빼는 칸을 잘못 정하면 그 칸에 쓰던 글이 사라진다. */
async function scenarioEveryEditIsCaught() {
    const server = makeServer({ workflow: { stage: "MEASURE" } });
    const filled = await openOrder({ server });
    for (const [id, value] of Object.entries(EDITS)) await filled.edit(id, value);
    await filled.save();
    const other = (value) => {
        if (typeof value === "boolean") return !value;
        if (value === "DRAWING") return "CONFIRM";
        if (value.startsWith("010-")) return "02-0000-0000";
        return value.endsWith("원") ? `1${value}` : `${value}ㄱ`;
    };
    const edits = Object.entries(EDITS).filter(([id]) => id !== "erp-manual-phone-input")  // 번호 모양을 맞출지 고르는 칸이라 저장하지 않는다
        .map(([id, value]) => [id, (page) => page.edit(id, other(value))]);
    Object.entries(ITEM_EDITS).forEach(([name, value]) => edits.push([`제품 ${name}`, (page) => page.edit(page.item(name), value)]));
    edits.push(["도면 없음", (page) => page.edit(page.item("no_drawing"), true)]);
    edits.push(["할인 줄", (page) => page.sandbox.erpSetDiscountItems([{ label: "현장할인", amount: 5000 }])]);
    edits.push(["견적서 손줄", (page) => { page.sandbox.__erpLastStructuredData.estimate_preview = { manual_rows: [{ product_name: "손으로 쓴 줄" }] }; }]);
    for (const [label, act] of edits) {
        const page = await openOrder({ server });
        const unsaved = page.sandbox.fomsErpAutosave.hasUnsavedEdits;
        assertEq(unsaved(), false, "열어 보기만 했다");
        await act(page);
        assertEq(unsaved(), true, `고친 것으로 본다 · ${label}`);
    }
    const draft = await openOrder({ server: makeServer({ meta: { draft: true } }) });
    draft.sandbox.erpToggleLocalPaymentState("deposit", true);
    assertEq(draft.sandbox.fomsErpAutosave.hasUnsavedEdits(), true, "초안의 입금 확인은 [저장]해야 남으니 고친 것이다");
}

async function scenarioResumeSavesWithTheVersionItWasWrittenOn() {
    const server = makeServer();
    const browser = await browserWithUnsavedName({ server });
    server.edit((sd) => { sd.parties.customer.name = "다른직원이고친이름"; });
    const page = await openOrder({ browser, server });
    assertEq([page.asks(), page.savesWith()], [true, 6], "고치던 내용이 있으면 묻는다. 이어쓰기 전에는 지금 버전으로 저장한다");
    await page.resume();
    assertEq([page.value(NAME), page.asks()], ["고치던이름", false], "이어쓰면 고치던 이름이 돌아오고 안내가 닫힌다");
    page.agree = false;
    await page.save();
    assertEq([page.asked, server.customer()], [["다른 사용자가 이 주문을 먼저 수정했습니다."], "다른직원이고친이름"], "그사이 다른 직원이 고쳤으면 덮어쓸지 묻는다");
}

async function scenarioNewOrderComesBackWithItsPaymentChecks() {
    const browser = new Map();
    const page = await openOrder({ browser, isNew: true });
    await page.edit(NAME, "쓰던새손님");
    page.sandbox.erpToggleLocalPaymentState("deposit", true);
    page.leave();
    const again = await openOrder({ browser, isNew: true });
    const [deposit, balance] = ["deposit", "balance"].map((type) => (
        again.elements[`.erp-payment-confirm-btn[data-payment-type="${type}"]`] = fakeElement(type, { querySelector: () => fakeElement("icon") })));
    again.sandbox.erpToggleLocalPaymentState("balance", true);  // 이어쓰기 전에 누른 것
    await again.resume();
    const { payment } = again.sandbox.erpCollectStructured();
    assertEq([again.value(NAME), payment.deposit_confirmed, payment.balance_confirmed], ["쓰던새손님", true, false], "새 주문도 이어쓰고, 입금 확인도 쓰던 그대로 저장된다");
    assertEq([deposit.dataset.confirmed, balance.dataset.confirmed], ["1", "0"], "입금 확인 단추도 쓰던 그대로다");
}

(async () => {
    await scenarioResumeBringsBackEveryField();
    await scenarioServerOwnedStateWins();
    await scenarioClearedFieldsStayCleared();
    await scenarioEveryEditIsCaught();
    await scenarioResumeSavesWithTheVersionItWasWrittenOn();
    await scenarioNewOrderComesBackWithItsPaymentChecks();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
