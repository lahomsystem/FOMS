# PTC §4.5 — `static/js/runtime` + `foms/services/common` inventory rationale

Controlling sources: `docs/plans/2026-04-16-strict-final-canonical-tree-physical-tree-code-convergence-plan.md` §4.5, `tests/contracts/runtime/test_ptc_physical_exactness.py`.

Contract: each listed file is either **keep** in place, **move** (not applied in this tranche — would require import churn), **merge**, or **explicit exception**.

## `static/js/runtime/` (§4.5.1)

| File | Decision | Rationale |
|------|----------|-----------|
| `blueprint-viewer-global.js` | keep | Cross-page blueprint viewer modal + ERP order-list bfcache reload after save. Extracted from `layout_scripts.html` (2026-07) for deferred load and idempotent binding. |
| `column-resizer.js` | keep | Shared ERP table column resize behavior used across templates. |
| `common_utils.js` | keep | Cross-page DOM/helpers shared by ERP shell. |
| `erp-mobile-shell.js` | keep | Mobile shell wiring for ERP layout. |
| `erp-shell.js` | keep | Canonical ERP shell fragment navigation/cache/prefetch runtime. Relocated from legacy `static/js/erp/runtime-shell.js` by the 2026-04-17 ERP Order cleanup/rename landing (commit `eaf5a444`). Referenced by `templates/partials/shared/layout_scripts.html` whenever `request.path` starts with `/erp/`. |
| `foms-shell-mode-boot.js` | keep | Early shell-mode boot (escape hatch). SSOT copy of the pre-paint inline block in `layout_head.html`; stamps `html[data-foms-shell]` from `localStorage.foms_shell_mode` so a manual desktop/split override wins over the CSS shell-selection matrix without a flash. Cross-context runtime primitive (mirrors `foms-theme-boot.js`). |
| `foms-theme-boot.js` | keep | Early theme boot (FOUC prevention) loaded from `layout_head.html` before paint. Cross-context runtime primitive. |
| `layout-head-init.js` | keep | Socket.IO loader init + ERP notification socket refresh hooks from `layout_head.html`. Cross-context runtime primitive. |
| `layout-scripts-chat.js` | keep | Global notification badge/panel + personal briefing board extracted from `layout_scripts.html` (2026-07). Single badge fetch SSOT. |
| `layout-scripts-core.js` | keep | Global immersive image viewer + stable `/api/files/view/` routing extracted from `layout_scripts.html` (2026-07). |
| `save-image.js` | keep | Shared canvas-to-PNG save for shipment, measurement and regional shipping image export; hands the PNG to the server when the tablet app is older than 0.4.3. |
| `script.js` | keep | Legacy shared runtime bootstrap hooks still referenced by templates. |
| `upload-progress.js` | keep | Shared upload progress UI for file flows. |

## `foms/services/common/` (§4.5.2)

| File | Decision | Rationale |
|------|----------|-----------|
| `__init__.py` | keep | Package marker. |
| `address_ai_ops_loader.py` | keep | Address AI ops loading shared by address pipelines. |
| `address_converter.py` | keep | Shared address normalization/conversion. |
| `business_calendar.py` | **explicit exception — keep** | `2026-04-13-foms-modular-monolith-rebaseline_SPEC.md` (enumerated item 16): `business_calendar` / `/calendar` 축은 별도 승인 전까지 구조 정리 범위 밖 — **keep in `foms/services/common/`** for this tranche. |
| `dashboard_cache.py` | keep | Dashboard micro-cache (Redis DTO slice) shared by orders/measurement/shipment/drawing/production/construction/CS dashboards. Landed in commit `bf70243d` ("feat: Dashboard micro-cache(Redis DTO slice) 및 DMC 문서·검증"). Cross-domain dashboard helper — correctly lives in `foms/services/common/`. |
| `ept_b7_profile.py` | keep | EPT B7 latency profile contract shared by ERP shell HTTP (`erp_shell_http.py`) and its domain test (`tests/domains/test_ept_b7_profile.py`). Landed with the ERP fast-page EPT shell/fragment/prefetch tranche (commit `9541bfd5`). |
| `erp_navigation_contract.py` | keep | Canonical ERP navigation contract (route → tab/fragment mapping) consumed by dashboards across orders/measurement/shipment/drawing/production/construction/CS. Cross-domain contract helper — belongs in `foms/services/common/`. Landed in commit `9541bfd5`. |
| `erp_shell_http.py` | keep | ERP shell fragment HTTP helper (ETag/cache/prefetch headers) shared by all ERP fragment endpoints. Paired with `ept_b7_profile.py`. Landed in commit `9541bfd5`. |
| `geocode_config.py` | keep | Shared geocode configuration. |
| `map_generator.py` | keep | Shared map generation helpers. |
| `partner_order_filter.py` | keep | Internal partner selection shared by the global header, order listing, ERP order dashboard and history; normalizes the preference and applies the indexed partner FK scope. Added with the approved 2026-10-29 partner-order-filter Spec. |
