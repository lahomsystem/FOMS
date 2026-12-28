"""비교 도구(before_after · same_styles) 자체를 시험하는 준비물. 업무 화면이 아니다.

`/qa-probe/...` 주소를 몇 개 달고, 환경변수 `QA_PROBE_PLANT` 에 적힌 오류를 심는다(쉼표로 여럿).
저장 save · 폼 form · 안내 글 flash · 시각 clock · PostgreSQL pg · 대기열 queue · 바깥 요청 outbound · 눌러야 나오는 글 click · 화면에 하나 더 있는 글 extra · 클래스 이름만 다른 요소 renamed ·
화면이 한 번 더 부르는 SQL sql · 평소에는 보이지 않는 모양이 빠진 것 motion · print · size · dark.
"""
from __future__ import annotations

import datetime
import os
from typing import Any

from tools.qa.fixtures import serve

PLANT_ENV = "QA_PROBE_PLANT"
PAGE = """<!doctype html><meta charset="utf-8"><title>비교 점검</title>
<button id="open">열기</button><div id="box"></div><script src="/qa-probe/app.js"></script>"""
#: 평소 화면에서는 티가 나지 않는 모양. 요소 하나에 하나씩 건다.
HIDDEN_LOOKS = {
    "motion": "#motion { transition: color 0.2s }",
    "print": "@media print { #print { color: rgb(1, 2, 3) } }",
    "size": "[data-foms-ui-zoom='0.8'] #size { font-size: calc(10px * var(--foms-fs)) }",
    "dark": "@media (prefers-color-scheme: dark) { #dark { color: rgb(4, 5, 6) } }",
}
#: 화면을 멈춰 둔 CSS 를 이기고 도는 transition. 끝난 뒤의 값을 읽지 않으면 크기 바꿈이 늘 같게 나온다.
SLOW = "#size { transition: font-size 60s !important }"
SCRIPT = """document.getElementById('open').addEventListener('click', () => {
  const p = document.createElement('p'); p.id = 'late'; p.textContent = '%s'; document.getElementById('box').append(p); });"""


def seed(ctx: Any) -> None:
    """시험용 주소를 단다."""
    import requests
    from flask import Response, flash, jsonify, redirect, request
    from sqlalchemy import func, select

    from foms.services.jobs.queue import enqueue_geocode_order_address
    from models import Order

    app, db = ctx.flask_app, ctx.db_session
    planted = set(os.environ.get(PLANT_ENV, "").split(","))
    order = Order(received_date="2026-12-01", customer_name="점검손님", phone="010-0000-0000", address="서울 점검동 1",
                  product="붙박이장", status="RECEIVED")
    db.add(order)
    db.commit()
    order_id = order.id

    def save(notes: str) -> None:
        db.get(Order, order_id).notes = notes
        db.commit()

    def change() -> Any:
        notes = request.get_json()["text"] + ("!" if "save" in planted else "")
        save(notes)
        return jsonify(success=True, notes=notes)

    def form() -> Any:
        photo = request.files.get("photo")
        save(f"{request.form['name']} {len(photo.read()) if photo else 0}" + ("!" if "form" in planted else ""))
        flash("저장했습니다" + ("!" if "flash" in planted else ""))
        return redirect("/qa-probe/page")

    def clock() -> Any:
        late = datetime.timedelta(hours=1 if "clock" in planted else 0)
        return jsonify(now=(datetime.datetime.now() + late).isoformat(), db=str(db.execute(select(func.now())).scalar()))

    def only_pg() -> Any:
        if db.get_bind().dialect.name == "postgresql":
            save("PostgreSQL 에서 저장" + ("!" if "pg" in planted else ""))
        return jsonify(success=True)

    def queue() -> Any:
        return jsonify(success=enqueue_geocode_order_address(order_id + ("queue" in planted)))

    def outbound() -> Any:
        try:
            requests.post("https://hook.invalid/send?token=abc", json={"text": "다름" if "outbound" in planted else "같음"}, timeout=5)
        except requests.RequestException:
            pass
        return jsonify(success=True)

    def page() -> str:
        if "sql" in planted:
            db.execute(select(1))
        page = PAGE.replace('id="box"', 'id="box" class="renamed"') if "renamed" in planted else PAGE
        looks = "".join(rule for name, rule in HIDDEN_LOOKS.items() if name not in planted)
        page += f"<style>{SLOW}{looks}</style>" + "".join(f"<p id='{name}'>{name}</p>" for name in HIDDEN_LOOKS)
        return page + ('<p id="extra">하나 더 있는 글</p>' if "extra" in planted else "")

    def script() -> Any:
        return Response(SCRIPT % ("달라진 글" if "click" in planted else "눌러야 나오는 글"), mimetype="text/javascript")

    for name, view, methods in (
            ("page", page, ["GET"]), ("app.js", script, ["GET"]), ("order", change, ["PUT", "PATCH", "DELETE"]),
            ("form", form, ["POST"]), ("denied", lambda: (jsonify(success=False), 403), ["POST"]), ("clock", clock, ["GET"]),
            ("only-pg", only_pg, ["POST"]), ("queue", queue, ["POST"]), ("outbound", outbound, ["POST"])):
        app.add_url_rule(f"/qa-probe/{name}", f"qa_probe_{name.replace('.', '_').replace('-', '_')}", view, methods=methods)


if __name__ == "__main__":
    serve(seed)
