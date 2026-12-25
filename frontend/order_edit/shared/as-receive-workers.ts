/** AS 접수 창의 AS 기사 고르기와 지난 AS 요약을 맡는다. */
import { erpNormalizeConstructionWorkers } from './names';

/** 끝난 AS 한 건의 요약. 서버가 만들어 준다. */
export interface ClosedAsCycle {
    /** 몇 번째 AS 인지. */
    ordinal?: number | string | null;
    /** 마지막으로 몇 차까지 갔는지. 회차가 적히지 않은 옛 기록은 0 이다. */
    max_round?: number | string | null;
    /** 기록을 남기기 전의 AS 라 접수일을 모른다. */
    history_unknown?: boolean;
    received_date?: string | null;
    completed_date?: string | null;
    symptom_text?: string | null;
    billing_text?: string | null;
}

interface ShipmentSettingsAnswer {
    success?: boolean;
    settings?: { construction_workers?: string[] | null; as_technicians?: string[] | null } | null;
}

function roundsText(maxRound: number): string {
    if (!(maxRound > 0)) return '';
    const notDone = maxRound > 1 ? ` — "이번엔 못 끝냈다" 판정이 ${maxRound - 1}번 있었다는 뜻` : '';
    return `${maxRound}차까지 갔어요${notDone}`;
}

function prevCycleRows(summary: ClosedAsCycle, ordinal: number): Record<string, string> {
    const unknown = summary.history_unknown === true;
    const nth = ordinal > 0 ? `${ordinal}번째 AS` : '';
    return {
        ordinal: unknown ? '이력 시작 전' : nth,
        received: unknown ? '접수일 불명' : String(summary.received_date || ''),
        completed: String(summary.completed_date || ''),
        symptom: String(summary.symptom_text || ''),
        billing: String(summary.billing_text || ''),
        rounds: roundsText(Number(summary.max_round || 0)),
    };
}

/**
 * '지난 AS 요약' 접힘 칸을 채운다. 값이 없는 줄은 통째로 숨긴다.
 * '-' 로 채워 두면 기록이 있는데 비어 있는 것처럼 보인다.
 */
export function erpRenderAsReceivePrevCycle(summary: ClosedAsCycle | null): void {
    const wrap = document.querySelector<HTMLDetailsElement>('#as-receive-prev-wrap');
    if (!wrap) return;
    wrap.open = false;
    if (!summary) { wrap.classList.add('d-none'); return; }
    const ordinal = Number(summary.ordinal || 0);
    for (const [key, text] of Object.entries(prevCycleRows(summary, ordinal))) {
        const valEl = wrap.querySelector(`[data-prev-val="${key}"]`);
        if (valEl) valEl.textContent = text;
        wrap.querySelector(`[data-prev-row="${key}"]`)?.classList.toggle('d-none', !text);
    }
    const label = document.getElementById('as-receive-prev-summary');
    if (label) {
        label.textContent = (summary.history_unknown === true || ordinal <= 0)
            ? '지난 AS 요약 보기'
            : `지난 AS 요약 보기 (${ordinal}번째 AS)`;
    }
    wrap.classList.remove('d-none');
}

/** AS 기사 목록은 한 번만 받는다. 화면을 갈아 끼워도 다시 받지 않는다. */
let erpAsReceiveWorkerOptionsLoaded = false;

/** 'AS 기사' 칸의 고르기 목록을 출고 설정의 시공자와 AS 기사 이름으로 채운다. */
export async function erpLoadAsReceiveWorkerOptions(): Promise<void> {
    const listEl = document.getElementById('as-receive-worker-options');
    if (!listEl || erpAsReceiveWorkerOptionsLoaded) return;
    try {
        const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
        const data = await res.json() as ShipmentSettingsAnswer;
        if (!data.success) return;
        const settings = data.settings || {};
        const names = erpNormalizeConstructionWorkers(
            (settings.construction_workers || []).concat(settings.as_technicians || []));
        listEl.innerHTML = '';
        names.forEach(function (name) {
            const opt = document.createElement('option');
            opt.value = name;
            listEl.appendChild(opt);
        });
        erpAsReceiveWorkerOptionsLoaded = true;
    } catch (e) {
        console.error(e);
    }
}

/** 고른 AS 기사. 비워 두면 서버가 미정으로 둔다. */
export function erpAsReceiveWorkerNames(): string[] {
    const el = document.querySelector<HTMLInputElement>('#as-receive-worker-names');
    return el ? erpNormalizeConstructionWorkers(el.value || '') : [];
}

/**
 * 시공이 아직 남은 단계(도면 · 고객컨펌 · 생산 · 시공)에서 접수하는지 본다.
 * 그때는 AS 기사를 골라도 서버가 적지 않으므로 칸을 숨긴다. 단계 목록은 서버가 창의 data-kept-stages 에 적어 준다.
 */
export function erpAsReceiveWorkersKept(): boolean {
    const wrap = document.getElementById('as-receive-worker-wrap');
    let stages: unknown;
    try {
        stages = JSON.parse(wrap?.dataset.keptStages || '[]');
    } catch {
        stages = []; // 목록을 읽지 못하면 남은 단계가 없는 것으로 본다
    }
    const stage = String(window.__erpAsReceivePreviousStage || '').trim().toUpperCase();
    return Array.isArray(stages) && stage !== '' && stages.includes(stage);
}
