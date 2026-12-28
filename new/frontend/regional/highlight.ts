/** 찾은 말이 든 주문 줄을 표시하고 첫 줄로 옮겨 간다. */

/** 찾은 말이 없으면 아무것도 하지 않는다. 대소문자는 가리지 않는다. */
export function startHighlight(searchQuery: string): void {
    if (!searchQuery) return;
    const found = Array.from(document.querySelectorAll<HTMLElement>('tr[data-order-id]'))
        .filter((row) => row.innerText.toLowerCase().includes(searchQuery.toLowerCase()));
    found.forEach((row) => row.classList.add('highlight-row'));
    found[0]?.scrollIntoView({ behavior: 'smooth', block: 'center' });
}
