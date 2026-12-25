/** AS 접수 창의 시공자 고르기와 지난 회차를 맡는다. */
import { erpNormalizeConstructionWorkers } from './names';

/**
 * '지난 AS 요약' 접힘 블록을 채운다 — 값이 없는 줄은 통째로 숨긴다(추정 금지).
 *
 * 완료일·비용은 cycle 봉인분(B2/B3)이 있는 건만 진짜 값이다. 없는 걸 '-' 로 채우면
 * 화면이 "기록이 있는데 비었다"고 거짓말한다.
 *
 * 증상·처리(목업 4-C)도 같은 규약이다 — 증상은 그 건 접수 원문 발췌(``symptom_text``),
 * 처리는 그 건 as_log 의 최대 회차(``max_round``)다. 건 표식이 없던 옛 기록에는 회차
 * 스탬프가 없어 0 으로 오므로 그 줄은 안 낸다.
 *
 * @param {Object|null} summary - as_cycle_view.cycle_summary shape 또는 null.
 * @returns {void}
 */
export function erpRenderAsReceivePrevCycle(summary) {
    const wrap = document.getElementById('as-receive-prev-wrap');
    if (!wrap) return;
    wrap.open = false;
    if (!summary) { wrap.classList.add('d-none'); return; }
    const unknown = summary.history_unknown === true;
    const ordinal = Number(summary.ordinal || 0);
    const maxRound = Number(summary.max_round || 0);
    const rows = {
        ordinal: unknown ? '이력 시작 전' : (ordinal > 0 ? `${ordinal}번째 AS` : ''),
        received: unknown ? '접수일 불명' : String(summary.received_date || ''),
        completed: String(summary.completed_date || ''),
        symptom: String(summary.symptom_text || ''),
        billing: String(summary.billing_text || ''),
        rounds: maxRound > 0
            ? `${maxRound}차까지 갔어요${maxRound > 1 ? ` — "이번엔 못 끝냈다" 판정이 ${maxRound - 1}번 있었다는 뜻` : ''}`
            : '',
    };
    Object.keys(rows).forEach(function (key) {
        const row = wrap.querySelector(`[data-prev-row="${key}"]`);
        const valEl = wrap.querySelector(`[data-prev-val="${key}"]`);
        if (valEl) valEl.textContent = rows[key];
        if (row) row.classList.toggle('d-none', !rows[key]);
    });
    const label = document.getElementById('as-receive-prev-summary');
    if (label) {
        label.textContent = (unknown || ordinal <= 0)
            ? '지난 AS 요약 보기'
            : `지난 AS 요약 보기 (${ordinal}번째 AS)`;
    }
    wrap.classList.remove('d-none');
}

/**
 * 모드에 맞춰 접수 모달의 조건부 UI 를 전부 다시 그린다(오픈마다 재평가).
 *
 * @param {string} mode - 'new' | 'edit' | 'reintake'.
 * @param {Object|null} lastClosed - 지난 종결 건 요약(as_cycle.last_closed_cycle).
 * @returns {void}
 */
// AS 접수 창 "AS 기사" 칸(사무실 접수 창만 — 설계서 2026-12-22-as-main-installer-visible §5.2).
// 고르기 목록 = 출고 설정의 시공자 + AS 기사 이름. 안 고르면 서버가 지금처럼 미정(빈 칸)으로 둔다.
let erpAsReceiveWorkerOptionsLoaded = false;

export async function erpLoadAsReceiveWorkerOptions() {
    const listEl = document.getElementById('as-receive-worker-options');
    if (!listEl || erpAsReceiveWorkerOptionsLoaded) return;
    try {
        const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
        const data = await res.json();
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

export function erpAsReceiveWorkerNames() {
    const el = document.getElementById('as-receive-worker-names');
    return el ? erpNormalizeConstructionWorkers(el.value || '') : [];
}

// 시공이 아직 남은 단계(도면 · 고객컨펌 · 생산 · 시공)의 접수는 서버가 고른 AS 기사를 적지 않는다 — 그때는 칸을 숨긴다.
// 단계 목록은 서버가 접수 창에 data-kept-stages 로 내려 준다(as_cycle_service.workers_kept_stage 와 같은 묶음).
export function erpAsReceiveWorkersKept() {
    const wrap = document.getElementById('as-receive-worker-wrap');
    let stages = [];
    try {
        stages = JSON.parse((wrap && wrap.dataset.keptStages) || '[]');
    } catch (e) {
        stages = [];
    }
    const stage = String(window.__erpAsReceivePreviousStage || '').trim().toUpperCase();
    return Array.isArray(stages) && stage !== '' && stages.includes(stage);
}
