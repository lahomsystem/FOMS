"""주문을 다루는 서비스. 쓸 모듈을 바로 import 한다.

여기서 ``erp_order_detail`` 같은 모듈을 미리 불러오지 않는다. ``erp_display`` 를 읽는 도중에
서로를 다시 부르게 되어 import 가 깨진다(SIDEFX 워커가 알림톡 처리 함수를 부를 때 실제로 났다).
"""
