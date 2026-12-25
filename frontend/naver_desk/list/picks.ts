/** 여러 집을 고르고 한꺼번에 보낼 수를 센다. */
import { setText } from '../lib/dom';

/** 화면 목록에서 고를 수 있는 칸. 보낼 수 없는 줄은 서버가 잠가서 준다. */
function pickBoxes(): HTMLInputElement[] {
    return Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue input.wb-pick:not([disabled])'));
}

export function chosenBoxes() {
    return pickBoxes().filter(function (box) { return box.checked; });
}

export function syncBulk() {
    const bar = document.getElementById('wb-bulk');
    if (!bar) {
        return;
    }
    const boxes = pickBoxes();
    const chosen = boxes.filter(function (box) { return box.checked; });
    // 한 집에 상품주문이 여럿일 수 있어 집 수와 건수를 함께 적는다.
    const items = chosen.reduce(function (sum, box) {
        return sum + (parseInt(box.dataset.count as string, 10) || 0);
    }, 0);

    // 보낸 결과를 알리는 글이 남아 있으면 고른 것이 없어도 띠를 접지 않는다.
    const note = document.getElementById('wb-bulk-note');
    const noteOn = !!(note && note.textContent.trim());
    bar.classList.toggle('on', chosen.length > 0 || noteOn);
    setText('wb-bulk-n', chosen.length);
    setText('wb-bulk-count', chosen.length);
    setText('wb-bulk-items', items);
    setText('wb-bulk-names', chosen.map(function (box) {
        return box.dataset.name || '';
    }).join(', '));

    const submit = document.getElementById('wb-bulk-submit') as HTMLButtonElement | null;
    if (submit) {
        submit.disabled = chosen.length === 0;
    }
    const all = document.getElementById('wb-pick-all') as HTMLInputElement | null;
    const visible = visiblePickBoxes();
    if (all) {
        all.checked = visible.length > 0 && chosen.length === visible.length;
        all.indeterminate = chosen.length > 0 && chosen.length < visible.length;
    }
    // 목록 머리의 수도 지금 보이는 줄로 센다.
    const rows = document.getElementById('wb-visible')
        ? document.querySelectorAll<HTMLElement>('#wb-queue a.wb-row:not([hidden])') : null;
    if (rows) {
        setText('wb-visible', '보이는 ' + rows.length + '줄');
    }
    setText('wb-pick-all-n', visible.length);
}

/** 찾기로 숨지 않은 줄의 칸. `모두 고르기` 는 이것만 고른다. */
function visiblePickBoxes(): HTMLInputElement[] {
    return Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue .wb-rowbox:not([hidden]) input.wb-pick:not([disabled])'));
}

export function togglePickAll(on: boolean) {
    (on ? visiblePickBoxes() : pickBoxes()).forEach(function (box) { box.checked = on; });
    syncBulk();
}

export function clearPicks() {
    togglePickAll(false);
    const all = document.getElementById('wb-pick-all') as HTMLInputElement | null;
    if (all) {
        all.checked = false;
        all.indeterminate = false;
    }
}
