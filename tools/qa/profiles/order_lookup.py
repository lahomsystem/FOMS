"""주문 찾기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 찾기의 옛 코드를 지울 때 함께 지운다.

가까운 시공 주문은 PostgreSQL 함수로 읽으므로 읽기는 PostgreSQL 로만 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=".erp-dashboard-orders",
    fixture="orders",
    tests="order_lookup.txt",
    away="/erp/completion",
    api=(
        ApiRun("read-pg", "order_lookup_read.txt", NEW_YEAR, pg=True),),
    stage_addresses=plan(
        "/api/orders", "/api/orders?start={month_ago}", "/api/orders?end={today}", "/api/orders?start=어제&end=모레",
        "/api/orders/nearby", "/api/orders/nearby?lat=37.5&lng=127.0", "/api/orders/open-for-customer",
        "/api/orders/open-for-customer?phone=0000",
        "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}&kind=measurement",
        "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}&exclude_id={order}",
        "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}&date={built}",
        "/api/orders/open-for-customer?phone={phone}&name={name}",
        "/api/orders/open-for-customer?phone={phone}&address={full_address}",
        "/api/orders/open-for-customer?phone={phone}&name={name}&address={full_address}&exclude_order_id={order}",
        "/api/orders/open-for-customer?phone={phone}&address={full_address}&exclude_order_id={order}",
        "/api/orders?start={month_ago}&end={next_month}",
        "/api/orders?start={month_ago}&end={next_month}&status=CONSTRUCTION",
        "/api/orders?start={year_ago}&end={today}&limit=50", "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}",
        "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}&kind=as",
        "/api/orders/nearby?lat=37.5&lng=127.0&address={full_address}&date={built}&exclude_id={order}",
        "/api/orders/open-for-customer?phone={phone}", "/api/orders/open-for-customer?name={name}",
        "/api/orders/open-for-customer?address={full_address}",
        "/api/orders/open-for-customer?phone={phone}&exclude_order_id={order}"))
