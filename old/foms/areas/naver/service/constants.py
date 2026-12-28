"""네이버 주문을 가리키는 표시와 계정 이름."""

from __future__ import annotations

from foms.core.company import current_company

#: 판매 채널 코드. 연결 줄 표에는 다른 채널도 들어갈 수 있다.
CHANNEL = "NAVER"

#: 네이버가 만든 주문이라는 표시(``structured_data['source']``).
#: 주문을 네이버 수집분으로 새로 만들 때만 쓴다. 직접 받은 주문에 네이버 결제를 붙여도
#: 출처는 바뀌지 않으므로 그때는 :data:`LINKED_MARKER_KEY` 를 쓴다.
SOURCE_MARKER = "NAVER_SMARTSTORE"

#: 이 주문에 네이버 수집분이 붙어 있어 보여 줄 원본이 있다는 표시(``structured_data`` 의 칸 이름).
#: 주문 화면 옆 원본 상자를 띄울지만 정한다. 누가 만든 주문인지는 :data:`SOURCE_MARKER` 가 말한다.
LINKED_MARKER_KEY = "naver_linked"

#: 수집한 주문을 대신 만드는 계정. 이력의 글쓴이와 배정한 사람으로 남는다.
ACTOR_USERNAME = "naver_ingest_bot"

#: 아직 담당이 정해지지 않은 주문을 맡아 두는 계정. 실제 직원이 아니다.
#: 담당 없는 주문은 만들 수 없어서 둔다.
OWNER_USERNAME = "naver_unassigned"

#: 추가옵션 상품주문의 ``productClass`` 값. 본품은 ``조합형옵션상품`` 으로 온다.
#: 품목을 만드는 쪽과 화면이 같은 값을 봐야 해서 여기에 둔다.
ADDON_PRODUCT_CLASS = "추가구성상품"

#: 네이버 판매자센터 주소. 결제를 판매자가 직접 취소하면 되돌릴 수 없어서
#: 우리가 대신 걸지 않고 이 주소로 안내한다.
SELLER_CENTER_URL = "https://sell.smartstore.naver.com/"


def default_orderer_name() -> str:
    """네이버 주문의 발주사 이름(``parties.orderer.name``)을 돌려준다.

    스마트스토어는 우리 회사 것이라 발주사는 늘 우리 브랜드다. 주문한 사람은 ``parties.buyer`` 에
    따로 둔다. 이 값에 따라 알림톡 발신 이름 · 도면 로고 · 맡는 팀 · 견적서 양식이 갈린다.
    """
    return current_company().default_orderer
