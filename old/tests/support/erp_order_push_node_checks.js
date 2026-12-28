/**
 * PUSH 를 보내거나 AS 도면에 답한 뒤 [저장]해도, 고친 다른 사람이 없으면 덮어쓸지 묻지 않는다.
 *
 * PUSH 는 보낸 기록을 적으면서 주문 번호를 올린다. 화면이 그 번호를 이어받지 않으면 옛 번호로 저장해 서버가 막는다.
 * PUSH 단추와 [저장]을 진짜로 눌러 본다(erp_order_page_sandbox.js).
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { NAME, assertEq, browserWithUnsavedName, fakeElement, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

const CONFLICT = "다른 사용자가 이 주문을 먼저 수정했습니다.";
const recordKey = (kind) => (kind === "as" ? "channeltalk_push_as" : "channeltalk_push");
const colleagueEdits = (server) => server.edit((sd) => { sd.site.address_full = "다른 직원이 고친 주소"; });

/** PUSH 단추를 누른다. AS 는 확인 창에서 [보내기]까지 누른 것으로 친다. */
async function pressPush({ sandbox }, kind) {
    const send = () => sandbox.fetch("/api/channel/push-manual", { method: "POST", body: JSON.stringify({ push_kind: "as" }) });
    sandbox.document.getElementById("erp-conversion-text").value = "보낼 글";
    Object.assign(sandbox, {
        erpGenerateConversionText() {}, erpSliceConversionTextForChannelPush: (text) => text,
        fomsConfirmAndSendAsPush: async () => (await send()).json(),
    });
    await sandbox.erpRunChannelPush(sandbox.document.getElementById("push-button"), kind);
}

async function scenarioSavingAfterPush(kind) {
    const server = makeServer();
    const page = await openOrder({ server });
    await pressPush(page, kind);
    assertEq(server.calls.includes("PUSH"), true, `PUSH 가 나갔다 · ${kind}`);
    await page.edit("erp-notes", "PUSH 뒤에 쓴 비고");
    await page.save();
    assertEq([page.asked, server.order.notes], [[], "PUSH 뒤에 쓴 비고"], `혼자 쓰면 묻지 않고 저장된다 · ${kind}`);
}

/** 화면은 '보냈다'만 알고 어느 글로 나갔는지는 모른다. 저장에 실어 보내면 서버에 적힌 기록을 덮는다. */
async function scenarioRecordStays(kind) {
    const server = makeServer();
    const page = await openOrder({ server });
    await pressPush(page, kind);
    const sent = [];
    server.meanwhile = async (request, options) => { if (options.method === "PUT") sent.push(JSON.parse(options.body)); };
    await page.edit("erp-notes", "PUSH 뒤에 쓴 비고");
    await page.save();
    assertEq(sent.length > 0 && sent.every((body) => !(recordKey(kind) in body.structured_data)), true, `저장에 PUSH 기록을 싣지 않는다 · ${kind}`);
    assertEq(page.sandbox.__erpLastStructuredData[recordKey(kind)].pushed, true, `저장한 뒤에도 화면은 보낸 줄 안다 · ${kind}`);
}

/** 응답이 오기 전에 옆 칸이 다른 주문으로 바뀌었다. 두 주문의 번호가 우연히 같아도 이어받지 않는다. */
async function scenarioOtherOrderOpened() {
    const page = await openOrder({ server: makeServer(), products: false });
    const { sandbox } = page;
    const seen = sandbox.__erpLastMutationVersion;
    const answer = { base_mutation_version: seen, mutation_version: seen + 1 };
    sandbox.erpFollowRecordVersion(sandbox.ORDER_ID + 1, answer);
    assertEq(sandbox.__erpLastMutationVersion, seen, "다른 주문의 PUSH 번호는 이어받지 않는다");
    sandbox.erpFollowRecordVersion(sandbox.ORDER_ID, answer);
    assertEq(sandbox.__erpLastMutationVersion, seen + 1, "이 주문의 PUSH 번호는 이어받는다");
}

async function scenarioColleagueEdited(kind) {
    const server = makeServer();
    const page = await openOrder({ server, products: false });
    colleagueEdits(server);
    page.agree = false;
    await pressPush(page, kind);
    await page.edit("erp-notes", "PUSH 뒤에 쓴 비고");
    await page.save();
    assertEq([page.asked, server.order.structured_data.site.address_full], [[CONFLICT], "다른 직원이 고친 주소"], `다른 직원이 고쳤으면 PUSH 를 보냈어도 묻는다 · ${kind}`);
}

