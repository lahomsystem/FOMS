/**
 * 서울 번호(02)를 열고 저장해도 줄표 자리가 바뀌지 않는다. 주문 화면과 협력사 발주 화면이 번호를 끊은 모양을 그대로 찍어,
 * 부르는 시험(test_phone_format_same_everywhere.py)이 서버가 끊은 모양과 견준다.
 */
const fs = require("fs");
const path = require("path");
const { assertEq, makeServer, openOrder } = require("./erp_order_page_sandbox.js");

const PHONE = "erp-customer-phone";
const partnerSource = fs.readFileSync(path.join(__dirname, "../../static/js/partner/partner-order-entry.js"), "utf8").replace(/\r\n/g, "\n");
const partnerFormat = new Function(`${partnerSource.match(/ {2}function formatPhone\(value\) \{[\s\S]*?\n {2}\}/)[0]}; return formatPhone;`)();

(async () => {
    const server = makeServer();
    server.edit((sd) => { sd.parties.customer.phone = "02-0000-0000"; });
    const page = await openOrder({ server });
    assertEq(page.value(PHONE), "02-0000-0000", "저장된 02 번호를 그대로 보여 준다");
    await page.edit("erp-phone-note", "다른 칸만 고침");
    await page.save();
    assertEq(server.order.structured_data.parties.customer.phone, "02-0000-0000", "다른 칸만 고쳐 저장하면 번호는 그대로다");

    assertEq(page.sandbox.formatPhoneAuto("02-000-0000 남편분"), "02-000-0000 남편분", "9자리 번호는 뒤에 적은 메모까지 그대로 둔다");

    await page.edit("erp-manual-phone-input", true);
    await page.edit(PHONE, "010-0000-0000 남편분");
    await page.save();
    const reopened = await openOrder({ server });
    assertEq([reopened.value(PHONE), reopened.elements["erp-manual-phone-input"].checked], ["010-0000-0000 남편분", true], "번호 뒤의 메모가 다시 열어도 보인다");
    await reopened.edit("erp-phone-note", "또 다른 칸만 고침");
    await reopened.save();
    assertEq(server.order.structured_data.parties.customer.phone, "010-0000-0000 남편분", "다른 칸만 고쳐 저장해도 메모가 남는다");

    server.edit((sd) => { sd.parties.customer.phone = "010-0000-0000\n010-0000-0000 아내"; }); // 휴대폰에서 두 줄로 적었다
    const joined = await openOrder({ server });
    await joined.edit("erp-phone-note", "PC에서 다른 칸만 고침");
    await joined.save();
    assertEq(server.order.structured_data.parties.customer.phone, "010-0000-0000 / 010-0000-0000 아내", "한 줄 칸에서 저장해도 두 번호가 붙지 않는다");

    const numbers = JSON.parse(process.argv[2] || "[]");
    console.log(JSON.stringify(numbers.map((number) => [page.sandbox.formatPhoneAuto(number), partnerFormat(number)])));
})().catch((error) => { console.error(error); process.exit(1); });
