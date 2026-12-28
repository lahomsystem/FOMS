"""생산 자재 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.production"
_BASE = "foms.areas.production_base.service"
_NEW = "foms.areas.production_materials.service"

#: 이름마다 (옛 자리, 새 자리).
PATHS = AreaPaths(
    area="production_materials",
    code={
        "materials": (f"{_OLD}.materials", f"{_BASE}.materials"),
        "sheet_labels": (f"{_OLD}.materials_label:sheet_labels", "foms.areas.production_materials.queries.materials_label:sheet_labels"),
        "materials_stats": (f"{_OLD}.materials_stats", f"{_NEW}.materials_stats"),
        "product_family": (f"{_OLD}.product_family", f"{_NEW}.product_family"),
    },
    patches={},
    files={
        "admin_script": ("foms-production-materials-admin.js", "dist/production-materials.js"),
        "admin_style": ("materials-admin.css", "dist/production-materials.css"),
        "stats_script": ("foms-production-materials-stats.js", "dist/production-materials-stats.js"),
        "stats_style": ("materials-stats.css", "dist/production-materials-stats.css"),
    },
)
