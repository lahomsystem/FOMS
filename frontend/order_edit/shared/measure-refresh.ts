/** 실측 일정을 30초마다 새로 받는다. */
import { loadMeasurementPanel } from './measure-days';

type RefreshPage = Window & {
    __fomsErpMeasurementIntervalId?: number | null;
    __FOMS_ERP_MEASUREMENT_VISIBILITY_BOUND?: boolean;
};

const EVERY_MS = 30000;
const panelShown = (): boolean => !!document.getElementById('erp-order-measurement-panel');

/** 가려진 탭에서는 받지 않아 서버를 아낀다. 실측 칸이 없는 화면으로 바뀌면 그만둔다. */
function refresh(): void {
    const page = window as RefreshPage;
    if (!panelShown()) {
        window.clearInterval(page.__fomsErpMeasurementIntervalId ?? undefined);
        page.__fomsErpMeasurementIntervalId = null; // noqa: FOMS1 — 옛 스크립트와 두 번 돌리지 않으려고 함께 보는 표시
        return;
    }
    if (document.visibilityState !== 'hidden') void loadMeasurementPanel();
}

export function keepMeasurementFresh(): void {
    const page = window as RefreshPage;
    if (!page.__fomsErpMeasurementIntervalId) {
        page.__fomsErpMeasurementIntervalId = window.setInterval(refresh, EVERY_MS); // noqa: FOMS1 — 옛 스크립트와 두 번 돌리지 않으려고 함께 보는 표시
    }
    if (page.__FOMS_ERP_MEASUREMENT_VISIBILITY_BOUND) return;
    page.__FOMS_ERP_MEASUREMENT_VISIBILITY_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
    // 가려진 동안 건너뛴 만큼 돌아오자마자 한 번 받는다.
    document.addEventListener('visibilitychange', () => { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
        if (document.visibilityState === 'visible' && panelShown()) void loadMeasurementPanel();
    });
}
