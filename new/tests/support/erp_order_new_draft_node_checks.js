/**
 * 새 주문 화면의 '저장하지 않은 작성 내용이 있습니다' 안내 — 답하지 않고 다른 손님 주문을 써도 먼저 쓰던 글이 남는다.
 * 서버가 초안을 나누어 두는 규칙은 test_erp_waiting_drafts.py 가 본다.
 */
const { NAME, assertEq, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

async function scenarioNewOrderNoticeStaysToo() {
    const browser = new Map();
    const page = await openOrder({ browser, isNew: true });
    await page.edit(NAME, "쓰던새손님");
    page.leave();
    const ignored = await openOrder({ browser, isNew: true });
    assertEq(ignored.asks(), true, "새 주문도 쓰다 나가면 다시 열 때 묻는다");
    ignored.leave();
    assertEq((await openOrder({ browser, isNew: true })).asks(), true, "새 주문도 답하지 않고 나가면 작업본이 남는다");

    const emptied = new Map();
    const undone = await openOrder({ browser: emptied, isNew: true });
    await undone.edit(NAME, "썼다가");
    await undone.tick(1000);
    await undone.edit(NAME, "");
    undone.leave();
    assertEq(emptied.size, 0, "쓴 것을 도로 지우면 작업본도 지운다");

    const other = await openOrder({ browser });
    await other.edit("erp-notes", "다른 주문의 비고");
    await other.save();
    other.leave();
    assertEq((await openOrder({ browser, isNew: true })).asks(), true, "다른 주문을 저장해도 쓰던 새 주문은 남는다");
    const draft = await openOrder({ browser, isNew: true });
    await draft.resume();
    draft.sandbox.ORDER_ID = 7;  // 서버가 초안에 번호를 주었다
    await draft.edit(NAME, "쓰던새손님");
    draft.leave();
    await (await openOrder({ browser })).save();
    assertEq(browser.size, 0, "그 초안을 주문 화면에서 저장했으면 작업본도 지운다");
}

/** 새 주문: 안내를 둔 채 다른 손님 주문을 써도 먼저 쓰던 글이 남는다. 서버가 받은 때와 못 받은 때(브라우저에만 남은 때) 모두. */
async function scenarioAnotherNewOrderKeepsTheFirst() {
    for (const offline of [false, true]) {
        const label = offline ? "서버가 못 받은 때" : "서버가 받은 때";
        const server = makeServer();
        if (offline) server.answerDraft = () => ({ success: false });
        const browser = new Map();
        const open = () => openOrder({ browser, server, isNew: true });
        const write = async (name) => {
            const page = await open();
            await page.edit(NAME, name);
            await page.tick(10000);
            page.leave();
            await page.tick(0);
            return page;
        };
        await write("먼저쓰던손님");
        assertEq((await write("다른손님")).asks(), true, `먼저 쓰던 것이 있다고 묻는다 · ${label}`);

        const page = await open();
        await page.resume();
        assertEq(page.value(NAME), "다른손님", `나중에 쓴 것부터 묻는다 · ${label}`);
        const again = await open();
        again.discard();
        await again.tick(0);
        assertEq(again.asks(), true, `버리면 먼저 쓰던 것도 묻는다 · ${label}`);
        await again.edit(NAME, "셋째손님");
        await again.resume();
        assertEq(again.value(NAME), "먼저쓰던손님", `먼저 쓰던 글이 돌아온다 · ${label}`);
        await again.edit("erp-notes", "이어서 씀");
        await again.tick(10000);
        again.leave();
        await again.tick(0);

        const left = await open();
        await left.resume();
        assertEq([left.value(NAME), left.value("erp-notes")], ["먼저쓰던손님", "이어서 씀"], `이어쓴 글은 제자리에 적힌다 · ${label}`);
        const last = await open();
        last.discard();
        await last.tick(0);
        assertEq(last.asks(), true, `이어쓰기를 누를 때 쓰고 있던 것도 남는다 · ${label}`);
        await last.resume();
        assertEq(last.value(NAME), "셋째손님", `그때 쓰던 글이다 · ${label}`);
    }
}

/** 쓰다 만 초안 하나를 서버에 두고, 그 안내를 둔 채 다른 손님을 쓰는 화면. */
async function twoOrders() {
    const server = makeServer();
    const browser = new Map();
    const open = () => openOrder({ browser, server, isNew: true });
    const first = await open();
    await first.edit(NAME, "먼저쓰던손님");
    await first.tick(10000);
    first.leave();
    await first.tick(0);
    const page = await open();
    await page.edit(NAME, "다른손님");
    await page.tick(10000);
    return { server, page, open, names: () => server.drafts.map((one) => one.written.structured_data.parties.customer.name).sort() };
}

/** 이어쓰기가 초안을 불러오는 동안 · 못 불러왔을 때, 화면에 남은 다른 손님 글이 그 초안에 적히지 않는다. */
async function scenarioResumeNeverOverwrites() {
    const slow = await twoOrders();
    slow.server.meanwhile = async (what) => {
        if (!/^GET .*\/structured$/.test(what)) return;
        await slow.page.elements["erp-order"].fire("blur"); // 누른 단추가 숨으며 칸을 떠난다
        slow.page.leave();
    };
    await slow.page.resume();
    assertEq([slow.names(), slow.page.value(NAME)], [["다른손님", "먼저쓰던손님"], "먼저쓰던손님"], "불러오는 동안 적지 않는다");

    const { server, page, names } = await twoOrders();
    const answer = server.answer;
    server.answer = (url, options = {}) => (/\/structured$/.test(url) ? [500, { success: false, message: "오류" }] : answer(url, options));
    await page.resume();
    assertEq([page.asks(), page.value(NAME)], [true, "다른손님"], "못 불러오면 다시 묻고 쓰던 글을 둔다");
    server.answer = answer;
    await page.edit("erp-notes", "더 쓴 비고");
    await page.tick(10000);
    assertEq(names(), ["다른손님", "먼저쓰던손님"], "못 불러온 뒤에 더 써도 쓰던 초안에 적힌다");
    await page.resume();
    assertEq(page.value(NAME), "먼저쓰던손님", "다시 누르면 불러온다");
}

/** 연결이 끊긴 동안 그 초안에 더 쓴 글도 돌아오고, 초안은 하나로 남는다. 초안을 묻는 데 실패했을 때도 하나다. */
async function scenarioOfflineTextComesBack() {
    for (const askFails of [false, true]) {
        const server = makeServer();
        const browser = new Map();
        const open = () => openOrder({ browser, server, isNew: true });
        const page = await open();
        await page.edit(NAME, "먼저쓰던손님");
        await page.tick(10000);
        const answer = server.answerDraft;
        server.answerDraft = () => ({ success: false });
        await page.edit("erp-notes", "끊긴 동안 쓴 비고");
        await page.tick(60000);
        page.leave();
        await page.tick(0);
        server.answerDraft = askFails ? (url, asked) => (asked ? answer(url, asked) : { success: false }) : answer;
        (await open()).leave(); // 답하지 않고 나가도 남는다
        const back = await open();
        assertEq(back.asks(), true, `묻는다 · ${askFails}`);
        await back.resume();
        assertEq([back.value(NAME), back.value("erp-notes")], ["먼저쓰던손님", "끊긴 동안 쓴 비고"], `끊긴 동안 쓴 글까지 돌아온다 · ${askFails}`);
        await back.tick(10000);
        assertEq(server.drafts.map((one) => one.written.notes), ["끊긴 동안 쓴 비고"], `같은 초안에 이어 적는다 · ${askFails}`);
    }
}

/** 저장은 됐는데 답이 끊겨 브라우저에 글이 남았다. 이어써도 저장된 주문에 적지 않는다 — 그사이 다른 직원이 고쳤을 수 있다. */
async function scenarioSavedOrderIsNotOverwritten() {
    const { server, page, open } = await twoOrders();
    const [saved] = server.drafts;
    page.leave();
    Object.assign(server, { drafts: [], promoted: saved.id });
    const back = await open();
    assertEq(back.asks(), true, "브라우저에 남은 글이 있다고 묻는다");
    await back.resume();
    await back.edit("erp-notes", "이어서 씀");
    await back.tick(10000);
    assertEq([back.value(NAME), back.sandbox.ORDER_ID === saved.id, server.drafts.length], ["다른손님", false, 1], "저장된 주문이 아니라 새 초안에 적는다");
}

/** 끊긴 동안 쓴 글을 얹기 전에 화면을 떠나도 그 글이 남는다. */
async function scenarioLeaveWhileLoadingAttachments() {
    const { server, page, open } = await twoOrders();
    const answer = server.answerDraft;
    server.answerDraft = () => ({ success: false });
    await page.edit("erp-notes", "끊긴 동안 쓴 비고");
    await page.tick(60000);
    page.leave();
    await page.tick(0);
    server.answerDraft = answer;
    const back = await open();
    server.meanwhile = (what) => { // 첨부 목록을 기다리다 나간다 — 답은 끝내 안 온다
        if (!what.includes("/attachments")) return null;
        back.leave();
        return new Promise(() => {});
    };
    await back.resume();
    server.meanwhile = null;
    const again = await open();
    await again.resume();
    assertEq([again.value(NAME), again.value("erp-notes")], ["다른손님", "끊긴 동안 쓴 비고"], "끊긴 동안 쓴 글이 남는다");
}

(async () => {
    await scenarioNewOrderNoticeStaysToo();
    await scenarioAnotherNewOrderKeepsTheFirst();
    await scenarioResumeNeverOverwrites();
    await scenarioOfflineTextComesBack();
    await scenarioSavedOrderIsNotOverwritten();
    await scenarioLeaveWhileLoadingAttachments();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
