/** 묶음의 줄을 골라 보여 준다. 진행 중 묶음은 실측 여부나 시공 구분으로 거른다. */
import { html, setHtml } from '../shell/html';

/** 누른 단추, 그 안에서 실제로 눌린 곳(그림이나 글자), 단추에 적힌 고를 값. */
export interface Press {
    button: HTMLElement;
    spot: HTMLElement;
    /** 'all' 이면 모두 보여 준다. */
    choice: string;
}

interface Rule {
    /** 줄에서 견줄 값. */
    key: 'measurementStatus' | 'constructionType';
    icon: string;
    /** 묶음 이름. */
    name: string;
    /** 제목에 적을 고른 이름. */
    label: string;
    color: string;
    /** 맞는 줄이 없을 때 표에 넣을 줄. */
    empty?: { id: string; columns: number; text: string };
}

const MEASUREMENT: Record<string, { label: string; color: string }> = {
    completed: { label: '실측완료', color: '#198754' },
    pending: { label: '실측대기', color: '#dc3545' },
};
const MEASUREMENT_ALL = { label: '전체', color: '#6c757d' };

/** 같은 거르기의 단추를 모두 끄고 눌린 곳만 켠다. */
function lightUp({ button, spot }: Press, card: Element, color: string): void {
    card.querySelectorAll<HTMLElement>(`[data-regional-filter="${button.dataset.regionalFilter}"]`).forEach((other) => {
        other.classList.remove('active');
        other.style.backgroundColor = '';
        other.style.borderColor = '';
        other.style.color = '';
    });
    spot.classList.add('active');
    spot.style.backgroundColor = color;
    spot.style.borderColor = color;
    spot.style.color = 'white';
}

/** 맞는 줄이 없다는 안내를 넣거나 치운다. 이미 있으면 그대로 둔다. */
function showEmpty(table: Element, visibleCount: number, { id, columns, text }: NonNullable<Rule['empty']>): void {
    const shown = table.querySelector(`#${id}`);
    if (visibleCount > 0) {
        shown?.remove();
    } else if (!shown) {
        const row = document.createElement('tr');
        row.id = id;
        setHtml(row, html`<td colspan="${columns}" class="text-center text-muted py-4"><i class="fas fa-info-circle me-2"></i> ${text}</td>`);
        table.append(row);
    }
}

/** 단추가 있는 묶음에서 고른 줄만 보여 주고 제목의 건수를 고친다. */
export function filterRows(press: Press, { key, icon, name, label, color, empty }: Rule): void {
    const card = press.button.closest('.card') as Element;
    lightUp(press, card, color);

    const rows = card.querySelectorAll<HTMLElement>('.construction-row');
    const isAll = press.choice === 'all';
    let visibleCount = 0;
    rows.forEach((row) => {
        const isVisible = isAll || row.dataset[key] === press.choice;
        row.style.display = isVisible ? '' : 'none';
        if (isVisible) visibleCount++;
    });

    const title = isAll ? `${name} (${rows.length}건)` : `${name} - ${label} (${visibleCount}/${rows.length}건)`;
    setHtml(card.querySelector('.card-header h6') as Element, html`<i class="fas ${icon} me-2"></i>${title}`);

    const table = rows[0]?.closest('tbody');
    if (table && empty) showEmpty(table, visibleCount, empty);
}

/** 시공 구분으로 거르는 묶음에 모두 같은 것. */
export function byConstructionType({ choice }: Press) {
    return { key: 'constructionType', label: choice, color: '#0d6efd' } as const;
}

export function toggleMeasurementStatus(press: Press): void {
    const { label, color } = MEASUREMENT[press.choice] ?? MEASUREMENT_ALL;
    filterRows(press, {
        key: 'measurementStatus', label, color, icon: 'fa-clock', name: '진행 중인 주문',
        empty: { id: 'empty-measurement-message', columns: 12, text: `${label} 주문이 없습니다.` },
    });
}

export function toggleConstructionType(press: Press): void {
    filterRows(press, {
        ...byConstructionType(press), icon: 'fa-clock', name: '진행 중인 주문',
        empty: { id: 'empty-construction-message', columns: 12, text: `${press.choice} 주문이 없습니다.` },
    });
}
