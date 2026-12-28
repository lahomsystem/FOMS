"""대기 장부 워커에서 견줄 바퀴의 차례. `tools/qa/same_worker.py` 가 옛 폴더와 새 폴더에서 똑같이 돌린다."""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import outbox_rows as rows

START = "2026-12-16T14:00:00+09:00"
#: 바깥 서비스를 쓸 수 있는 것처럼 보이게 하는 값. 모두 지어낸 것이고, 요청은 `outside_answers` 가 받는다.
ENV = {
    "STORAGE_TYPE": "r2", "R2_ENDPOINT": "https://r2.example.test", "R2_BUCKET_NAME": "qa", "R2_ACCESS_KEY_ID": "qa",
    "R2_SECRET_ACCESS_KEY": "qa", "KAKAO_REST_API_KEY": "qa", "KMA_APIHUB_KEY": "qa",
    "SOLAPI_API_KEY": "qa", "SOLAPI_API_SECRET": "qa", "SOLAPI_SENDER_PHONE": "0200000000",
    **{f"SOLAPI_{name}_{brand}": f"qa-{name.lower()}" for brand in ("HAUD", "LAHOM")
       for name in ("PF_ID", "TEMPLATE_MEASURE_ID", "TEMPLATE_SHARE_ID", "TEMPLATE_SHARE_BOTH_ID", "TEMPLATE_SHARE_CONSULT_ID")},
    "CHANNEL_APP_SECRET": "qa", "CHANNEL_ID": "qa", "CHANNEL_GROUP_URGENT_MEASURE": "qa-room",
    "FOMS_WEB_PUSH_ENABLED": "1", "FOMS_OUTBOUND_MSG_ALLOWLIST": "010-0000-0000,01000000400,01000000500",
    "VAPID_CLAIMS_SUB": "mailto:qa@example.test", "FOMS_PUBLIC_BASE_URL": "https://foms.example.test",
}
#: 되풀이 바퀴 수. 5초씩 쉬므로 만료 훑기(300초)가 두 번 돌고, 하루를 건너뛰어 지우기(86400초)도 두 번 돈다.
LAPS, JUMP_AT, JUMP = 80, 70, 86400
CROWD, BATCH = 24, 8


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def play(shop: Any, session: Any) -> None:
    """바퀴를 차례대로 돌린다. 이름이 곧 견준 결과에 찍히는 이름이다."""
    shop.write("빈 장부에서 준비됨 판단", shop.ready)
    rows.plant_all(session, _now())
    session.remove()
    shop.write("심은 직후 준비됨 판단", shop.ready)
    for seconds in (0, 4, 6, 60, 130):
        shop.move(seconds)
        shop.write(f"{seconds}초 뒤 한 바퀴", shop.once)
    shop.write("한 바퀴 뒤 준비됨 판단", shop.ready)
    shop.move(200)
    shop.write("살아 있음이 묵은 뒤 준비됨 판단", shop.ready)
    shop.move(300)
    shop.write("시작 명령 그대로 되풀이", lambda: shop.loop(LAPS, JUMP_AT, JUMP))
    shop.write("되풀이 뒤 준비됨 판단", shop.ready)
    shop.write("표를 못 쓰는 동안 되풀이", lambda: shop.without(("notices", "side_effect_worker_heartbeats"), lambda: shop.loop(3, 0, 0)))
    rows.plant_slow(session, _now(), "오래걸림")
    session.remove()
    shop.write("지우는 동안 빌린 시간이 지남", lambda: shop.overtaken(shop.once))
    shop.move(shop.seconds + 60)
    shop.write("잃은 줄을 다시 배달", shop.once)
    rows.plant_slow(session, _now(), "가로챔")
    session.remove()
    shop.write("지우는 동안 다른 워커가 가져감", lambda: shop.overtaken(lambda: rows.take_over(session, _now(), "가로챔")))
    for turn in ("가져간 워커가 멎은 뒤 되찾음", "되찾은 줄을 배달"):
        shop.move(shop.seconds + 70)
        shop.write(turn, shop.once)
    if not shop.url.startswith("sqlite"):
        rows.plant_crowd(session, _now(), CROWD)
        session.remove()
        shop.write("워커 둘이 함께", lambda: shop.together(BATCH), loose=True)
    shop.write("살아 있음을 함께 적는 다른 되풀이", lambda: shop.kin(3))


def missing(turns: dict[str, dict], postgres: bool) -> list[str]:
    """견준 것이 헛돌지 않았는지. 모자란 것을 글로 돌려준다."""
    last = turns[list(turns)[-1]]["ledger"]
    done = {row["effect"] for row in last.values() if row["status"] == "DONE"}
    lost = [f"배달된 것이 없는 종류 {effect}" for effect in rows.DELIVERED_TYPES if effect not in done]
    want = {"qa:지우기-아홉번": "DEAD", "qa:지우기-한번실패": "DONE", "qa:이분뒤": "DONE", "qa:빌려감-지남": "DONE",
            "qa:빌려감-지남-열번": "DEAD", "qa:끝남-28일": "DONE", "qa:오래걸림": "DONE", "qa:가로챔": "DONE",
            "qa:알림톡": "DONE", "qa:지우기-도면임시": "DONE"}
    lost += [f"{key} 가 {status} 가 아님: {last.get(key)}" for key, status in want.items() if (last.get(key) or {}).get("status") != status]
    lost += [f"{key} 가 지워지지 않음" for key in ("qa:끝남-31일", "qa:죽음-181일") if key in last]
    taken = turns.get("지우는 동안 다른 워커가 가져감", {}).get("ledger", {}).get("qa:가로챔")
    if (taken or {}).get("status") != "PROCESSING":
        lost.append(f"먼저 워커가 남이 가져간 줄을 건드림: {taken}")
    lost += [f"빈 바퀴 {name} {part}" for name, turn in turns.items() for part in ("답", "바깥") if name in TALKS.get(part, ()) and not turn["parts"][part]]
    outside = "\n".join(line for turn in turns.values() for line in turn["parts"]["바깥"])
    lost += [f"한 번도 부르지 않은 바깥 {host}" for host in HOSTS if host not in outside]
    if postgres:
        sent = turns["워커 둘이 함께"]["parts"]["바깥"]
        if len(sent) != CROWD or len(set(sent)) != CROWD:
            lost.append(f"워커 둘이 지운 파일이 {CROWD}개가 아님: {len(sent)}번 · 서로 다른 것 {len(set(sent))}개")
        if turns["워커 둘이 함께"]["parts"]["답"][:2] != ["함께 골랐다 [True, True]", "둘 다 가져갔다 True"]:
            lost.append(f"워커 둘이 같은 때에 고르지 못함: {turns['워커 둘이 함께']['parts']['답']}")
    return lost


#: 한 번은 불러야 하는 바깥. 하나라도 빠지면 그 갈래가 헛돈 것이다.
HOSTS = ("r2.example.test", "dapi.kakao.com", "api.solapi.com", "channel.io", "push.example.test", "apihub.kma.go.kr")
#: 비어 있으면 안 되는 것.
TALKS = {"바깥": ("0초 뒤 한 바퀴", "시작 명령 그대로 되풀이", "지우는 동안 빌린 시간이 지남"),
         "답": ("빈 장부에서 준비됨 판단", "0초 뒤 한 바퀴", "시작 명령 그대로 되풀이", "되풀이 뒤 준비됨 판단")}
