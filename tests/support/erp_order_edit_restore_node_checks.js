/**
 * '저장하지 않은 작성 내용이 있습니다' 안내 — 뜰 때만 뜨고, 답하기 전에는 지워지지 않는다.
 * 이어쓰면 무엇이 돌아오는지는 erp_order_resume_node_checks.js, 새 주문은 erp_order_new_draft_node_checks.js 가 본다.
 */
const { NAME, assertEq, browserWithUnsavedName, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

async function scenarioLookingLeavesNothing() {
    for (const products of [true, false]) {
        const label = products ? "제품 목록이 제때 온 때" : "늦게 온 때";
        const browser = new Map();
        const server = makeServer();
        const page = await openOrder({ browser, server, products });
        page.productsArrive();
        await page.tick(5000);  // 단가 묶음에 찍히는 시각이 달라진다
        page.leave();
        assertEq(browser.size, 0, `열어 보기만 하고 나가면 작업본이 없다 · ${label}`);
        server.edit((sd) => { sd.parties.customer.name = "다른직원이고친이름"; });
        assertEq((await openOrder({ browser, server })).asks(), false, `다시 열어도 안내가 없다 · ${label}`);
    }
}

const PAID = { deposit_confirmed: true, deposit_confirmed_by: "시험직원", balance_confirmed: true, balance_method: "카드" };
/** 입금 확인을 누른다. 저장된 주문은 누르는 순간 서버에 저장되고, 화면 사본도 함께 바뀐다. */
function confirmPayment(page, server) {
    const screen = page.sandbox.__erpLastStructuredData;
    [server.order.structured_data, screen].forEach((sd) => { sd.payment = { ...sd.payment, ...PAID }; });
}

/** 화면 사본은 바뀌지만 사람이 이 폼에서 고친 것은 아닌 일들. */
async function scenarioTheseAreNotEdits() {
    const row = { id: "r1", after_index: 0, product_name: "손으로 쓴 줄", spec: "", color: "", quantity: "1", amount: "1000", affects_total: false };
    const doings = {
        "PUSH 를 보냈다": (page) => page.push("channeltalk_push", "measurement"),
        "입금을 확인했다": confirmPayment,
        "견적서 탭을 열어 보았다": (page) => { page.sandbox.__erpLastStructuredData.estimate_preview = { manual_rows: [] }; },
        "손으로 쓴 줄이 있는 견적서를 열어 보았다": (page) => { page.sandbox.__erpLastStructuredData.estimate_preview = { manual_rows: [row] }; },
    };
    for (const [label, act] of Object.entries(doings)) {
        // 서버를 다녀온 줄은 칸 차례가 다르다
        const saved = label.startsWith("손으로") ? { estimate_preview: { manual_rows: [Object.fromEntries(Object.entries(row).reverse())] } } : {};
        const [server, browser] = [makeServer(saved), new Map()];
        const page = await openOrder({ browser, server });
        act(page, server);
        page.leave();
        assertEq([browser.size, (await openOrder({ browser, server })).asks()], [0, false], `안내가 뜨지 않는다 · ${label}`);
    }
}

/** 탭 왕복 · PUSH 가 묻는 '바뀜'. 단가 묶음이 붙은 주문은 늘 참이라, 폼을 다시 그리지 않고 PUSH 앞에서 먼저 저장한다. */
async function scenarioOtherScreensStillSeeLahomOrdersAsChanged() {
    const isDirty = (page) => page.sandbox.fomsErpAutosave.isDirty();
    assertEq(isDirty(await openOrder()), true, "단가 묶음이 붙은 주문은 열어 보기만 해도 '바뀜'이다");
    const plain = await openOrder({ products: false });
    assertEq(isDirty(plain), false, "단가 묶음이 없는 주문은 열어 보기만 하면 '바뀜'이 아니다");
    await plain.edit(NAME, "고친이름");
    assertEq(isDirty(plain), true, "단가 묶음이 없는 주문은 고치면 '바뀜'이다");
    assertEq((await openOrder({ isNew: true })).sandbox.fomsErpAutosave.hasUnsavedEdits(), true, "견줄 기준이 없으면 고친 것이 있다고 본다");
}

async function scenarioIgnoredNoticeKeepsTheWork() {
    const browser = await browserWithUnsavedName();
    for (let i = 0; i < 2; i += 1) {
        const page = await openOrder({ browser });
        assertEq(page.asks(), true, "답하지 않은 안내는 다시 열 때마다 뜬다");
        await page.tick(5000);
        page.leave();
    }
    const other = await openOrder({ browser });
    await other.edit("erp-notes", "새로 쓴 비고");
    other.leave();
    const both = await openOrder({ browser });
    both.discard();
    assertEq([both.asks(), both.asked.length], [true, 1], "안내를 둔 채 새로 쓴 것을 버리면, 그 전에 쓰던 것을 다시 묻는다");
    await both.resume();
    assertEq([both.value(NAME), both.value("erp-notes")], ["고치던이름", ""], "그 전에 쓰던 내용이 그대로 있다");

    const undone = await openOrder({ browser });
    await undone.edit("erp-notes", "썼다가");
    await undone.tick(1000);
    await undone.edit("erp-notes", "");
    undone.leave();
    const last = await openOrder({ browser });
    assertEq(last.asks(), true, "새로 쓴 것을 도로 지워도 그 전에 쓰던 것은 남는다");
    last.discard();
    last.leave();
    assertEq([last.asks(), browser.size], [false, 0], "버리면 남는 것이 없다");

    for (const note of ["하나", "둘", "셋", "넷"]) {
        const page = await openOrder({ browser });
        await page.edit("erp-notes", note);
        page.leave();
    }
    const many = await openOrder({ browser });
    while (many.asks()) many.discard();
    assertEq(many.asked.length, 3, "답하지 않은 작업본은 새것부터 셋까지만 둔다");

    const full = await browserWithUnsavedName();
    full.set = () => { throw new Error("저장 공간이 찼다"); };
    (await openOrder({ browser: full })).leave();
    const crowded = await openOrder({ browser: full });
    assertEq(crowded.asks(), true, "저장 공간이 차서 자리를 못 옮겨도 작업본은 남는다");
    crowded.discard();
    assertEq([full.size, (await openOrder({ browser: full })).asks()], [0, false], "그래도 버리면 다시 묻지 않는다");
}

/** 안내를 둔 채 새로 쓰다가 [이어쓰기]를 눌러도, 새로 쓴 것이 덮이지 않고 다음에 다시 묻는다. */
async function scenarioResumeKeepsWhatWasJustTyped() {
    const browser = await browserWithUnsavedName();
    const page = await openOrder({ browser });
    await page.edit("erp-notes", "방금 쓴 비고");
    await page.resume();
    assertEq([page.value(NAME), page.value("erp-notes")], ["고치던이름", ""], "먼저 쓰던 것이 돌아온다");
    await page.edit("erp-phone-note", "이어서 씀");
    page.leave();
    const next = await openOrder({ browser });
    await next.resume();
    assertEq([next.value(NAME), next.value("erp-phone-note")], ["고치던이름", "이어서 씀"], "이어서 쓴 것이 먼저 나온다");
    next.leave();
    const last = await openOrder({ browser });
    last.discard();
    await last.resume();
    assertEq([last.value(NAME), last.value("erp-notes")], ["시험손님", "방금 쓴 비고"], "그때 새로 쓴 것도 그대로 있다");
}

async function scenarioSavingSettlesTheNotice() {
    const server = makeServer();
    const edited = await browserWithUnsavedName({ server });
    const page = await openOrder({ browser: edited, server });
    await page.edit("erp-notes", "새로 쓴 비고");
    await page.save();
    page.leave();
    const reopened = await openOrder({ browser: edited, server });
    assertEq(reopened.asks(), true, "안내를 둔 채 다른 것을 고쳐 저장해도, 먼저 쓰던 것은 남아 다시 묻는다");
    await reopened.resume();
    assertEq([reopened.value(NAME), reopened.value("erp-notes")], ["고치던이름", "새로 쓴 비고"], "이어쓰면 먼저 쓰던 것이 돌아오고, 그사이 저장한 것도 그대로 있다");
    await reopened.save();
    assertEq([reopened.asked, server.order.notes], [[], "새로 쓴 비고"], "남이 고친 것이 아니라 묻지 않고, 저장해도 지워지지 않는다");

    const both = makeServer();
    const twice = await browserWithUnsavedName({ server: both });
    const later = await openOrder({ browser: twice, server: both });
    await later.edit(NAME, "나중이름");
    await later.save();
    await later.resume();
    assertEq(later.value(NAME), "고치던이름", "같은 칸을 둘 다 고쳤으면 먼저 쓰던 것이 돌아온다");
    await later.save();
    assertEq(later.asked.length, 1, "저장한 것을 덮게 되므로 묻는다");

    server.edit((sd) => { sd.parties.customer.name = "시험손님"; });
    const untouched = await browserWithUnsavedName({ server });
    const pushed = await openOrder({ browser: untouched, server });
    confirmPayment(pushed, server);
    await pushed.save();  // PUSH 앞 저장처럼 고친 것 없이 저장만 된다
    pushed.leave();
    const again = await openOrder({ browser: untouched, server });
    assertEq(again.asks(), true, "고친 것 없이 저장만 됐으면 작업본이 남는다. 그 앞에 입금을 확인했어도 같다");
    await again.save();
    await again.resume();
    again.leave();
    assertEq(untouched.size, 1, "저장한 화면에서 이어쓰고 나가도 작업본이 남는다");
    await again.save();
    assertEq([again.asked, server.customer()], [[], "고치던이름"], "내 저장 때문에 번호가 오른 것은 남이 고친 것이 아니라 묻지 않는다");

    const busy = makeServer();
    const older = await browserWithUnsavedName({ server: busy });
    busy.edit((sd) => { sd.notes = { measurement_note: "다른 직원이 쓴 메모" }; });
    const resumed = await openOrder({ browser: older, server: busy });
    await resumed.save();
    await resumed.resume();
    await resumed.save();
    assertEq(resumed.asked.length, 1, "쓰던 뒤에 다른 직원이 고쳤으면, 그 화면을 한 번 저장했어도 이어쓴 것을 저장할 때 묻는다");
}

/** 같은 주문을 두 창에 띄워 두거나 한 창에서 다른 주문으로 갈아 끼워도, 서로의 작업본을 지우거나 섞지 않는다. */
async function scenarioOtherWindowsAreLeftAlone() {
    const server = makeServer();
    const browser = new Map();
    const idle = await openOrder({ browser, server });
    const writing = await openOrder({ browser, server });
    await writing.edit(NAME, "고치던이름");
    await writing.tick(1000);
    idle.leave();
    assertEq(browser.size, 1, "고치지 않은 창을 닫아도 다른 창이 쓰던 작업본은 남는다");

    const second = await openOrder({ browser, server });  // 안내를 띄우며 작업본을 기다리는 자리로 옮긴다
    await idle.edit("erp-notes", "이 창에서 쓴 비고");
    await idle.save();
    assertEq((await openOrder({ browser, server })).asks(), true, "다른 창에서 고쳐 저장해도, 그 창이 안내한 적 없는 작업본은 남는다");
    second.sandbox.ORDER_ID = 8;
    await second.save();
    assertEq([...browser.keys()].filter((key) => key.includes(":o8")), [], "다른 주문 자리에 이 주문의 작업본을 적지 않는다");
}

/** 쓰던 창을 둔 채 같은 주문을 다른 창에서 열면, 그 창이 안내하며 쓰던 것을 기다리는 자리로 옮긴다. 쓰던 창은 계속 쓴다. */
async function scenarioOpeningTheSameOrderWhileWriting() {
    const start = async () => {
        const [server, browser] = [makeServer(), new Map()];
        const writing = await openOrder({ browser, server });
        await writing.edit(NAME, "반쯤쓴이름");
        await writing.tick(1000);
        assertEq((await openOrder({ browser, server })).asks(), true, "쓰는 중에 다른 창에서 열면 거기서도 묻는다");
        await writing.edit(NAME, "다쓴이름");
        return { server, browser, writing };
    };
    const saved = await start();
    await saved.writing.save();
    saved.writing.leave();
    assertEq([(await openOrder(saved)).asks(), saved.browser.size], [false, 0], "마저 써서 저장했으면, 쓰다 만 것을 다시 묻지 않는다");

    const left = await start();
    left.writing.leave();
    const again = await openOrder(left);
    await again.resume();
    assertEq(again.value(NAME), "다쓴이름", "저장하지 않고 나갔으면 마지막에 쓴 것을 되살린다");
    again.leave();
    const last = await openOrder(left);
    last.discard();
    assertEq([last.asks(), left.browser.size], [false, 0], "같은 창이 쓰다 만 앞엣것은 따로 묻지 않는다");
}

async function scenarioOldLeftovers() {
    const doubtful = await browserWithUnsavedName({ old: true });
    assertEq((await openOrder({ browser: doubtful })).asks(), false, "예전 화면이 단가 묶음과 함께 남긴 작업본은 묻지 않는다");
    assertEq(doubtful.size, 0, "묻지 않은 작업본은 지운다");

    const plain = await openOrder({ browser: await browserWithUnsavedName({ old: true, products: false }), products: false });
    assertEq(plain.asks(), true, "단가 묶음이 없는 예전 작업본은 진짜 고친 것이라 묻는다");
    await plain.resume();
    assertEq(plain.savesWith(), null, "버전을 모르는 작업본은 번호 없이 저장해 덮어쓸지 늘 묻게 한다");
}

async function scenarioSameAsServerIsDropped() {
    const server = makeServer();
    const browser = await browserWithUnsavedName({ server });
    server.edit((sd) => { Object.assign(sd.parties.customer, { name: "고치던이름" }); sd.workflow.history = ["단계 기록"]; });
    assertEq((await openOrder({ browser, server })).asks(), false, "서버 내용과 같아졌으면 묻지 않는다. 단계에 딸린 기록은 이 폼에서 고치는 것이 아니다");
    assertEq(browser.size, 0, "서버 내용과 같은 작업본은 지운다");
}

(async () => {
    await scenarioLookingLeavesNothing();
    await scenarioTheseAreNotEdits();
    await scenarioOtherScreensStillSeeLahomOrdersAsChanged();
    await scenarioIgnoredNoticeKeepsTheWork();
    await scenarioResumeKeepsWhatWasJustTyped();
    await scenarioSavingSettlesTheNotice();
    await scenarioOtherWindowsAreLeftAlone();
    await scenarioOpeningTheSameOrderWhileWriting();
    await scenarioOldLeftovers();
    await scenarioSameAsServerIsDropped();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
