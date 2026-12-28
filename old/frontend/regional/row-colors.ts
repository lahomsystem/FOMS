/** 상차일이 같은 줄을 같은 색으로 칠한다. */

const PALETTE = [
    '#e3f2fd', '#f1f8e9', '#fff3e0', '#fce4ec', '#e0f7fa',
    '#f3e5f5', '#fbe9e7', '#e8f5e9', '#ede7f6', '#fff9c4'
];

/** 줄에 적힌 상차일. 칸이 없거나 비었으면 빈 글자다. */
function shippingDateOf(row: Element): string {
    return (row.querySelector<HTMLInputElement>('input[data-field="shipping_scheduled_date"]')?.value || '').trim();
}

/**
 * 모든 묶음의 줄을 상차일마다 다른 색으로 칠한다. 상차일이 없는 줄은 칠하지 않는다.
 * 색은 화면에 있는 날짜를 이른 차례로 세워 정하므로, 같은 날짜는 어느 묶음에서나 같은 색이다.
 * 공용 표는 마우스를 올린 줄의 배경에 `!important` 를 붙인다. 여기서도 붙여야 올려도 색이 남는다.
 * 화면을 읽어 다시 칠할 뿐이라 여러 번 불러도 된다.
 */
export function applyShippingDateColors(): void {
    const rows = Array.from(document.querySelectorAll<HTMLElement>('tr.construction-row'));
    const dates = [...new Set(rows.map(shippingDateOf))].filter(Boolean).sort();

    rows.forEach((row) => {
        const color = PALETTE[dates.indexOf(shippingDateOf(row)) % PALETTE.length];
        if (color) row.style.setProperty('background-color', color, 'important');
        else row.style.removeProperty('background-color');
    });
}
