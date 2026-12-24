"""정산 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_ACCESS = "foms.services.settlement_channel_access"
_AGGREGATION = "foms.services.settlement_aggregation"
_CHANNEL = "foms.services.settlement_channel"
_CHANNEL_API = "foms.api.cs.settlement_channel"
_DEDUCTIONS = "foms.services.settlement_deductions"
_DEDUCTION_SERVICE = "foms.services.settlement_deduction_service"
_EXPORT = "foms.services.settlement_channel_export"
_PRODUCTS = "foms.services.settlement_products"
_PRODUCT_RULES = "foms.services.settlement_product_rules"
_ROWS = "foms.services.settlement_rows"
_SOURCE = "foms.services.settlement_source"

_NEW_CHANNEL_API = "foms.areas.settlement.routes.channel"
_NEW_CHANNEL_QUERIES = "foms.areas.settlement.queries.channel"
_NEW_COLUMNS = "foms.areas.settlement.service.channel.columns"
_NEW_DASHBOARD = "foms.areas.settlement.service.channel.dashboard"
_NEW_DEDUCTIONS = "foms.areas.settlement.service.deductions"
_NEW_DEDUCTION_QUERIES = "foms.areas.settlement.queries.deductions"
_NEW_EXPORT = "foms.areas.settlement.service.channel.export"
_NEW_EXPORT_QUERIES = "foms.areas.settlement.queries.channel_export"
_NEW_LEDGER_QUERIES = "foms.areas.settlement.queries.channel_ledger"
_NEW_MONEY = "foms.areas.settlement.service.order_money"
_NEW_ORDERS = "foms.areas.settlement.queries.orders"
_NEW_ROWS = "foms.areas.settlement.service.rows"
_NEW_STRIP = "foms.areas.settlement.service.channel.strip"
_NEW_SUMMARY = "foms.areas.settlement.service.summary"

_CODE = {
    # 정산 요약
    "AGING_BUCKETS": (f"{_AGGREGATION}:AGING_BUCKETS", f"{_NEW_MONEY}:AGING_BUCKETS"),
    "BRAND_GENERAL": (f"{_AGGREGATION}:BRAND_GENERAL", f"{_NEW_MONEY}:BRAND_GENERAL"),
    "BRAND_LAHOM": (f"{_AGGREGATION}:BRAND_LAHOM", f"{_NEW_MONEY}:BRAND_OWN"),
    "MAX_RANGE_DAYS": (f"{_AGGREGATION}:MAX_RANGE_DAYS", "foms.areas.settlement.service.period:MAX_RANGE_DAYS"),
    "aggregate_settlement": (f"{_AGGREGATION}:aggregate_settlement", f"{_NEW_SUMMARY}:summary_totals"),
    "aggregation_row": (f"{_AGGREGATION}:_settlement_row", f"{_NEW_SUMMARY}:summary_row"),
    "aging_bucket": (f"{_AGGREGATION}:aging_bucket", f"{_NEW_MONEY}:aging_bucket"),
    "brand_channel_of": (f"{_AGGREGATION}:brand_channel_of", f"{_NEW_MONEY}:brand_channel_of"),
    "completion_day_key": (f"{_AGGREGATION}:completion_day_key", f"{_NEW_MONEY}:completion_day_key"),
    "completion_month_key": (f"{_AGGREGATION}:completion_month_key", f"{_NEW_MONEY}:completion_month_key"),
    "parse_day_range": (f"{_AGGREGATION}:parse_day_range", "foms.areas.settlement.service.period:parse_day_range"),
    "week_key": (f"{_AGGREGATION}:week_key", "foms.areas.settlement.service.period:week_key"),
    # 정산 실무 목록
    "NAVER_SETTLE_PENDING": (f"{_ROWS}:NAVER_SETTLE_PENDING", f"{_NEW_ROWS}:NAVER_SETTLE_PENDING"),
    "NAVER_SETTLE_SETTLED": (f"{_ROWS}:NAVER_SETTLE_SETTLED", f"{_NEW_ROWS}:NAVER_SETTLE_SETTLED"),
    "NAVER_SETTLE_UNMATCHED": (f"{_ROWS}:NAVER_SETTLE_UNMATCHED", f"{_NEW_ROWS}:NAVER_SETTLE_UNMATCHED"),
    "PER_PAGE": (f"{_ROWS}:PER_PAGE", f"{_NEW_ROWS}:PER_PAGE"),
    "_load_rows": (f"{_ROWS}:_load_rows", f"{_NEW_ROWS}:load_rows"),
    "_naver_settle_map": (f"{_ROWS}:_naver_settle_map", f"{_NEW_ROWS}:naver_settlements"),
    "list_row": (f"{_ROWS}:_settlement_row", f"{_NEW_ROWS}:list_row"),
    "list_settlement_rows": (f"{_ROWS}:list_settlement_rows", f"{_NEW_ROWS}:list_settlement_rows"),
    # 정산에 쓰는 주문 값 읽기
    "ARRAY_ITEMS": (f"{_SOURCE}:ARRAY_ITEMS", f"{_NEW_ORDERS}:ARRAY_ITEMS"),
    "SETTLEMENT_SD_SPEC": (f"{_SOURCE}:SETTLEMENT_SD_SPEC", f"{_NEW_ORDERS}:SETTLEMENT_DOC_SPEC"),
    "_project": (f"{_SOURCE}:_project", f"{_NEW_ORDERS}:_trim"),
    "fetch_settlement_rows": (f"{_SOURCE}:fetch_settlement_rows", f"{_NEW_ORDERS}:fetch_order_rows"),
    "project_settlement_sd": (f"{_SOURCE}:project_settlement_sd", f"{_NEW_ORDERS}:trim_doc"),
    "settlement_rows_statement": (f"{_SOURCE}:settlement_rows_statement", f"{_NEW_ORDERS}:order_rows_statement"),
    "supports_sql_projection": (f"{_SOURCE}:supports_sql_projection", f"{_NEW_ORDERS}:supports_sql_projection"),
    # 제품별 정산
    "PRODUCTS_SD_SPEC": (f"{_PRODUCTS}:PRODUCTS_SD_SPEC", "foms.areas.settlement.queries.products:PRODUCTS_SD_SPEC"),
    "_order_lines": (f"{_PRODUCTS}:_order_lines", "foms.areas.settlement.service.products:_order_lines"),
    "aggregate_products": (f"{_PRODUCTS}:aggregate_products", "foms.areas.settlement.service.products:aggregate_products"),
    "allocate": (f"{_PRODUCTS}:allocate", "foms.areas.settlement.service.products:allocate"),
    "FAMILY_CODES": (f"{_PRODUCT_RULES}:FAMILY_CODES", "foms.areas.settlement.service.product_rules:FAMILY_CODES"),
    "SERIES_CODES": (f"{_PRODUCT_RULES}:SERIES_CODES", "foms.areas.settlement.service.product_rules:SERIES_CODES"),
    "family": (f"{_PRODUCT_RULES}:family", "foms.areas.settlement.service.product_rules:family"),
    "series": (f"{_PRODUCT_RULES}:series", "foms.areas.settlement.service.product_rules:series"),
    # 공제
    "CHARGE_USER_NOT_FOUND_MSG": (f"{_DEDUCTION_SERVICE}:CHARGE_USER_NOT_FOUND_MSG", f"{_NEW_DEDUCTIONS}:CHARGE_USER_NOT_FOUND_MSG"),
    "issue_deduction": (f"{_DEDUCTION_SERVICE}:issue_deduction", f"{_NEW_DEDUCTIONS}:issue_deduction"),
    "lock_order_row": (f"{_DEDUCTION_SERVICE}:lock_order_row", f"{_NEW_DEDUCTION_QUERIES}:lock_order_row"),
    "void_deduction": (f"{_DEDUCTION_SERVICE}:void_deduction", f"{_NEW_DEDUCTIONS}:void_deduction"),
    "has_valid_deduction": (f"{_DEDUCTIONS}:has_valid_deduction", ""),
    "is_valid_deduction": (f"{_DEDUCTIONS}:is_valid_deduction", ""),
    "valid_deductions": (f"{_DEDUCTIONS}:valid_deductions", f"{_NEW_MONEY}:valid_deductions"),
    # 채널 정산 볼 권한
    "ACCOUNTING_TEAM": (f"{_ACCESS}:ACCOUNTING_TEAM", ""),
    "SETTLEMENT_CHANNEL_POLICY_ID": (f"{_ACCESS}:SETTLEMENT_CHANNEL_POLICY_ID", ""),
    "SETTLEMENT_CHANNEL_SYNC_POLICY_ID": (f"{_ACCESS}:SETTLEMENT_CHANNEL_SYNC_POLICY_ID", ""),
    "can_view_channel_settlement": (f"{_ACCESS}:can_view_channel_settlement", ""),
    # 채널 정산
    "settlement_channel": (_CHANNEL, _NEW_LEDGER_QUERIES),
    "CHANNEL_MAX_RANGE_DAYS": (f"{_CHANNEL}:MAX_RANGE_DAYS", f"{_NEW_STRIP}:MAX_RANGE_DAYS"),
    "LEDGER_BASIS_COLUMN": (f"{_CHANNEL}:_BASIS_COLUMN", f"{_NEW_LEDGER_QUERIES}:BASIS_COLUMNS"),
    "STALE_AFTER_HOURS": (f"{_CHANNEL}:STALE_AFTER_HOURS", f"{_NEW_STRIP}:STALE_AFTER_HOURS"),
    "STRIP_TAB_KEY": (f"{_CHANNEL}:STRIP_TAB_KEY", f"{_NEW_STRIP}:STRIP_TAB_KEY"),
    "_LEDGER_AMOUNT_LABELS": (f"{_CHANNEL}:_LEDGER_AMOUNT_LABELS", f"{_NEW_COLUMNS}:LEDGER_AMOUNT_LABELS"),
    "_LEDGER_SPEC": (f"{_CHANNEL}:_LEDGER_SPEC", f"{_NEW_COLUMNS}:LEDGER_SPEC"),
    "_axis_gap_counts": (f"{_CHANNEL}:_axis_gap_counts", f"{_NEW_LEDGER_QUERIES}:_axis_gap_counts"),
    "_case_scope": (f"{_CHANNEL}:_case_scope", f"{_NEW_CHANNEL_QUERIES}:case_scope"),
    "_commission_scope": (f"{_CHANNEL}:_commission_scope", f"{_NEW_CHANNEL_QUERIES}:commission_scope"),
    "_ledger_filters": (f"{_CHANNEL}:_ledger_filters", f"{_NEW_LEDGER_QUERIES}:_ledger_filters"),
    "_previous_range": (f"{_CHANNEL}:_previous_range", f"{_NEW_DASHBOARD}:previous_range"),
    "build_channel_dashboard": (f"{_CHANNEL}:build_channel_dashboard", f"{_NEW_DASHBOARD}:build_channel_dashboard"),
    "build_channel_strip": (f"{_CHANNEL}:build_channel_strip", f"{_NEW_STRIP}:build_channel_strip"),
    "mask_account_no": (f"{_CHANNEL}:mask_account_no", f"{_NEW_COLUMNS}:mask_account_no"),
    # 채널 정산 API
    "settlement_channel_api": (_CHANNEL_API, _NEW_CHANNEL_API),
    "SYNC_UNAVAILABLE_MESSAGE": (f"{_CHANNEL_API}:SYNC_UNAVAILABLE_MESSAGE",
                                 "foms.areas.settlement.routes.sync:SYNC_UNAVAILABLE_MESSAGE"),
    "_STATE_DUPLICATE": (f"{_CHANNEL_API}:_STATE_DUPLICATE", "foms.areas.settlement.service.sync:STATE_DUPLICATE"),
    "_STATE_QUEUED": (f"{_CHANNEL_API}:_STATE_QUEUED", "foms.areas.settlement.service.sync:STATE_QUEUED"),
    "_STATE_UNAVAILABLE": (f"{_CHANNEL_API}:_STATE_UNAVAILABLE", "foms.areas.settlement.service.sync:STATE_UNAVAILABLE"),
    "_SYNC_AUDIT_SUFFIX": (f"{_CHANNEL_API}:_SYNC_AUDIT_SUFFIX", "foms.areas.settlement.service.sync:_AUDIT_SUFFIX"),
    # 채널 정산 내보내기
    "settlement_channel_export": (_EXPORT, _NEW_EXPORT),
    "ALL_EXPORT_KINDS": (f"{_EXPORT}:ALL_EXPORT_KINDS", f"{_NEW_EXPORT}_columns:ALL_EXPORT_KINDS"),
    "CSV_COLUMNS": (f"{_EXPORT}:CSV_COLUMNS", f"{_NEW_EXPORT}_columns:CSV_COLUMNS"),
    "CSV_KINDS": (f"{_EXPORT}:CSV_KINDS", f"{_NEW_EXPORT}_columns:EXPORT_KINDS"),
    "EXPORT_KINDS": (f"{_EXPORT}:EXPORT_KINDS", f"{_NEW_EXPORT}_columns:EXPORT_KINDS"),
    "FILTER_FIELDS": (f"{_EXPORT}:FILTER_FIELDS", f"{_NEW_EXPORT_QUERIES}:FILTER_FIELDS"),
    "SHEET_COLUMNS": (f"{_EXPORT}:SHEET_COLUMNS", f"{_NEW_EXPORT}_columns:SHEET_COLUMNS"),
    "SHEET_KINDS": (f"{_EXPORT}:SHEET_KINDS", f"{_NEW_EXPORT}_columns:SHEET_KINDS"),
    "_AXIS_FALLBACK": (f"{_EXPORT}:_AXIS_FALLBACK", f"{_NEW_EXPORT_QUERIES}:_AXIS_FALLBACK"),
    "_BASIS_AWARE": (f"{_EXPORT}:_BASIS_AWARE", f"{_NEW_EXPORT_QUERIES}:BASIS_AWARE"),
    "_BASIS_COLUMN": (f"{_EXPORT}:_BASIS_COLUMN", f"{_NEW_LEDGER_QUERIES}:BASIS_COLUMNS"),
    "_ENUM_MAPS": (f"{_EXPORT}:_ENUM_MAPS", f"{_NEW_COLUMNS}:ENUM_MAPS"),
    "_FILENAME_SLUG": (f"{_EXPORT}:_FILENAME_SLUG", f"{_NEW_EXPORT}:_FILENAME_SLUG"),
    "_MODELS": (f"{_EXPORT}:_MODELS", f"{_NEW_EXPORT_QUERIES}:_MODELS"),
    "_axis_expr": (f"{_EXPORT}:_axis_expr", f"{_NEW_EXPORT_QUERIES}:_axis_expr"),
    "build_export_rows": (f"{_EXPORT}:build_export_rows", f"{_NEW_EXPORT}:build_export_rows"),
    "csv_filename": (f"{_EXPORT}:csv_filename", f"{_NEW_EXPORT}:export_filename"),
    "effective_basis": (f"{_EXPORT}:effective_basis", f"{_NEW_EXPORT_QUERIES}:effective_basis"),
    "export_filename": (f"{_EXPORT}:export_filename", f"{_NEW_EXPORT}:export_filename"),
    "iter_csv_lines": (f"{_EXPORT}:iter_csv_lines", f"{_NEW_EXPORT}:iter_csv_lines"),
    "iter_settlement_csv": (f"{_EXPORT}:iter_settlement_csv", f"{_NEW_EXPORT}:iter_csv_lines"),
    "normalize_kind": (f"{_EXPORT}:normalize_kind", f"{_NEW_EXPORT}:normalize_kind"),
}

_PATCHES = {
    # 화면마다 따로 옮기므로 같은 함수라도 쓰는 화면별로 자리를 적는다.
    "aggregation.fetch_settlement_rows": (f"{_AGGREGATION}:fetch_settlement_rows",
                                          "foms.areas.settlement.queries.summary:fetch_order_rows"),
    "rows.fetch_settlement_rows": (f"{_ROWS}:fetch_settlement_rows",
                                   "foms.areas.settlement.queries.rows:fetch_order_rows"),
    "aggregation.project_settlement_sd": (f"{_SOURCE}:project_settlement_sd", f"{_NEW_ORDERS}:trim_doc"),
    "rows.project_settlement_sd": (f"{_SOURCE}:project_settlement_sd", f"{_NEW_ORDERS}:trim_doc"),
    "products.project_settlement_sd": (
        f"{_SOURCE}:project_settlement_sd", "foms.areas.settlement.queries.orders:trim_doc"),
    # 옛 주소 모듈과 새 view 모듈이 켤 때 가져다 둔 집계 함수 이름.
    "api.aggregate_settlement": ("foms.api.cs.settlement:aggregate_settlement",
                                 "foms.areas.settlement.routes.summary:summary_totals"),
    "api.list_settlement_rows": ("foms.api.cs.settlement:list_settlement_rows",
                                 "foms.areas.settlement.routes.summary:list_settlement_rows"),
    "api.aggregate_products": ("foms.api.cs.settlement:aggregate_products",
                               "foms.areas.settlement.routes.products:aggregate_products"),
    "lock_order_row": (f"{_DEDUCTION_SERVICE}:lock_order_row", f"{_NEW_DEDUCTION_QUERIES}:lock_order_row"),
    "deductions.datetime": (f"{_DEDUCTION_SERVICE}:datetime", "foms.core.clock:datetime"),
    "deductions.notify": ("foms.api.cs.settlement_deductions:notify_freelancer_deduction",
                          "foms.areas.settlement.routes.ledger:notify_freelancer_deduction"),
    "deductions.log": ("foms.api.cs.settlement_deductions:log_handled_exception",
                       "foms.areas.settlement.routes.ledger:log_handled_exception"),
    "_enqueue": (f"{_CHANNEL_API}:_enqueue", "foms.areas.settlement.service.sync:_enqueue"),
    # 옛 코드는 부를 때마다 큐 모듈에서 읽고, 새 코드는 켤 때 가져다 둔 이름을 읽는다.
    "enqueue_naver_settle_sync": ("foms.services.jobs.queue:enqueue_naver_settle_sync",
                                  "foms.areas.settlement.service.sync:enqueue_naver_settle_sync"),
}

_OLD_PRODUCTS_JS = (
    "js/settlement/products-core.js",
    "js/settlement/products-cards.js",
    "js/settlement/products-charts.js",
    "js/settlement/products-quality.js",
    "js/settlement/products.js",
)

_FILES = {
    # templates 아래 경로
    "PAGE_TEMPLATE": ("cs/settlement_dashboard.html", ""),
    "SHELL_TEMPLATE": ("cs/partials/settlement_dashboard_body.html", ""),
    "CHANNEL_TEMPLATE": ("cs/partials/settlement_channel_body.html", ""),
    "OPERATIONS_TEMPLATE": ("cs/partials/settlement_operations_body.html", ""),
    "PRODUCTS_TEMPLATE": ("cs/partials/settlement_products_body.html", ""),
    # static 아래 경로. 여러 개면 화면에 싣는 차례대로 적는다.
    "PAGE_STYLE": ("css/settlement/settlement-dashboard.css", "dist/settlement.css"),
    "PAGE_SCRIPT": ("js/settlement/dashboard.js", "dist/settlement.js"),
    "SUMMARY_CSS": ("css/settlement/settlement-dashboard.css", ""),
    "SUMMARY_JS": ("js/settlement/dashboard.js", ""),
    "CHANNEL_CSS": ("css/settlement/settlement-channel.css", ""),
    "CHANNEL_JS": ("js/settlement/channel.js", ""),
    # 권한이 있는 사람의 화면에만 실리는 파일.
    "CHANNEL_PAGE_STYLE": ("css/settlement/settlement-channel.css", "dist/settlement-channel.css"),
    "CHANNEL_PAGE_SCRIPT": ("js/settlement/channel.js", "dist/settlement-channel.js"),
    "OPERATIONS_CSS": ("css/settlement/settlement-operations.css", ""),
    "OPERATIONS_JS": ("js/settlement/operations.js", ""),
    "PRODUCTS_CSS": ("css/settlement/settlement-products.css", ""),
    "PRODUCTS_JS": (_OLD_PRODUCTS_JS, ()),
    # 제품별 탭을 움직이려고 화면이 싣는 스크립트. 새 화면은 탭을 모두 한 파일로 묶는다.
    "PRODUCTS_PAGE_SCRIPTS": (_OLD_PRODUCTS_JS, ("dist/settlement.js",)),
}

_TABLE = AreaPaths("settlement", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
