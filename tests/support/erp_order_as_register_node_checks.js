/**
 * 주문 화면을 열어 둔 채 [AS 접수]를 해도 그사이 다른 직원이 고친 내용이 옛 내용으로 되돌아가지 않는다.
 *
 * 고치던 것이 없는 화면은 접수한 뒤 저장하지 않고 최신 내용을 다시 읽는다. 고치던 것이 있으면 이어서 저장하되, 그사이 다른
 * 직원이 고쳤으면 덮어쓸지 묻는다. 접수 단추를 진짜로 눌러 본다(erp_order_page_sandbox.js).
 */
const { NAME, assertEq, browserWithUnsavedName, fakeElement, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

const CONFLICT = "다른 사용자가 이 주문을 먼저 수정했습니다.";
const colleagueEdits = (server) => server.edit((sd) => { sd.parties.customer.name = "다른직원이고친이름"; });

async function scenarioThisScreenEditedNothing() {
    const [server, browser] = [makeServer(), new Map()];
    const page = await openOrder({ browser, server });
    colleagueEdits(server);
    await page.registerAs();
    assertEq(server.calls, ["접수", "읽기"], "고치던 것이 없으면 화면 내용을 저장하지 않고 최신 내용을 읽는다");
    assertEq([server.customer(), page.value(NAME), page.asked], ["다른직원이고친이름", "다른직원이고친이름", []], "다른 직원이 고친 이름이 서버에도 화면에도 남는다");
    assertEq([page.value("erp-construction-workers"), page.elements["erp-workflow-stage"].dataset.erpAsActive], ["", "1"], "화면은 접수한 모습이다 — 시공 담당자가 비고, 단계 칸은 AS 로 보인다");
    page.leave();
    assertEq(browser.size, 0, "접수만 하고 나가면 작업본이 남지 않는다");
    await page.edit("erp-notes", "접수 뒤에 쓴 비고");
    await page.save();
    assertEq([page.asked, server.order.notes, server.customer()], [[], "접수 뒤에 쓴 비고", "다른직원이고친이름"], "이어서 고쳐 저장해도 묻지 않는다");
    await page.registerAs();
    assertEq(server.calls.slice(-2), ["접수", "읽기"], "저장하고 나면 고치던 것이 없다");
}

async function scenarioOnlyThisScreenEdited() {
    const server = makeServer();
    const page = await openOrder({ server });
    await page.edit("erp-notes", "접수하며 쓴 비고");
    await page.registerAs();
    assertEq(server.calls, ["접수", "저장 6"], "고치던 것이 있으면 접수가 올린 번호로 이어서 저장한다");
    assertEq([page.asked, server.order.notes], [[], "접수하며 쓴 비고"], "그사이 고친 사람이 없으면 묻지 않는다");
}

async function scenarioBothEdited() {
    const start = async (agree) => {
        const [server, browser] = [makeServer(), new Map()];
        const page = await openOrder({ browser, server });
        await page.edit("erp-notes", "고치던 비고");
        colleagueEdits(server);
        page.agree = agree;
        await page.registerAs();
        assertEq(page.asked, [CONFLICT], "둘 다 고쳤으면 덮어쓸지 묻는다");
        return { server, page, browser };
    };
    const kept = await start(false);
    assertEq([kept.server.customer(), kept.page.value("erp-notes")], ["다른직원이고친이름", "고치던 비고"], "취소하면 서버도 화면도 그대로다");
    assertEq(kept.page.told, ["AS 접수는 됐습니다. 고치던 내용은 아직 저장하지 않았고 화면에 그대로 있습니다."], "접수는 됐고 저장은 안 했다고 알린다");
    await kept.page.edit("erp-phone-note", "썼다가");
    await kept.page.tick(1000);
    await kept.page.edit("erp-phone-note", "");
    kept.page.leave();
    assertEq((await openOrder(kept)).asks(), true, "저장하지 않은 비고는 다른 칸을 썼다 지우고 나가도 작업본으로 남는다");
    const overwritten = await start(true);
    assertEq([overwritten.server.customer(), overwritten.server.order.notes], ["시험손님", "고치던 비고"], "덮어쓰기를 고르면 이 화면 내용으로 저장한다");
}

/** 사진을 올리거나 최신 내용을 읽는 동안에도 글을 쓸 수 있다. 그 글이 사라지거나, 그 글과 함께 옛 내용이 저장되면 안 된다. */
async function scenarioTypingWhileWaiting() {
    const register = async (during, someoneElse) => {
        const [server, browser] = [makeServer(), new Map()];
        const page = await openOrder({ browser, server });
        if (someoneElse) colleagueEdits(server);
        server.meanwhile = async (request) => {
            if (!request.startsWith(during)) return;
            server.meanwhile = null;
            await page.edit("erp-notes", "기다리며 쓴 비고");
        };
        page.agree = false;
        await page.registerAs({ "as-receive-files": [new Blob(["사진"])] });
        assertEq(page.value("erp-notes"), "기다리며 쓴 비고", `기다리며 쓴 글이 화면에 남는다 · ${during}`);
        return { server, page, browser };
    };
    const uploading = await register("POST /api/orders/7/attachments", false);
    assertEq([uploading.page.asked, uploading.server.order.notes], [[], "기다리며 쓴 비고"], "사진이 올라가는 동안 쓴 글은 함께 저장한다");

    const clashed = await register("POST /api/orders/7/attachments", true);
    assertEq([clashed.page.asked, clashed.server.customer()], [[CONFLICT], "다른직원이고친이름"], "그 글을 저장할 때도 다른 직원이 고쳤으면 묻는다");
    clashed.page.leave();
    assertEq((await openOrder(clashed)).asks(), true, "저장하지 않고 나가면 작업본으로 남는다");

    for (const someoneElse of [false, true]) {
        const reading = await register("GET /api/orders/7/structured", someoneElse);
        assertEq(reading.server.calls, ["접수", "읽기"], "읽는 동안 글을 쓰기 시작했으면 화면을 새로 채우지 않는다");
        await reading.page.save();
        assertEq(reading.page.asked, someoneElse ? [CONFLICT] : [], "그 화면을 저장할 때는 다른 직원이 고쳤을 때만 묻는다");
    }
}

async function scenarioLatestCannotBeRead() {
    const server = makeServer();
    const page = await openOrder({ server });
    colleagueEdits(server);
    server.broken = true;
    await page.registerAs();
    assertEq([page.asked, page.told, server.customer()], [[], ["AS 접수 완료"], "다른직원이고친이름"], "최신 내용을 못 읽어도 접수는 끝났고, 옛 내용을 저장하지 않는다");
    server.broken = false;
    page.agree = false;
    await page.edit("erp-notes", "그 뒤에 쓴 비고");
    await page.save();
    assertEq([page.asked, server.customer()], [[CONFLICT], "다른직원이고친이름"], "옛 내용이 남은 화면을 저장하면 덮어쓸지 묻는다");
}

async function scenarioWithoutAutosave() {
    const server = makeServer();
    const page = await openOrder({ server });
    page.sandbox.fomsErpAutosave = null;  // 자동 저장 스크립트를 못 받은 화면
    colleagueEdits(server);
    page.agree = false;
    await page.registerAs();
    assertEq([page.asked, server.customer()], [[CONFLICT], "다른직원이고친이름"], "고치던 것이 있는지 모르면 덮어쓸지 묻는다");
}

/** 접수가 바꾼 것(시공 담당자 · 상차일)은 화면도 따라 바꾼다. 안 바꾸면 이어지는 저장이 옛 값을 다시 써 넣는다. */
async function scenarioWhatRegisteringChangedStays() {
    const server = makeServer();
    Object.assign(server.order, { is_regional: true, construction_type: "협력사 시공", shipping_scheduled_date: "2026-12-20" });
    const page = await openOrder({ server });
    await page.edit("erp-notes", "접수하며 쓴 비고");
    await page.registerAs({ "as-receive-shipping-date": "2026-12-27" });
    assertEq([page.asked, server.order.notes], [[], "접수하며 쓴 비고"], "쓰던 비고를 이어서 저장했다");
    const { shipment } = server.order.structured_data;
    assertEq([shipment.construction_workers, shipment.as_content, server.order.shipping_scheduled_date], [[], "문이 안 닫힘", "2026-12-27"], "비운 시공 담당자 · 접수 내용 · 새 상차일이 그대로 남는다");
}

/** PUSH 는 주문 번호를 올리지만 다른 직원이 고친 것이 아니다. */
async function scenarioRegisteringAgainAfterPush() {
    const server = makeServer();
    const page = await openOrder({ server });
    await page.registerAs();
    page.push("channeltalk_push_as", "as");
    await page.registerAs();
    assertEq([page.asked, server.calls], [[], ["접수", "읽기", "접수", "읽기"]], "접수하고 PUSH 를 보낸 뒤 접수 내용을 고쳐도 묻지 않는다");
}

/** 접수는 시공 담당자 칸을 비운다. 그것을 '사람이 고쳤다'고 여기면, 답하지 않은 안내의 작업본이 지워진다. */
async function scenarioWaitingWorkSurvivesAsRegister() {
    const server = makeServer();
    const browser = await browserWithUnsavedName({ server });
    const registering = await openOrder({ browser, server });
    await registering.registerAs();
    registering.leave();
    const again = await openOrder({ browser, server });
    assertEq(again.asks(), true, "안내를 둔 채 접수만 하고 나가도 작업본이 남는다");
    await again.resume();
    again.agree = false;
    await again.save();
    assertEq(again.asked, [CONFLICT], "접수가 주문을 바꿨으니, 이어쓴 것을 저장할 때는 덮어쓸지 묻는다");
}

/** 끝난 AS 를 다시 접수하면 열린 AS 다. 화면을 그릴 때 적힌 '완료'가 남으면 새로 고칠 때까지 'AS 완료'로 보인다. */
async function scenarioRegisteringAfterCompletedAs() {
    for (const typed of [false, true]) {
        const page = await openOrder();
        const stage = page.elements["erp-workflow-stage"];
        Object.assign(stage.dataset, { erpAsActive: "1", erpAsLabel: "완료" });
        const badge = page.elements["[data-erp-as-status].badge, .erp-mobile-stage-row__as"] = fakeElement("badge", { textContent: "AS: 완료" });
        if (typed) await page.edit("erp-notes", "접수하며 쓴 비고");
        await page.registerAs();
        assertEq([stage.dataset.erpAsLabel, stage.title.split(" · ")[0], badge.textContent], ["접수", "AS 접수 중", "AS: 접수"], "단계 칸과 배지가 새 접수로 보인다");
    }
}

/** 저장이 서버를 다녀오는 동안 쓴 글은 그 저장에 실리지 않았다. '저장된 것'으로 여기면 접수 뒤에 화면에서도 지워진다. */
async function scenarioTypingWhileSaving() {
    const [server, browser] = [makeServer(), new Map()];
    const page = await openOrder({ browser, server });
    await page.edit("erp-notes", "먼저 쓴 비고");
    server.meanwhile = async (request) => {
        if (!request.startsWith("PUT ")) return;
        server.meanwhile = null;
        await page.edit("erp-phone-note", "저장하는 동안 쓴 글");
    };
    await page.save();
    assertEq((server.order.structured_data.notes || {}).phone_note || "", "", "저장하는 동안 쓴 글은 그 저장에 실리지 않았다");
    page.leave();
    const again = await openOrder({ browser, server });
    assertEq(again.asks(), true, "그대로 나가도 작업본으로 남는다");
    await again.resume();
    await again.save();
    assertEq([again.asked, server.order.structured_data.notes.phone_note], [[], "저장하는 동안 쓴 글"], "이어쓰고 저장하면 묻지 않고 들어간다");
    await page.registerAs();
    assertEq(page.value("erp-phone-note"), "저장하는 동안 쓴 글", "나가지 않고 접수해도 화면에서 지워지지 않는다");
}

(async () => {
    await scenarioThisScreenEditedNothing();
    await scenarioTypingWhileSaving();
    await scenarioOnlyThisScreenEdited();
    await scenarioBothEdited();
    await scenarioTypingWhileWaiting();
    await scenarioLatestCannotBeRead();
    await scenarioWithoutAutosave();
    await scenarioWhatRegisteringChangedStays();
    await scenarioRegisteringAgainAfterPush();
    await scenarioWaitingWorkSurvivesAsRegister();
    await scenarioRegisteringAfterCompletedAs();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
