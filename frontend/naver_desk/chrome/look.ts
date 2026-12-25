/** 글자 크기 · 알림 띠 · 접어 둔 번호 · 휴대폰에서만 다른 안내 글. */
import { isPhone } from '../lib/dom';

/** 글자 크기 단계와 저장 키. **init() 보다 위에 둔다** — defer 스크립트라 init 이
    곧바로 실행되는데, var 는 선언만 끌어올려지고 대입은 안 따라온다(값이 undefined). */
const FONT_STEPS = [1, 1.15, 1.3, 1.5];
const FONT_KEY = 'foms.naverWorkbench.fontScale';

/* ── 글자 크기 (2026-08-24) ──────────────────────────────────────────
   브라우저를 80% 로 축소해 쓰는 사용자에게 11~12px 는 9~10px 로 보인다. 브라우저
   확대는 화면 전체를 키워 2단 목록이 잘리므로, **이 화면 글자만** 단계로 키운다.
   배율은 CSS 변수 `--wb-fs` 하나로 흐른다(모든 font-size 가 calc 로 그 변수를 문다).
   사람마다 쓰는 축소율이 달라 선택은 localStorage 에 남긴다. */
export function readFontScale() {
    try {
        const saved = parseFloat(window.localStorage.getItem(FONT_KEY));
        // 저장값이 단계 목록에 없으면(옛 값·손댄 값) 기본으로 되돌린다.
        return FONT_STEPS.indexOf(saved) >= 0 ? saved : FONT_STEPS[0];
    } catch (error) {
        return FONT_STEPS[0];   // 사생활 보호 모드 등에서 localStorage 가 막힌다
    }
}

export function applyFontScale(scale) {
    const root = document.querySelector('.naver-workbench');
    if (!root) {
        return;
    }
    root.style.setProperty('--wb-fs', String(scale));
    const label = document.getElementById('wb-fs-now');
    if (label) {
        label.textContent = Math.round(scale * 100) + '%';
    }
    const idx = FONT_STEPS.indexOf(scale);
    const down = document.getElementById('wb-fs-down');
    const up = document.getElementById('wb-fs-up');
    // 끝에 닿으면 잠근다 — 눌러도 안 변하는 버튼은 고장으로 읽힌다.
    if (down) { down.disabled = idx <= 0; }
    if (up) { up.disabled = idx >= FONT_STEPS.length - 1; }
}

export function stepFontScale(direction) {
    const idx = FONT_STEPS.indexOf(readFontScale()) + direction;
    if (idx < 0 || idx >= FONT_STEPS.length) {
        return;
    }
    const next = FONT_STEPS[idx];
    try {
        window.localStorage.setItem(FONT_KEY, String(next));
    } catch (error) {
        /* 저장만 못 한다 — 이번 화면에서는 그대로 적용된다. */
    }
    applyFontScale(next);
}

/* ── 폰 배치 (2026-09-28 모바일 2단계) ──────────────────────────────
   배치는 CSS 가 한다. 여기는 CSS 만으로 안 되는 두 가지뿐이다.
    ① 알림 요약 띠 펼치기 — 상태는 버튼의 aria-expanded 하나(보이기 규칙이 그 값을 문다).
    ② 행을 눌렀을 때 상세 보이기 — 조각을 갈아 끼워도 화면이 그대로면 사람은 아무 일도 안
       일어난 줄 안다. 2026-09-29 폰 3단계부터는 목록 아래로 스크롤하지 않고 전체 화면 층을 연다. */
export function toggleAlerts(button) {
    const open = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', open ? 'false' : 'true');
    if (!open) {
        openAlertStrips();
    }
}

/**
 * 요약 띠를 펼치면 안의 띠(<details>)도 함께 편다 — 접기는 한 번이다(감사 원장 N-04).
 * 예전에는 요약을 누르고 띠 제목을 한 번 더 눌러야 카드가 보였다. 요약 버튼은 폰에만
 * 보이므로(데스크톱은 CSS 가 숨긴다) 데스크톱 띠의 접힘은 그대로다.
 */
function openAlertStrips() {
    const body = document.getElementById('wb-alerts-body');
    if (!body) {
        return;
    }
    Array.prototype.forEach.call(body.querySelectorAll('details.wb-ghost'), function (strip) {
        strip.open = true;
    });
}

/** 전체 다시 그리기(softRefresh) 너머로 요약 띠의 펼침 상태를 옮긴다. */
export function readAlertsOpen() {
    const button = document.getElementById('wb-alerts-toggle');
    return !!(button && button.getAttribute('aria-expanded') === 'true');
}

export function applyAlertsOpen(open) {
    const button = document.getElementById('wb-alerts-toggle');
    if (button && open) {
        button.setAttribute('aria-expanded', 'true');
        openAlertStrips();
    }
}

/**
 * 폰 상품 카드의 16자리 상품주문번호를 접는다(감사 원장 N-05) — 서버는 늘 펼친 채(`open`) 준다.
 * 데스크톱은 펼친 채 여닫는 줄을 CSS 가 숨기므로 여기서 손대지 않는다.
 *
 * @param {Document|Element} scope pane(조각 교체 뒤) 또는 문서 전체(첫 화면).
 */
export function foldMemberNos(scope) {
    if (!scope || !scope.querySelectorAll || !isPhone()) {
        return;
    }
    Array.prototype.forEach.call(scope.querySelectorAll('details.wb-mno[open]'), function (item) {
        item.open = false;
    });
}

/** 대리 글자 버튼이 원래 버튼을 누른다 — 조작 규칙(확인창·권한·진행)은 원래 버튼 한 벌이다. */
export function clickOriginal(id) {
    const orig = document.getElementById(id);
    if (orig && !orig.disabled) {
        orig.click();
    }
}

/**
 * 폰 자리표시를 짧게(N-31) — 390·360 폭에서 `이 목록에서 · 고` 처럼 글자 중간이 잘렸다.
 * `data-phone-placeholder` 가 있는 칸만, 폰일 때만 바꾼다(데스크톱 자리표시는 그대로).
 *
 * @param {Document|Element} scope 문서 전체(첫 화면) 또는 새 pane.
 */
export function applyPhonePlaceholders(scope) {
    if (!scope || !scope.querySelectorAll || !isPhone()) {
        return;
    }
    Array.prototype.forEach.call(scope.querySelectorAll('input[data-phone-placeholder]'), function (input) {
        input.setAttribute('placeholder', input.getAttribute('data-phone-placeholder'));
    });
}
