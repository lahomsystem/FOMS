"""설치 시공비 — 기사님 시공비 지급 전 정리(설계서 ``docs/specs/2026-12-09-installer-pay_SPEC.md``).

계산 알맹이(:mod:`.freight` 운임 · :mod:`.classify` 분류와 단가 · :mod:`.names` 붙여 쓴 이름 나누기 ·
:mod:`.lines` 품목 줄 · AS 줄 · 확인 필요 · :mod:`.days` 기사님 하루 묶음 · 사람 합계 · 세금)는 순수 함수다.
DB · Flask · ``models`` 를 부르지 않는다. 설정 읽고 쓰기는 :mod:`.settings` 에 따로 둔다 — 여기서 import 하지 않는다.
"""
