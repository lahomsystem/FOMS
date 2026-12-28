"""도면 마법사 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_wizard.routes import assets, page, pending, presets, state

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_drawing_wizard.api_get_drawing_wizard_asset_raw": assets.api_get_drawing_wizard_asset_raw,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_asset": assets.api_post_drawing_wizard_asset,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_import_attachment": assets.api_post_drawing_wizard_import_attachment,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_sheet_png": assets.api_post_drawing_wizard_sheet_png,
    "erp_drawing_workbench.erp_drawing_workbench_wizard": page.erp_drawing_workbench_wizard,
    "erp_orders_drawing_wizard.api_delete_drawing_wizard_pending": pending.api_delete_drawing_wizard_pending,
    "erp_orders_drawing_wizard.api_get_drawing_wizard_pending": pending.api_get_drawing_wizard_pending,
    "erp_orders_drawing_wizard.api_get_drawing_wizard_version_content": pending.api_get_drawing_wizard_version_content,
    "erp_orders_drawing_wizard.api_get_drawing_wizard_versions": pending.api_get_drawing_wizard_versions,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_transfer_pending": pending.api_post_drawing_wizard_transfer_pending,
    "erp_orders_drawing_wizard.api_get_drawing_wizard_bom_rules": presets.api_get_drawing_wizard_bom_rules,
    "erp_orders_drawing_wizard.api_get_drawing_wizard_presets": presets.api_get_drawing_wizard_presets,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_bom_rules": presets.api_post_drawing_wizard_bom_rules,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_part_memory": presets.api_post_drawing_wizard_part_memory,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_part_memory_match": presets.api_post_drawing_wizard_part_memory_match,
    "erp_orders_drawing_wizard.api_post_drawing_wizard_presets": presets.api_post_drawing_wizard_presets,
    "erp_orders_drawing_wizard.api_get_drawing_wizard": state.api_get_drawing_wizard,
    "erp_orders_drawing_wizard.api_put_drawing_wizard": state.api_put_drawing_wizard,
}