/** 답하지 않은 안내가 있는 채로 PUSH 를 보냈다. 그 작업본을 이어써도 마찬가지다. */
async function scenarioWaitingWork(someoneElse) {
    const server = makeServer();
    const browser = await browserWithUnsavedName({ server });
    if (someoneElse) colleagueEdits(server);
    const page = await openOrder({ browser, server, products: false });
    await pressPush(page, "measurement");
    page.leave();
    const again = await openOrder({ browser, server });
    await again.resume();
    assertEq(again.value(NAME), "고치던이름", "쓰던 글이 돌아온다");
    again.agree = false;
    await again.save();
    assertEq(again.asked, someoneElse ? [CONFLICT] : [], `이어쓴 것을 저장할 때 · 다른 직원이 ${someoneElse ? "고쳤다" : "안 고쳤다"}`);
}

/** AS 도면 [확인했어요] · [고쳐 주세요]도 번호를 올린다. `colleague` 면 그 앞에 다른 직원이 고쳤다. */
async function scenarioAsDrawing(action, colleague) {
    const server = makeServer();
    const plain = server.answer;
    server.answer = (url, options) => {
        if (!/drawing\/as\/(confirm|request-revision)$/.test(url)) return plain(url, options);
        const base = server.version;
        server.edit((sd) => { sd.as_drawing = { answered: action }; });
        return [200, { success: true, data: { base_mutation_version: base, mutation_version: server.version } }];
    };
    const page = await openOrder({ server, products: false });
    const { sandbox } = page;
    const panel = sandbox.document.getElementById("erp-as-drawing-panel");
    panel.setAttribute("data-order-id", sandbox.ORDER_ID);
    panel.querySelector = (selector) => (selector === "#erp-as-revision-reason" ? fakeElement("reason", { value: "손잡이 위치" }) : null);
    vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/js/orders/erp-as-drawing-panel.js"), "utf8"), sandbox);
    if (colleague) colleagueEdits(server);
    const button = fakeElement("act", { attributes: { "data-erp-as-act": action } });
    panel.closest = () => button; // 누른 자리는 단추다
    await panel.fire("click");
    await page.tick(0);
    assertEq(server.order.structured_data.as_drawing, { answered: action }, `AS 도면에 답했다 · ${action}`);
    page.asked = [];
    page.agree = false;
    await page.edit("erp-notes", "답한 뒤에 쓴 비고");
    await page.save();
    assertEq(page.asked, colleague ? [CONFLICT] : [], `AS 도면에 답한 뒤 저장할 때 · ${action} · 다른 직원이 ${colleague ? "고쳤다" : "안 고쳤다"}`);
}

/** PUSH 가 나가는 동안 쓴 글은 옛 번호로 적혀 있다. */
async function scenarioTypingWhileSending() {
    const [server, browser] = [makeServer(), new Map()];
    const page = await openOrder({ browser, server, products: false });
    server.meanwhile = async (request) => {
        if (!request.includes("push-manual")) return;
        server.meanwhile = null;
        await page.edit(NAME, "보내는 동안 쓴 이름");
        await page.tick(1000);
    };
    await pressPush(page, "measurement");
    const again = await openOrder({ browser, server }); // 창이 갑자기 닫혔다
    await again.resume();
    await again.save();
    assertEq([again.asked, server.customer()], [[], "보내는 동안 쓴 이름"], "이어쓰고 저장하면 묻지 않고 들어간다");
}

(async () => {
    for (const kind of ["measurement", "as"]) {
        await scenarioSavingAfterPush(kind);
        await scenarioRecordStays(kind);
        await scenarioColleagueEdited(kind);
    }
    for (const action of ["confirm", "revision"]) {
        await scenarioAsDrawing(action, false);
        await scenarioAsDrawing(action, true);
    }
    await scenarioOtherOrderOpened();
    await scenarioWaitingWork(false);
    await scenarioWaitingWork(true);
    await scenarioTypingWhileSending();
    console.log("ok");
})().catch((error) => { console.error(error); process.exit(1); });
