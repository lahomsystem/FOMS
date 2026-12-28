"""옛 계산기 · 제품 설정 화면이 옛 스크립트를 싣는 차례와 이름.

새 화면은 이 파일들을 싣지 않으므로 옛 코드로만 돌린다(구역 시험 목록에 없다). 새 화면이 같은 일을 하는지는
``tests/frontend/estimate`` · ``tests/frontend/estimate_catalog`` 의 쌍둥이 시험이 본다. 옛 코드를 지울 때 함께 지운다.
"""
import json
import re


def test_wdcalculator_page_renders_inline_config_contract(wdcalculator_settings_env, login):
    """`/wdcalculator` must keep the inline config and shared.js load-order contract."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    categories_idx = body.index("var wdCalculatorCategories =")
    notes_idx = body.index("var wdNotesCategories =")
    shared_idx = body.index("js/wdcalculator/shared.js")
    unsaved_exit_guard_idx = body.index("js/wdcalculator/unsaved-exit-guard.js")
    layout_sync_wiring_idx = body.index("js/wdcalculator/layout-sync-wiring.js")
    composition_idx = body.index("js/wdcalculator/composition.js")
    estimate_lifecycle_idx = body.index("js/wdcalculator/estimate-lifecycle.js")
    spec_width_eval_idx = body.index("js/wdcalculator/spec-width-eval.js")
    primary_form_idx = body.index("js/wdcalculator/primary-form.js")
    pricing_core_idx = body.index("js/wdcalculator/pricing-core.js")
    dom_ready_idx = body.index("document.addEventListener('DOMContentLoaded'")
    categories_match = re.search(
        r"var wdCalculatorCategories = (.+?) \|\| \[\];",
        body,
        re.S,
    )
    notes_match = re.search(
        r"var wdNotesCategories = (.+?) \|\| \[\];",
        body,
        re.S,
    )

    assert (
        categories_idx
        < shared_idx
        < unsaved_exit_guard_idx
        < layout_sync_wiring_idx
        < composition_idx
        < estimate_lifecycle_idx
        < spec_width_eval_idx
        < primary_form_idx
        < pricing_core_idx
        < dom_ready_idx
    )
    for retired_src in (
        "js/wdcalculator/sidebar-estimates.js",
        "js/wdcalculator/search-results-load.js",
        "js/wdcalculator/render-estimates-list.js",
        "js/wdcalculator/reset-input-form-keep-customer.js",
        "js/wdcalculator/load-estimate-to-input-form.js",
        "js/wdcalculator/load-saved-estimate-to-form.js",
        "js/wdcalculator/save-estimate.js",
        "js/wdcalculator/add-estimate.js",
        "js/wdcalculator/estimate-list-events.js",
        "js/wdcalculator/refresh-after-save.js",
        "js/wdcalculator/estimate-mutation-bridge.js",
        "js/wdcalculator/url-bootstrap.js",
        "js/wdcalculator/order-match-ui.js",
        "js/wdcalculator/loading-state.js",
        "js/wdcalculator/current-database-estimate-id.js",
        "js/wdcalculator/products-state.js",
        "js/wdcalculator/editing-estimate-id.js",
        "js/wdcalculator/estimates-state.js",
        "js/wdcalculator/estimate-totals.js",
        "js/wdcalculator/current-estimate-math.js",
        "js/wdcalculator/calculation-resolvers.js",
        "js/wdcalculator/current-estimate-orchestration.js",
        "js/wdcalculator/total-estimates-display.js",
        "js/wdcalculator/coupon-shipping-wiring.js",
    ):
        assert retired_src not in body
    assert notes_idx < shared_idx
    assert categories_match is not None
    assert notes_match is not None
    categories_payload = json.loads(categories_match.group(1))
    notes_payload = json.loads(notes_match.group(1))
    assert categories_payload[0]["name"] == "기본 옵션"
    assert notes_payload[0]["name"] == "기본 비고"


def test_wdcalculator_page_keeps_totals_startup_terminal_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Totals/startup/terminal host wrapper must preserve startup-before-notes timing."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    coupon_search_render_host_bootstrap_init_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.initCouponSearchRenderHostBootstrap();"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )
    totals_startup_terminal_host_bootstrap_init_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.initTotalsStartupTerminalHostBootstrap();"
    )
    notes_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorNotesUiHostBootstrap.configure({"
    )
    notes_ui_host_bootstrap_init_idx = body.index(
        "WdCalculatorNotesUiHostBootstrap.initNotesUiHostBootstrap();"
    )
    load_initial_products_idx = body.index("loadInitialProducts();")
    estimate_mutation_bridge_config_idx = body.index("WdCalculatorEstimateMutationBridge.configure({")

    assert "WdCalculatorTotalEstimatesDisplay.configure({" not in body
    assert "WdCalculatorStartupInit.configure({" not in body
    assert "WdCalculatorTerminalInit.configure({" not in body
    assert "initStartupInteractions();" not in body
    assert "bindProductSelect();" not in body
    assert "initBaseComponentsLiveInteractions();" not in body
    assert "initAddOptionButton();" not in body
    assert "initCalculateButton();" not in body
    assert "initSearchResultsLoadBridge();" not in body
    assert "bindOrderMatchButtons();" not in body
    assert "initCouponShippingWiring();" not in body
    assert "console.warn('카테고리 데이터가 없습니다. 제품 설정에서 추가 옵션을 등록해주세요.');" not in body
    assert "loadProducts();" not in body
    assert "ensureBaseComponentsUI();" not in body
    assert "WdCalculatorTotalsStartupTerminalBootstrap.configure({" not in body
    assert "WdCalculatorTotalsStartupTerminalBootstrap.initTotalsStartupTerminalBootstrap();" not in body
    assert "WdCalculatorNotesUiBootstrap.configure({" not in body
    assert "WdCalculatorNotesUiBootstrap.initNotesUiBootstrap();" not in body
    assert (
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({\n        totalsStartupTerminalBootstrap: WdCalculatorTotalsStartupTerminalBootstrap,\n        totalEstimatesDisplay: WdCalculatorTotalEstimatesDisplay,\n        startupInit: WdCalculatorStartupInit,\n        terminalInit: WdCalculatorTerminalInit,\n        getEstimates,\n        getEditingEstimateId,\n        getCouponValue,"
        in body
    )
    assert "initCouponShippingWiring,\n        loadProducts,\n        ensureBaseComponentsUI," in body
    assert (
        coupon_search_render_host_bootstrap_init_idx
        < totals_startup_terminal_host_bootstrap_config_idx
        < totals_startup_terminal_host_bootstrap_init_idx
        < notes_ui_host_bootstrap_config_idx
        < notes_ui_host_bootstrap_init_idx
        < load_initial_products_idx
        < estimate_mutation_bridge_config_idx
    )


def test_wdcalculator_page_keeps_estimates_early_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Host head shell must preserve estimates seed + early bootstrap ordering."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    estimates_alias_idx = body.index(
        "const {\n        getEstimates,\n        getEstimatesLength,\n        setEstimates,\n    } = WdCalculatorEstimatesState;"
    )
    estimates_early_host_bootstrap_config_idx = body.index(
        "WdCalculatorEstimatesEarlyHostBootstrap.configure({"
    )
    estimates_early_host_bootstrap_init_idx = body.index(
        "WdCalculatorEstimatesEarlyHostBootstrap.initEstimatesEarlyHostBootstrap();"
    )
    current_estimate_alias_idx = body.index(
        "const {\n        calculateEstimate,\n        collectCurrentEstimate,\n    } = WdCalculatorCurrentEstimateOrchestration;"
    )

    assert "WdCalculatorEstimatesState.configure({" not in body
    assert "WdCalculatorEarlyBootstrap.configure({" not in body
    assert "WdCalculatorEarlyBootstrap.initEarlyBootstrap();" not in body
    assert "WdCalculatorUnsavedExitGuard.configure({" not in body
    assert "WdCalculatorUnsavedExitGuard.initUnsavedExitGuard();" not in body
    assert "WdCalculatorLayoutSyncWiring.configure({" not in body
    assert "WdCalculatorLayoutSyncWiring.initLayoutSyncWiring();" not in body
    assert "WdCalculatorEstimatesEarlyBootstrap.configure({" not in body
    assert "WdCalculatorEstimatesEarlyBootstrap.initEstimatesEarlyBootstrap();" not in body
    assert (
        "WdCalculatorEstimatesEarlyHostBootstrap.configure({\n        estimatesEarlyBootstrap: WdCalculatorEstimatesEarlyBootstrap,\n        estimatesState: WdCalculatorEstimatesState,\n        earlyBootstrap: WdCalculatorEarlyBootstrap,\n        unsavedExitGuard: WdCalculatorUnsavedExitGuard,\n        layoutSyncWiring: WdCalculatorLayoutSyncWiring,\n        initialEstimates: [],\n        getEstimates,"
        in body
    )
    assert (
        estimates_alias_idx
        < estimates_early_host_bootstrap_config_idx
        < estimates_early_host_bootstrap_init_idx
        < current_estimate_alias_idx
    )


def test_wdcalculator_page_keeps_post_mutation_ui_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Post-mutation UI host shell must preserve late bootstrap ordering plus initial base UI render."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    estimate_mutation_bridge_init_idx = body.index(
        "WdCalculatorEstimateMutationBridge.initEstimateMutationBridge();"
    )
    post_mutation_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.configure({"
    )
    post_mutation_ui_host_bootstrap_init_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.initPostMutationUiHostBootstrap();"
    )

    assert "WdCalculatorLateBootstrap.configure({" not in body
    assert "WdCalculatorLateBootstrap.initLateBootstrap();" not in body
    assert "WdCalculatorSidebarBootstrap.configure({" not in body
    assert "WdCalculatorSidebarBootstrap.initSidebarBootstrap();" not in body
    assert "const loadSidebarEstimates = sidebarEstimatesApi.loadSidebarEstimates;" not in body
    assert "WdCalculatorRefreshAfterSave.configure({" not in body
    assert "WdCalculatorUrlBootstrap.configure({" not in body
    assert "initUrlBootstrap();" not in body
    assert "renderInitialBaseComponentsUi();" not in body
    assert "WdCalculatorPostMutationUiBootstrap.configure({" not in body
    assert "WdCalculatorPostMutationUiBootstrap.initPostMutationUiBootstrap();" not in body
    assert (
        "WdCalculatorPostMutationUiHostBootstrap.configure({\n        postMutationUiBootstrap: WdCalculatorPostMutationUiBootstrap,\n        lateBootstrap: WdCalculatorLateBootstrap,\n        sidebarBootstrap: WdCalculatorSidebarBootstrap,\n        refreshAfterSave: WdCalculatorRefreshAfterSave,\n        urlBootstrap: WdCalculatorUrlBootstrap,\n        initSidebarEstimates: window.initWdCalculatorSidebarEstimates,\n        loadEstimateToForm: loadSavedEstimateToForm,"
        in body
    )
    assert "resetInputFormToNewEstimate," in body
    assert "setTimeoutImpl: setTimeout,\n        renderInitialBaseComponentsUi," in body
    assert (
        estimate_mutation_bridge_init_idx
        < post_mutation_ui_host_bootstrap_config_idx
        < post_mutation_ui_host_bootstrap_init_idx
    )


def test_wdcalculator_page_keeps_estimate_mutation_bridge_shell_contract(
    wdcalculator_settings_env, login
):
    """Estimate-mutation bridge shell must preserve reset/load/add/list/save configure+init ordering."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    load_initial_products_idx = body.index("loadInitialProducts();")
    estimate_mutation_bridge_config_idx = body.index("WdCalculatorEstimateMutationBridge.configure({")
    estimate_mutation_bridge_init_idx = body.index(
        "WdCalculatorEstimateMutationBridge.initEstimateMutationBridge();"
    )
    post_mutation_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.configure({"
    )

    assert "WdCalculatorResetInputFormKeepCustomer.configure({" not in body
    assert "WdCalculatorLoadEstimateToInputForm.configure({" not in body
    assert "WdCalculatorLoadSavedEstimateToForm.configure({" not in body
    assert "WdCalculatorAddEstimate.configure({" not in body
    assert "WdCalculatorEstimateListEvents.configure({" not in body
    assert "WdCalculatorSaveEstimate.configure({" not in body
    assert "initAddEstimateButton();" not in body
    assert "initEstimateListEvents();" not in body
    assert "initSaveEstimateButton();" not in body
    assert (
        "WdCalculatorEstimateMutationBridge.configure({\n        resetFormModule: WdCalculatorResetInputFormKeepCustomer,\n        loadInputModule: WdCalculatorLoadEstimateToInputForm,\n        loadSavedModule: WdCalculatorLoadSavedEstimateToForm,\n        addEstimateModule: WdCalculatorAddEstimate,\n        listEventsModule: WdCalculatorEstimateListEvents,\n        saveEstimateModule: WdCalculatorSaveEstimate,"
        in body
    )
    assert "setEditingEstimateId,\n        getEstimatesLength," in body
    assert "setLoadingState,\n        getEditingEstimateId," in body
    assert "setCurrentDatabaseEstimateId,\n        setEstimates," in body
    assert "collectCurrentEstimate,\n        resetInputFormKeepCustomerName,\n        resetInputFormToNewEstimate," in body
    assert "getLoadingState,\n        loadEstimateToInputForm," in body
    assert "getCurrentDatabaseEstimateId,\n        collectNotes," in body
    assert (
        load_initial_products_idx
        < estimate_mutation_bridge_config_idx
        < estimate_mutation_bridge_init_idx
        < post_mutation_ui_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_products_editing_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Products/editing host shell must preserve state seed ordering while delegating to the seed helper."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    products_alias_idx = body.index(
        "const {\n        getProducts,\n        setProducts,\n    } = WdCalculatorProductsState;"
    )
    editing_alias_idx = body.index(
        "const {\n        getEditingEstimateId,\n        setEditingEstimateId,\n    } = WdCalculatorEditingEstimateId;"
    )
    products_editing_host_bootstrap_config_idx = body.index(
        "WdCalculatorProductsEditingHostBootstrap.configure({"
    )
    products_editing_host_bootstrap_init_idx = body.index(
        "WdCalculatorProductsEditingHostBootstrap.initProductsEditingHostBootstrap();"
    )
    primary_ui_bootstrap_config_idx = body.index("WdCalculatorPrimaryUiBootstrap.configure({")

    assert "WdCalculatorProductsState.configure({" not in body
    assert "WdCalculatorEditingEstimateId.configure({" not in body
    assert "WdCalculatorProductsEditingBootstrap.configure({" not in body
    assert "WdCalculatorProductsEditingBootstrap.initProductsEditingBootstrap();" not in body
    assert (
        "WdCalculatorProductsEditingHostBootstrap.configure({\n        productsEditingBootstrap: WdCalculatorProductsEditingBootstrap,\n        productsState: WdCalculatorProductsState,\n        editingEstimateIdState: WdCalculatorEditingEstimateId,\n        initialProducts: [],\n        initialEditingEstimateId: null,"
        in body
    )
    assert (
        products_alias_idx
        < editing_alias_idx
        < products_editing_host_bootstrap_config_idx
        < products_editing_host_bootstrap_init_idx
        < primary_ui_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_primary_ui_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Primary UI configure/destructure bridge should stay in the primary-ui bootstrap shell."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    products_editing_host_bootstrap_init_idx = body.index(
        "WdCalculatorProductsEditingHostBootstrap.initProductsEditingHostBootstrap();"
    )
    primary_ui_bootstrap_config_idx = body.index("WdCalculatorPrimaryUiBootstrap.configure({")
    primary_ui_bootstrap_init_idx = body.index(
        "WdCalculatorPrimaryUiBootstrap.initPrimaryUiBootstrap();"
    )
    current_estimate_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")

    assert "WdCalculatorBaseComponentsUI.configure({" not in body
    assert "WdCalculatorCouponDisplayHelpers.configure({" not in body
    assert "WdCalculatorAdditionalOptionsUI.configure({" not in body
    assert (
        "WdCalculatorPrimaryUiBootstrap.configure({\n        baseComponentsUi: WdCalculatorBaseComponentsUI,\n        couponDisplayHelpers: WdCalculatorCouponDisplayHelpers,\n        additionalOptionsUi: WdCalculatorAdditionalOptionsUI,\n        getProducts,\n        getCalculateEstimate: () => calculateEstimate,\n        defaultCouponValue: DEFAULT_COUPON_VALUE,\n        getCategories: () => wdCalculatorCategories,"
        in body
    )
    assert "readAdditionalOptionRowsFromUI,\n    } = WdCalculatorPrimaryUiBootstrap.initPrimaryUiBootstrap();" in body
    assert (
        products_editing_host_bootstrap_init_idx
        < primary_ui_bootstrap_config_idx
        < primary_ui_bootstrap_init_idx
        < current_estimate_config_idx
    )


def test_wdcalculator_page_keeps_catalog_buttons_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Catalog/button host shell should preserve the catalog-buttons bootstrap configure trio."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    current_estimate_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")
    catalog_buttons_host_bootstrap_config_idx = body.index(
        "WdCalculatorCatalogButtonsHostBootstrap.configure({"
    )
    catalog_buttons_host_bootstrap_init_idx = body.index(
        "WdCalculatorCatalogButtonsHostBootstrap.initCatalogButtonsHostBootstrap();"
    )
    coupon_search_render_host_bootstrap_config_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({"
    )

    assert "WdCalculatorAddOptionButton.configure({" not in body
    assert "WdCalculatorCalculateButton.configure({" not in body
    assert "WdCalculatorProductCatalogUI.configure({" not in body
    assert "WdCalculatorCatalogButtonsBootstrap.configure({" not in body
    assert "WdCalculatorCatalogButtonsBootstrap.initCatalogButtonsBootstrap();" not in body
    assert (
        "WdCalculatorCatalogButtonsHostBootstrap.configure({\n        catalogButtonsBootstrap: WdCalculatorCatalogButtonsBootstrap,\n        addOptionButton: WdCalculatorAddOptionButton,\n        calculateButton: WdCalculatorCalculateButton,\n        productCatalogUi: WdCalculatorProductCatalogUI,\n        documentRef: document,\n        appendAdditionalOptionRow,\n        calculateEstimate,\n        getProducts,\n        setProducts,\n        getCalculateEstimate: () => calculateEstimate,\n        updateBaseProductSelectOptions,\n        ensureBaseComponentsUI,"
        in body
    )
    assert (
        current_estimate_config_idx
        < catalog_buttons_host_bootstrap_config_idx
        < catalog_buttons_host_bootstrap_init_idx
        < coupon_search_render_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_coupon_search_render_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Coupon/search/render host wrapper should stay as the single host shell entrypoint."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    catalog_buttons_host_bootstrap_init_idx = body.index(
        "WdCalculatorCatalogButtonsHostBootstrap.initCatalogButtonsHostBootstrap();"
    )
    coupon_search_render_host_bootstrap_config_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({"
    )
    coupon_search_render_host_bootstrap_init_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.initCouponSearchRenderHostBootstrap();"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )

    assert "WdCalculatorCouponShippingWiring.configure({" not in body
    assert "WdCalculatorSearchResultsLoad.configure({" not in body
    assert "WdCalculatorRenderEstimatesList.configure({" not in body
    assert "WdCalculatorCouponSearchRenderBootstrap.configure({" not in body
    assert "WdCalculatorCouponSearchRenderBootstrap.initCouponSearchRenderBootstrap();" not in body
    assert (
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({\n        couponSearchRenderBootstrap: WdCalculatorCouponSearchRenderBootstrap,\n        couponShippingWiring: WdCalculatorCouponShippingWiring,\n        searchResultsLoad: WdCalculatorSearchResultsLoad,\n        renderEstimatesList: WdCalculatorRenderEstimatesList,\n        defaultCouponValue: DEFAULT_COUPON_VALUE,\n        getEstimates,\n        calculateEstimate,\n        calculateTotalEstimates,\n        getCouponValue,\n        formatNumber,\n        loadEstimateToForm: loadSavedEstimateToForm,\n        escapeHtml,\n        formatNotesText: WdCalculatorNotesUI.formatNotesText,\n        onRenderComplete: calculateTotalEstimates,\n        getProducts,"
        in body
    )
    assert (
        catalog_buttons_host_bootstrap_init_idx
        < coupon_search_render_host_bootstrap_config_idx
        < coupon_search_render_host_bootstrap_init_idx
        < totals_startup_terminal_host_bootstrap_config_idx
    )


def test_wdcalculator_calculator_page_includes_category_picker_assets(wdcalculator_settings_env, login):
    """계산기 페이지는 카테고리 2단 피커 자산(js/css)을 로드해야 한다."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "js/wdcalculator/category-picker.js" in body
    assert "css/wdcalculator/category-picker.css" in body
    # primary-form(셀렉트 생성) 이후 category-picker(셀렉트 enhance)가 로드돼야 한다.
    assert body.index("js/wdcalculator/primary-form.js") < body.index(
        "js/wdcalculator/category-picker.js"
    )


def test_product_settings_loads_spec_presets_script_deferred(wdcalculator_settings_env, login):
    """전용 프리셋 JS가 defer로 로드된다(렌더 차단 금지, 가드 G1)."""
    client = login

    response = client.get("/wdcalculator/product-settings")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "js/wdcalculator/spec-presets-settings.js" in body
    match = re.search(
        r"<script[^>]*js/wdcalculator/spec-presets-settings\.js[^>]*>",
        body,
    )
    assert match is not None
    assert "defer" in match.group(0)


def test_wdcalculator_page_wires_full_reset_and_unit_price_toggle(wdcalculator_settings_env, login):
    """옛 화면의 본문 스크립트가 저장 뒤 비우기와 단가 보기 단추를 잇는다."""
    body = login.get("/wdcalculator").get_data(as_text=True)
    assert "resetInputFormToNewEstimate" in body
    assert "initWdCalculatorUnitPriceMetaToggle" in body
    assert "WdCalculatorUnitPriceMeta" in body
