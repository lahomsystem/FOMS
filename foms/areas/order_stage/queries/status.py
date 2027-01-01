"""단계를 바꿀 때 읽는 것."""

from sqlalchemy.orm import Session

from models import Order


def lock_orders(db: Session, order_ids: list[int]) -> list[Order]:
    """그 번호들의 주문을 잠그고 읽는다. 없는 번호는 빠지고, 휴지통에 있는 주문도 준다.

    다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    번호 차례로 잠가야 여럿 바꾸기 둘이 겹쳐도 서로 막지 않는다.
    """
    return (db.query(Order).filter(Order.id.in_(order_ids)).order_by(Order.id)
            .populate_existing().with_for_update().all())  # perf-ok: 번호 목록으로 한 번만 읽는다
