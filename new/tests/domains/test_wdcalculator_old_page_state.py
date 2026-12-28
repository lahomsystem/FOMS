"""옛 계산기 화면이 값을 드는 옛 스크립트를 잇는 자리. ``test_wdcalculator_old_page_scripts.py`` 와 같이 옛 코드로만 돌린다."""


def test_wdcalculator_page_keeps_saved_estimate_alias_wiring_contract(
    wdcalculator_settings_env, login
):
    """Saved-estimate loader wiring must stay direct and avoid wrapper/TDZ regressions."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    total_estimates_alias_idx = body.index(
        "const { calculateTotalEstimates } = WdCalculatorTotalEstimatesDisplay;"
    )
    coupon_search_render_host_bootstrap_config_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({"
    )
    load_saved_alias_idx = body.index(
        "const { loadEstimateToForm: loadSavedEstimateToForm } = WdCalculatorLoadSavedEstimateToForm;"
    )
    coupon_search_render_host_bootstrap_init_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.initCouponSearchRenderHostBootstrap();"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )

    assert "function loadEstimateToForm(estimate)" not in body
    assert body.count("loadEstimateToForm: loadSavedEstimateToForm,") == 2
    assert total_estimates_alias_idx < coupon_search_render_host_bootstrap_config_idx
    assert (
        load_saved_alias_idx
        < coupon_search_render_host_bootstrap_config_idx
        < coupon_search_render_host_bootstrap_init_idx
        < totals_startup_terminal_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_current_estimate_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Current-estimate orchestration helper must replace inline calculate/collect bodies."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    orchestration_alias_idx = body.index(
        "const {\n        calculateEstimate,\n        collectCurrentEstimate,\n    } = WdCalculatorCurrentEstimateOrchestration;"
    )
    notes_collect_alias_idx = body.index("const { collectNotes } = WdCalculatorNotesUI;")
    orchestration_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")
    catalog_buttons_host_bootstrap_config_idx = body.index(
        "WdCalculatorCatalogButtonsHostBootstrap.configure({"
    )
    estimate_mutation_bridge_config_idx = body.index("WdCalculatorEstimateMutationBridge.configure({")
    post_mutation_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.configure({"
    )

    assert "function calculateEstimate()" not in body
    assert "function collectCurrentEstimate()" not in body
    assert notes_collect_alias_idx < orchestration_config_idx
    assert (
        orchestration_alias_idx
        < orchestration_config_idx
        < catalog_buttons_host_bootstrap_config_idx
    )
    assert (
        orchestration_config_idx
        < estimate_mutation_bridge_config_idx
        < post_mutation_ui_host_bootstrap_config_idx
    )
    assert "collectCurrentEstimate,\n        resetInputFormKeepCustomerName,\n        resetInputFormToNewEstimate," in body
    assert "getCurrentDatabaseEstimateId,\n        collectNotes,\n        getCouponValue," in body


def test_wdcalculator_page_keeps_loading_state_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Loading-state helper must replace raw host loading flag storage."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    loading_alias_idx = body.index(
        "const {\n        getLoadingState,\n        setLoadingState,\n    } = WdCalculatorLoadingState;"
    )
    loading_database_host_bootstrap_config_idx = body.index(
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )

    assert "let isLoadingEstimate = false;" not in body
    assert "WdCalculatorLoadingState.configure({" not in body
    assert (
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({\n        loadingDatabaseBootstrap: WdCalculatorLoadingDatabaseBootstrap,\n        loadingState: WdCalculatorLoadingState,\n        currentDatabaseEstimateIdState: WdCalculatorCurrentDatabaseEstimateId,\n        initialLoadingValue: false,\n        initialCurrentDatabaseEstimateId: null,"
        in body
    )
    assert "setLoadingState,\n        getEditingEstimateId" in body
    assert "getLoadingState,\n        loadEstimateToInputForm" in body
    assert (
        loading_alias_idx
        < loading_database_host_bootstrap_config_idx
        < totals_startup_terminal_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_current_database_estimate_id_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Current DB estimate id helper must replace raw host scalar storage."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    current_db_alias_idx = body.index(
        "const {\n        getCurrentDatabaseEstimateId,\n        setCurrentDatabaseEstimateId,\n    } = WdCalculatorCurrentDatabaseEstimateId;"
    )
    loading_database_host_bootstrap_config_idx = body.index(
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )

    assert "let currentDatabaseEstimateId = null;" not in body
    assert "WdCalculatorCurrentDatabaseEstimateId.configure({" not in body
    assert (
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({\n        loadingDatabaseBootstrap: WdCalculatorLoadingDatabaseBootstrap,\n        loadingState: WdCalculatorLoadingState,\n        currentDatabaseEstimateIdState: WdCalculatorCurrentDatabaseEstimateId,\n        initialLoadingValue: false,\n        initialCurrentDatabaseEstimateId: null,"
        in body
    )
    assert "setCurrentDatabaseEstimateId,\n        setEstimates" in body
    assert "getCurrentDatabaseEstimateId,\n        collectNotes,\n        getCouponValue," in body
    assert (
        current_db_alias_idx
        < loading_database_host_bootstrap_config_idx
        < totals_startup_terminal_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_products_state_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Products-state helper must replace raw host products storage."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    products_alias_idx = body.index(
        "const {\n        getProducts,\n        setProducts,\n    } = WdCalculatorProductsState;"
    )
    products_host_bootstrap_config_idx = body.index(
        "WdCalculatorProductsEditingHostBootstrap.configure({"
    )
    primary_ui_bootstrap_config_idx = body.index("WdCalculatorPrimaryUiBootstrap.configure({")
    current_estimate_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")
    catalog_buttons_host_bootstrap_config_idx = body.index(
        "WdCalculatorCatalogButtonsHostBootstrap.configure({"
    )
    post_mutation_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.configure({"
    )

    assert "let products = [];" not in body
    assert "WdCalculatorProductsState.configure({" not in body
    assert "WdCalculatorProductsEditingBootstrap.configure({" not in body
    assert (
        "WdCalculatorProductsEditingHostBootstrap.configure({\n        productsEditingBootstrap: WdCalculatorProductsEditingBootstrap,\n        productsState: WdCalculatorProductsState,\n        editingEstimateIdState: WdCalculatorEditingEstimateId,\n        initialProducts: [],\n        initialEditingEstimateId: null,"
        in body
    )
    assert (
        "WdCalculatorPrimaryUiBootstrap.configure({\n        baseComponentsUi: WdCalculatorBaseComponentsUI,\n        couponDisplayHelpers: WdCalculatorCouponDisplayHelpers,\n        additionalOptionsUi: WdCalculatorAdditionalOptionsUI,\n        getProducts,"
        in body
    )
    assert "WdCalculatorCurrentEstimateOrchestration.configure({\n        getProducts," in body
    assert (
        "WdCalculatorCatalogButtonsHostBootstrap.configure({\n        catalogButtonsBootstrap: WdCalculatorCatalogButtonsBootstrap,\n        addOptionButton: WdCalculatorAddOptionButton,\n        calculateButton: WdCalculatorCalculateButton,\n        productCatalogUi: WdCalculatorProductCatalogUI,\n        documentRef: document,\n        appendAdditionalOptionRow,\n        calculateEstimate,\n        getProducts,\n        setProducts,"
        in body
    )
    assert "renderEstimatesList,\n        getProducts," in body
    assert (
        products_alias_idx
        < products_host_bootstrap_config_idx
        < primary_ui_bootstrap_config_idx
        < current_estimate_config_idx
        < catalog_buttons_host_bootstrap_config_idx
        < post_mutation_ui_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_editing_estimate_id_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Editing estimate id helper must replace raw host scalar storage."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    editing_alias_idx = body.index(
        "const {\n        getEditingEstimateId,\n        setEditingEstimateId,\n    } = WdCalculatorEditingEstimateId;"
    )
    products_editing_host_bootstrap_config_idx = body.index(
        "WdCalculatorProductsEditingHostBootstrap.configure({"
    )
    current_estimate_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )
    estimate_mutation_bridge_config_idx = body.index("WdCalculatorEstimateMutationBridge.configure({")

    assert "let editingEstimateId = null;" not in body
    assert "WdCalculatorEditingEstimateId.configure({" not in body
    assert "WdCalculatorProductsEditingBootstrap.configure({" not in body
    assert (
        "WdCalculatorProductsEditingHostBootstrap.configure({\n        productsEditingBootstrap: WdCalculatorProductsEditingBootstrap,\n        productsState: WdCalculatorProductsState,\n        editingEstimateIdState: WdCalculatorEditingEstimateId,\n        initialProducts: [],\n        initialEditingEstimateId: null,"
        in body
    )
    assert "WdCalculatorCurrentEstimateOrchestration.configure({\n        getProducts,\n        getEditingEstimateId," in body
    assert (
        "WdCalculatorEstimateMutationBridge.configure({\n        resetFormModule: WdCalculatorResetInputFormKeepCustomer,"
        in body
    )
    assert (
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({\n        totalsStartupTerminalBootstrap: WdCalculatorTotalsStartupTerminalBootstrap,\n        totalEstimatesDisplay: WdCalculatorTotalEstimatesDisplay,\n        startupInit: WdCalculatorStartupInit,\n        terminalInit: WdCalculatorTerminalInit,\n        getEstimates,\n        getEditingEstimateId,"
        in body
    )
    assert "setEditingEstimateId,\n        getEstimatesLength," in body
    assert "setLoadingState,\n        getEditingEstimateId," in body
    assert "getEditingEstimateId,\n        getEstimates,\n        normalizeId," in body
    assert "collectCurrentEstimate,\n        resetInputFormKeepCustomerName,\n        resetInputFormToNewEstimate," in body
    assert (
        editing_alias_idx
        < products_editing_host_bootstrap_config_idx
        < current_estimate_config_idx
        < totals_startup_terminal_host_bootstrap_config_idx
        < estimate_mutation_bridge_config_idx
    )


def test_wdcalculator_page_keeps_estimates_state_helper_wiring_contract(
    wdcalculator_settings_env, login
):
    """Estimates-state helper must replace raw host estimates storage."""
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
    current_estimate_config_idx = body.index("WdCalculatorCurrentEstimateOrchestration.configure({")
    coupon_search_render_host_bootstrap_config_idx = body.index(
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )
    estimate_mutation_bridge_config_idx = body.index("WdCalculatorEstimateMutationBridge.configure({")
    post_mutation_ui_host_bootstrap_config_idx = body.index(
        "WdCalculatorPostMutationUiHostBootstrap.configure({"
    )

    assert "let estimates = [];" not in body
    assert "WdCalculatorEstimatesState.configure({" not in body
    assert "WdCalculatorEarlyBootstrap.configure({" not in body
    assert "WdCalculatorEstimatesEarlyBootstrap.configure({" not in body
    assert (
        "WdCalculatorEstimatesEarlyHostBootstrap.configure({\n        estimatesEarlyBootstrap: WdCalculatorEstimatesEarlyBootstrap,\n        estimatesState: WdCalculatorEstimatesState,\n        earlyBootstrap: WdCalculatorEarlyBootstrap,\n        unsavedExitGuard: WdCalculatorUnsavedExitGuard,\n        layoutSyncWiring: WdCalculatorLayoutSyncWiring,\n        initialEstimates: [],\n        getEstimates,"
        in body
    )
    assert (
        "WdCalculatorCurrentEstimateOrchestration.configure({\n        getProducts,\n        getEditingEstimateId,\n        getEstimates,"
        in body
    )
    assert (
        "WdCalculatorCouponSearchRenderHostBootstrap.configure({\n        couponSearchRenderBootstrap: WdCalculatorCouponSearchRenderBootstrap,\n        couponShippingWiring: WdCalculatorCouponShippingWiring,\n        searchResultsLoad: WdCalculatorSearchResultsLoad,\n        renderEstimatesList: WdCalculatorRenderEstimatesList,\n        defaultCouponValue: DEFAULT_COUPON_VALUE,\n        getEstimates,\n        calculateEstimate,\n        calculateTotalEstimates,\n        getCouponValue,\n        formatNumber,\n        loadEstimateToForm: loadSavedEstimateToForm,\n        escapeHtml,\n        formatNotesText: WdCalculatorNotesUI.formatNotesText,\n        onRenderComplete: calculateTotalEstimates,\n        getProducts,"
        in body
    )
    assert (
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({\n        totalsStartupTerminalBootstrap: WdCalculatorTotalsStartupTerminalBootstrap,\n        totalEstimatesDisplay: WdCalculatorTotalEstimatesDisplay,\n        startupInit: WdCalculatorStartupInit,\n        terminalInit: WdCalculatorTerminalInit,\n        getEstimates,"
        in body
    )
    assert (
        "WdCalculatorEstimateMutationBridge.configure({\n        resetFormModule: WdCalculatorResetInputFormKeepCustomer,"
        in body
    )
    assert "setEditingEstimateId,\n        getEstimatesLength," in body
    assert "setLoadingState,\n        getEditingEstimateId,\n        getEstimates," in body
    assert "setCurrentDatabaseEstimateId,\n        setEstimates," in body
    assert "getEditingEstimateId,\n        getEstimates,\n        normalizeId," in body
    assert "getLoadingState,\n        loadEstimateToInputForm," in body
    assert "getCurrentDatabaseEstimateId,\n        collectNotes," in body
    assert "formatNumber,\n        setEstimates," in body
    assert (
        estimates_alias_idx
        < estimates_early_host_bootstrap_config_idx
        < current_estimate_config_idx
        < coupon_search_render_host_bootstrap_config_idx
        < totals_startup_terminal_host_bootstrap_config_idx
        < estimate_mutation_bridge_config_idx
        < post_mutation_ui_host_bootstrap_config_idx
    )


def test_wdcalculator_page_keeps_notes_ui_host_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Notes UI host shell must replace the direct notes init call without reordering product load."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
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

    assert "WdCalculatorNotesUI.initNotesUi();" not in body
    assert "WdCalculatorNotesUiBootstrap.configure({" not in body
    assert "WdCalculatorNotesUiBootstrap.initNotesUiBootstrap();" not in body
    assert (
        "WdCalculatorNotesUiHostBootstrap.configure({\n        notesUiBootstrap: WdCalculatorNotesUiBootstrap,\n        notesUi: WdCalculatorNotesUI,"
        in body
    )
    assert (
        totals_startup_terminal_host_bootstrap_init_idx
        < notes_ui_host_bootstrap_config_idx
        < notes_ui_host_bootstrap_init_idx
        < load_initial_products_idx
    )


def test_wdcalculator_page_keeps_loading_database_bootstrap_shell_contract(
    wdcalculator_settings_env, login
):
    """Loading/database host shell must preserve state seed ordering while delegating to the seed helper."""
    client = login

    response = client.get("/wdcalculator")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    loading_alias_idx = body.index(
        "const {\n        getLoadingState,\n        setLoadingState,\n    } = WdCalculatorLoadingState;"
    )
    current_db_alias_idx = body.index(
        "const {\n        getCurrentDatabaseEstimateId,\n        setCurrentDatabaseEstimateId,\n    } = WdCalculatorCurrentDatabaseEstimateId;"
    )
    loading_database_host_bootstrap_config_idx = body.index(
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({"
    )
    loading_database_host_bootstrap_init_idx = body.index(
        "WdCalculatorLoadingDatabaseHostBootstrap.initLoadingDatabaseHostBootstrap();"
    )
    totals_startup_terminal_host_bootstrap_config_idx = body.index(
        "WdCalculatorTotalsStartupTerminalHostBootstrap.configure({"
    )

    assert "WdCalculatorLoadingState.configure({" not in body
    assert "WdCalculatorCurrentDatabaseEstimateId.configure({" not in body
    assert "WdCalculatorLoadingDatabaseBootstrap.configure({" not in body
    assert "WdCalculatorLoadingDatabaseBootstrap.initLoadingDatabaseBootstrap();" not in body
    assert (
        "WdCalculatorLoadingDatabaseHostBootstrap.configure({\n        loadingDatabaseBootstrap: WdCalculatorLoadingDatabaseBootstrap,\n        loadingState: WdCalculatorLoadingState,\n        currentDatabaseEstimateIdState: WdCalculatorCurrentDatabaseEstimateId,\n        initialLoadingValue: false,\n        initialCurrentDatabaseEstimateId: null,"
        in body
    )
    assert (
        loading_alias_idx
        < current_db_alias_idx
        < loading_database_host_bootstrap_config_idx
        < loading_database_host_bootstrap_init_idx
        < totals_startup_terminal_host_bootstrap_config_idx
    )
