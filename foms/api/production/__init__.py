"""Canonical production API surface."""

from foms.api.production.orders import erp_orders_production_bp
from foms.api.production.factory_done import erp_orders_factory_done_bp  # 공장마다 제작 완료(2026-11-23 §4-14)
from foms.api.production.date_done import erp_orders_date_done_bp  # 나눠 시공 날짜별 제작 완료(2026-12-17 §9)
from foms.api.production.as_done import erp_orders_as_done_bp  # 생산 탭 AS 줄 [AS 생산 완료] · [취소](2026-12-22)
from foms.api.production.drawing_request import erp_orders_drawing_request_bp  # 공장 [도면 수정 요청](2026-11-25 N3, D4)
from foms.api.production.alarms import production_alarms_bp  # 생산 현장 알람 다시 받기(2026-11-28 §4-4 · 약속 7)
from foms.api.production.drawing_notes import production_drawing_notes_bp  # 생산 도면 펜 기록(2026-11-28 펜 기록 §8)
from foms.api.production.inspect_photos import production_inspect_photos_bp  # 최종 검수 사진(2026-12-23)
from foms.api.production.defects import erp_orders_production_defects_bp  # '불량' 탭 [처리했어요] · [처리 취소](2026-12-01 §4-1 ②)
from foms.api.production.lang import production_lang_bp  # 생산 화면 언어 [한 | EN] 본인 저장(2026-12-03 영어 보기 §4-5)
from foms.api.production.pen_log import production_pen_log_bp  # 펜 진단 로그 받기 — ?pendebug=1 태블릿만(2026-12-10)
from foms.api.production.pen_rec import production_pen_rec_bp  # 펜 점 단위 녹화 받기 — 정해 둔 계정만(2026-12-20)
from foms.api.production.materials import production_materials_bp  # 생산 자재 입력(2026-12-17 production-materials)
from foms.api.production.part_marks import production_part_marks_bp
import foms.api.production.part_marks_read  # noqa: F401,E402  # 같은 Blueprint 에 30초 받아 오기 GET 을 붙인다(P15-7)
import foms.api.production.part_history  # noqa: F401,E402  # 같은 Blueprint 에 바뀐 기록 목록 GET 을 붙인다(2026-11-23 §4-11)
import foms.api.production.part_sheet  # noqa: F401,E402  # 같은 Blueprint 에 PC 도면 목록 창 GET 을 붙인다(2026-11-24)
from foms.api.production.lang_reply import register as _register_reply_lang  # noqa: E402
from foms.api.production.lang_reply import register_failure_words as _register_failure_words  # noqa: E402

# 영어 보기(설계서 2026-12-03 §4-3 "API 가 돌려주는 안내 글 · 오류 글은 누른 계정의 언어로"): 태블릿 생산 화면이 부르는 API 의 안내 · 거절 글을
# 누른 계정 언어로(한글 계정 · PC 꼴 · 스위치 꺼짐은 응답 그대로). 도면 판 파트 API · 도면 수정 요청 · 펜 기록도 같은 길(현장 알람은 2단계).
_register_reply_lang(erp_orders_production_bp, erp_orders_production_defects_bp, erp_orders_factory_done_bp,
                     production_part_marks_bp, erp_orders_drawing_request_bp, production_drawing_notes_bp,
                     production_inspect_photos_bp)
_register_failure_words(production_alarms_bp, production_lang_bp, production_materials_bp)

__all__ = ["erp_orders_as_done_bp", "erp_orders_date_done_bp", "erp_orders_drawing_request_bp", "erp_orders_factory_done_bp",
           "erp_orders_production_bp",
           "erp_orders_production_defects_bp", "production_alarms_bp", "production_drawing_notes_bp", "production_inspect_photos_bp",
           "production_lang_bp",
           "production_materials_bp", "production_part_marks_bp", "production_pen_log_bp",
           "production_pen_rec_bp"]
