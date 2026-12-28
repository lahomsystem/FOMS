"""도면 마법사의 그림: 올리고 끌어 놓기, 종류 고르기, 자동 배치, 자르기, 실측 사진.

그림 종류를 알아보는 모델은 바깥에서 받아 와야 해서 여기서는 돌지 않는다. 그래서 올린 그림은 미분류로 남고, `sorted_by_ai` 만
알아본 척하는 것(`KNOWS`)을 먼저 넣어 두고 그 뒤에 화면이 하는 일을 본다. 묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_desk import NEW_FORM, OLD_FORM, Desk
from tools.qa.behave.tab import Tab
from tools.qa.fixtures.drawing_desk import sheet_png

#: 그림 너비(서버가 흰 여백을 자른 뒤)마다 정해 둔 종류와 믿는 정도. 같은 그림이면 언제나 같은 답을 낸다.
#: 바깥에서 받는 것(실행기 · 모델 · 분류기)만 가짜로 준다. 그림을 줄여 넣고 특징을 뽑아 점수를 매기는 일은 화면의 진짜 코드가 한다.
#: 판정은 그림을 다 올린 뒤에 돈다. 올리는 사이에 돌면 기억을 몇 번에 나눠 보낼지가 그때그때 다르다.
#: 올리기는 한 장씩, 앞 그림이 화면에 놓인 뒤에 보낸다. 함께 보내면 먼저 놓인 그림부터 판정해, 기억이 쌓이는 차례가 돌릴 때마다 다르다.
#: 다음 판정은 앞 그림이 기억에 물은 답이 온 뒤에 한다. 답이 늦게 오면 기억에 남는 차례가 바뀐다.
#: 화면은 0.8초 모은 것을 한 번에 기억에 보낸다. 그보다 조금 길게 쉬어 한 장씩 보내게 한다.
#: 실행기는 마지막으로 줄여 그린 그림의 너비를 보고, 분류기를 거치면 정해 둔 확률이 나오는 값을 내놓는다.
KNOWS = """(() => {
  const LABELS = ['정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판', '서랍 단면', '부품 상세', '사진', '그림 아님'];
  const known = {670: ['정면·내부', 0.93], 678: ['정면·도어', 0.88], 586: ['입체·내부', 0.91], 752: ['평면·상판', 0.41], 536: ['사진', 0.97]};
  const kinds = LABELS.length, weight = 8, size = 384;
  const head = {version: 'qa', labels: LABELS, threshold: 0.5, b: LABELS.map(() => 0),
    W: LABELS.map((_, row) => Array.from({length: size * 2}, (_, at) => (at === row ? weight : 0)))};
  let width = 0, going = 0, still = 0, asking = 0, judged = 0, line = Promise.resolve();
  setInterval(() => { still = going ? 0 : still + 1; }, 100);
  const uploaded = async () => { while (still < 8) await new Promise(next => setTimeout(next, 100)); };
  const draw = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (picture, ...rest) {
    if (this.canvas.width === 224 && this.canvas.height === 224) width = picture.naturalWidth || picture.width;
    return draw.call(this, picture, ...rest); };
  const run = async () => {
    const [kind, sure] = known[width] || ['부품 상세', 0.3], data = new Float32Array(size * 2);
    await uploaded();
    if (judged) await new Promise(next => setTimeout(next, 950));
    while (asking) await new Promise(next => setTimeout(next, 60));
    judged += 1;
    const lean = Math.log((kinds - 1) * sure / (1 - sure)) / weight;
    data[LABELS.indexOf(kind)] = lean; data[size] = Math.sqrt(1 - lean * lean);
    return {last_hidden_state: {dims: [1, 2, size], data}}; };
  window.ort = {env: {wasm: {}}, InferenceSession: {create: async () => ({inputNames: ['pixels'], run})},
    Tensor: function (type, data, dims) { Object.assign(this, {type, data, dims}); }};
  const loaded = [], Picture = window.Image;
  window.Image = function (...size) {
    const picture = new Picture(...size);
    picture.addEventListener('load', () => setTimeout(() => loaded.push(decodeURIComponent(picture.src)), 30));
    return picture; };
  window.Image.prototype = Picture.prototype;
  const placed = async answer => {
    const {data} = await answer.clone().json();
    for (let waits = 0; waits < 200 && !loaded.some(src => src.includes(data.key)); waits += 1) await new Promise(next => setTimeout(next, 50)); };
  const send = window.fetch;
  window.fetch = function (road, ...rest) {
    const to = String(road && road.url || road);
    if (/model_quantized\\.onnx/.test(to)) return Promise.resolve(new Response(new Uint8Array(8)));
    if (/part-head\\.json/.test(to)) return Promise.resolve(new Response(JSON.stringify(head)));
    if (/part-memory/.test(to)) {
      asking += 1;
      const said = send.call(this, road, ...rest);
      said.catch(() => 0).then(() => setTimeout(() => { asking -= 1; }, 60));
      return said; }
    if (!/drawing-wizard\\/asset$/.test(to)) return send.call(this, road, ...rest);
    going += 1; still = 0;
    const answer = line.then(() => send.call(this, road, ...rest));
    line = answer.then(placed).catch(() => 0).then(() => { going -= 1; });
    return answer; };
})();"""
FRONT, DOOR, SOLID, PLAN, PHOTO = ((f"{name}.png", sheet_png(number, size)) for number, (name, size) in enumerate((
    ("front", (800, 600)), ("door", (810, 600)), ("solid", (700, 700)), ("plan", (900, 300)), ("photo", (640, 480))), 1))
#: 실측 사진 두 장을 주문에 붙인다. 화면의 저장 길로 올리고 받은 번호를 낸다.
ATTACH = """async ([order, files]) => {
  const out = [];
  for (const [name, body, item] of files) {
    const form = new FormData();
    form.append('file', new File([Uint8Array.from(atob(body), c => c.charCodeAt(0))], name, {type: 'image/png'}));
    form.append('category', 'measurement'); form.append('item_index', item);
    out.push((await fetch(`/api/orders/${order}/attachments`, {method: 'POST', body: form})).status);
  }
  return out;
}"""


def upload_and_sort(tab: Tab, ui: str) -> None:
    """그림을 올리고 끌어 놓고, 종류를 목록과 숫자키로 고르고, 자동 배치를 하고 되돌린다."""
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    desk.upload(FRONT, name="그림 한 장 올리기")
    desk.drop(DOOR, SOLID, PLAN, name="세 장 끌어 놓기")
    desk.click(".dws-part-status-unsure", name="미분류 칩")
    if ui == "v2":
        desk.keys("Escape", name="확인할 그림 닫기")
    for nth, kind in ((1, "정면·내부"), (2, "정면·도어")):
        desk.keys("Escape", name="고른 것 풀기", ms=300)
        desk.touch(*desk.middle("image", nth), name=f"그림 고르기 {nth}")
        desk.pick("#dws-mt-part", kind, name=f"종류 {kind}")
    desk.keys("Escape", name="고른 것 풀기", ms=300)
    desk.touch(*desk.middle("image", 3), name="그림 고르기 3")
    desk.keys("3", name="숫자키로 종류", ms=900)
    desk.click(".dws-part-status-eye", name="이름 딱지 숨기기")
    desk.click(".dws-part-status-eye", name="이름 딱지 보이기")
    if ui == "v1":
        desk.click("#dws-btn-arrange", name="자동 배치", ms=1500)
    else:
        desk.click("#dws-v2-rearrange", name="다시 배치", ms=1500)
    desk.keys("Control+z", name="배치 되돌리기", ms=900)


def crop_and_turn(tab: Tab, ui: str) -> None:
    """그림을 자르고, 여백을 자르고, 뒤집고, 비율을 풀고, 잠그고, 지운다."""
    desk = Desk(tab, NEW_FORM, ui)
    desk.open()
    if ui == "v2":
        desk.click('[data-v2-mode="free"]', name="자유 배치")
    desk.touch(*desk.middle("image"), name="그림 고르기")
    desk.click("#dws-mt-crop", name="자르기 시작")
    desk.drag((480, 405), (380, 330), name="자를 틀 줄이기")
    desk.keys("Escape", name="자르기 그만두기")
    desk.click("#dws-mt-crop", name="다시 자르기")
    desk.drag((480, 405), (400, 350), name="자를 틀 줄이기 다시")
    desk.click("#dws-crop-apply", name="자르기 적용", ms=3000)
    desk.click("#dws-mt-trim", name="여백 자르기", ms=3000)
    desk.click("#dws-mt-flip-x", name="좌우 뒤집기")
    desk.click("#dws-mt-flip-y", name="위아래 뒤집기")
    desk.click("#dws-mt-ratio", name="비율")
    desk.click("#dws-mt-lock-image", name="잠그기")
    desk.click("#dws-mt-lock-image", name="풀기")
    desk.click("#dws-mt-del-image", name="그림 지우기")
    desk.keys("Control+z", name="지운 그림 되돌리기", ms=900)


def sorted_by_ai(tab: Tab, ui: str) -> None:
    """종류를 알아본 그림이 놓이는 자리와, 짐작을 맞다고 하거나 고치는 일을 본다."""
    tab.context.add_init_script(KNOWS)
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    desk.drop(FRONT, DOOR, SOLID, PLAN, PHOTO, name="다섯 장 끌어 놓기", ms=13000)
    desk.keys("Escape", name="고른 것 풀기")
    desk.touch(*desk.middle("image", 1), name="알아본 그림 고르기")
    desk.keys("Enter", name="맞다고 하기", ms=900)
    desk.keys("Escape", name="다시 풀기", ms=300)
    desk.touch(*desk.middle("image", 4), name="못 알아본 그림 고르기")
    desk.keys("5", name="숫자키로 고치기", ms=1200)
    if ui == "v1":
        desk.click("#dws-btn-arrange", name="자동 배치", ms=1500)
    desk.keys("Control+a", "2", name="모두 골라 한 종류로", ms=1200)


def crowded_sheet(tab: Tab, ui: str) -> None:
    """그림을 너무 많이 넣었을 때 뜨는 창에서 두고, 이 시트에 놓고, 시트를 나눈다."""
    tab.context.add_init_script(KNOWS)
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    many = [(f"{n}-{name}", body) for n in range(3) for name, body in (FRONT, DOOR, SOLID, PHOTO)]
    desk.drop(*many, name="열두 장 끌어 놓기", ms=24000)
    if ui == "v2":
        desk.click(".dws-v2-split", name="시트 나누기", ms=2500)
        desk.keys("Control+z", name="나눈 것 되돌리기", ms=1500)
        return
    for choice in ("나중에", "그래도 이 시트에", "나누기"):
        desk.click("#dws-btn-arrange", name="자동 배치", ms=1500)
        desk.click(f'.dws-arrange-dialog button:has-text("{choice}")', name=choice, ms=2500)
        if choice != "나중에":
            desk.keys("Control+z", name=f"{choice} 되돌리기", ms=1500)


def measure_photos(tab: Tab, ui: str) -> None:
    """실측 사진을 붙인 주문에서 사진을 눌러 넣고, 끌어 넣고, 칸을 접는다."""
    import base64

    desk = Desk(tab, OLD_FORM, ui)
    desk.open("사진 붙이기 전")
    if not tab.page.locator(".dws-photo").count():
        files = [[name, base64.b64encode(body).decode(), item] for item, (name, body) in enumerate((PHOTO, FRONT))]
        tab.note("사진 올리기", tab.page.evaluate(ATTACH, [OLD_FORM, files]))
        desk.open("사진 붙인 뒤")
    if ui == "v2":
        desk.click('[data-v2-tab="photos"]', name="실측 사진 칸")
    desk.click(".dws-photo", 0, name="사진 눌러 넣기", ms=3500)
    desk.later()
    desk.tab.visible(".dws-photo").nth(1).drag_to(desk.page.locator("#dws-stage"), target_position={"x": 700, "y": 500})
    desk.snap("사진 끌어 넣기", 3500)
    if ui == "v1":
        desk.click("#dws-photos-toggle", name="사진 칸 접기")
