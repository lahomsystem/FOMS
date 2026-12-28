/** 글자 크기 · 알림 띠 · 접어 둔 번호 · 휴대폰에서만 다른 안내 글. */
import { isPhone } from '../lib/dom';

/** 고를 수 있는 글자 크기와, 고른 것을 브라우저에 적어 두는 이름. */
const FONT_STEPS: readonly [number, ...number[]] = [1, 1.15, 1.3, 1.5];
const FONT_KEY = 'foms.naverWorkbench.fontScale';

/** 이 화면의 글자만 키운다. 브라우저로 키우면 화면 전체가 커져 두 단 목록이 잘린다. */
export function readFontScale(): number {
    try {
        const saved = parseFloat(window.localStorage.getItem(FONT_KEY) as string);
        // 적어 둔 값이 고를 수 있는 크기가 아니면 기본으로 돌아간다.
        return FONT_STEPS.indexOf(saved) >= 0 ? saved : FONT_STEPS[0];
    } catch (error) {
        return FONT_STEPS[0]; // 브라우저가 적어 두는 것을 막아 두었다
    }
}

export function applyFontScale(scale: number) {
    const root = document.querySelector<HTMLElement>('.naver-workbench');
    if (!root) {
        return;
    }
    root.style.setProperty('--wb-fs', String(scale));
    const label = document.getElementById('wb-fs-now');
    if (label) {
        label.textContent = Math.round(scale * 100) + '%';
    }
    const idx = FONT_STEPS.indexOf(scale);
    const down = document.getElementById('wb-fs-down') as HTMLButtonElement | null;
    const up = document.getElementById('wb-fs-up') as HTMLButtonElement | null;
    // 끝에 닿으면 잠근다. 눌러도 바뀌지 않으면 고장 난 줄 안다.
    if (down) { down.disabled = idx <= 0; }
    if (up) { up.disabled = idx >= FONT_STEPS.length - 1; }
}

export function stepFontScale(direction: number) {
    const idx = FONT_STEPS.indexOf(readFontScale()) + direction;
    if (idx < 0 || idx >= FONT_STEPS.length) {
        return;
    }
    const next = FONT_STEPS[idx] as number;
    try {
        window.localStorage.setItem(FONT_KEY, String(next));
    } catch (error) {
        /* 적어 두지만 못했다. 지금 화면에는 그대로 쓴다. */
    }
    applyFontScale(next);
}

/** 폰의 알림 요약 띠를 펴고 접는다. 펼쳤는지는 단추의 `aria-expanded` 에만 적는다. */
export function toggleAlerts(button: HTMLButtonElement) {
    const open = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', open ? 'false' : 'true');
    if (!open) {
        openAlertStrips();
    }
}

/** 요약을 펴면 안의 띠도 함께 편다. 두 번 누르지 않아도 된다. */
function openAlertStrips() {
    const body = document.getElementById('wb-alerts-body');
    if (!body) {
        return;
    }
    Array.prototype.forEach.call(body.querySelectorAll('details.wb-ghost'), function (strip: HTMLDetailsElement) {
        strip.open = true;
    });
}

/** 화면을 다시 그려도 펼친 띠가 접히지 않게 상태를 읽어 둔다. */
export function readAlertsOpen() {
    const button = document.getElementById('wb-alerts-toggle');
    return !!(button && button.getAttribute('aria-expanded') === 'true');
}

export function applyAlertsOpen(open: boolean) {
    const button = document.getElementById('wb-alerts-toggle');
    if (button && open) {
        button.setAttribute('aria-expanded', 'true');
        openAlertStrips();
    }
}

/** 폰에서 상품 카드의 긴 상품주문번호를 접는다. 서버는 늘 펼쳐서 준다. */
export function foldMemberNos(scope: ParentNode | null) {
    if (!scope || !scope.querySelectorAll || !isPhone()) {
        return;
    }
    Array.prototype.forEach.call(scope.querySelectorAll('details.wb-mno[open]'), function (item: HTMLDetailsElement) {
        item.open = false;
    });
}

/** 다른 자리에 있는 단추가 본래 단추를 대신 누른다. */
export function clickOriginal(id: string) {
    const orig = document.getElementById(id) as HTMLButtonElement | null;
    if (orig && !orig.disabled) {
        orig.click();
    }
}

/** 폰에서는 칸의 안내 글을 짧은 것으로 바꾼다. 긴 글은 가운데서 잘린다. */
export function applyPhonePlaceholders(scope: ParentNode | null) {
    if (!scope || !scope.querySelectorAll || !isPhone()) {
        return;
    }
    Array.prototype.forEach.call(scope.querySelectorAll('input[data-phone-placeholder]'), function (input: HTMLInputElement) {
        input.setAttribute('placeholder', input.getAttribute('data-phone-placeholder') as string);
    });
}
