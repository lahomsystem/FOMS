/** 고객이 보는 계약서 화면. 복사 · 옆으로 밀기 안내 · 시작. */
import { docRoot, showError } from './contract-capture';
import { savePng } from './contract-save';

const COPY_LABEL_MS = 1500;
const PRINT_FAILED = '이 브라우저에서는 인쇄를 열 수 없습니다. "이미지로 저장"을 이용해 주세요.';

/* clipboard API 가 매달릴 때 폴백으로 넘어가는 시한. */
const CLIPBOARD_TIMEOUT_MS = 800;

/* ── 계좌번호 복사 ───────────────────────────────────────────────────────── */
function legacyCopy(text: string) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', 'readonly');
    ta.setAttribute('aria-hidden', 'true');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    ta.style.top = '0';
    document.body.appendChild(ta);
    let ok = false;
    try {
        ta.select();
        ta.setSelectionRange(0, ta.value.length);
        ok = document.execCommand('copy');
    } catch (e) {
        ok = false;
    }
    document.body.removeChild(ta);
    return ok;
}

function copyText(text: string): Promise<boolean> {
    // 인앱 브라우저는 보안 컨텍스트여도 clipboard 권한이 거절될 수 있다 → 폴백 필수.
    //
    // 거절보다 나쁜 경우에 대비한다: 문서에 포커스가 없는 웹뷰에서 writeText 프라미스가
    // resolve 도 reject 도 하지 않는 사례가 보고돼 있다. 그러면 버튼은 아무 반응이 없고
    // 실패 안내조차 안 뜬다 — 원래 신고된 "눌러도 무반응"과 같은 모양이다. 짧은
    // 타임아웃과 경주시켜, 시간을 넘기면 execCommand 폴백으로 내려간다.
    // (로컬 Chromium 실측에서는 정상 경로로 즉시 성공한다 — 이 갈래는 보험이다.)
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        let settled = false;
        const native = navigator.clipboard.writeText(text).then(
            function () { settled = true; return true; },
            function () { settled = true; return legacyCopy(text); }
        );
        const timeout = new Promise<boolean | null>(function (resolve) {
            window.setTimeout(function () {
                resolve(settled ? null : legacyCopy(text));
            }, CLIPBOARD_TIMEOUT_MS);
        }).then(function (result) {
            // 그 사이 native 가 끝났으면 native 결과를 쓴다(null = 내가 아무것도 안 함).
            return result === null ? native : result;
        });
        return Promise.race([native, timeout]);
    }
    return Promise.resolve(legacyCopy(text));
}

function flashCopied(btn: HTMLElement) {
    if (btn.dataset.shareCopyBusy === '1') { return; }
    const original = btn.textContent;
    btn.dataset.shareCopyBusy = '1';
    btn.textContent = '복사됨';
    btn.classList.add('is-copied');
    window.setTimeout(function () {
        btn.textContent = original;
        btn.classList.remove('is-copied');
        delete btn.dataset.shareCopyBusy;
    }, COPY_LABEL_MS);
}

function handleCopy(btn: HTMLElement) {
    const text = btn.getAttribute('data-share-copy-value') || '';
    if (!text) { return; }
    showError('');
    copyText(text).then(function (ok) {
        if (ok) {
            flashCopied(btn);
            return;
        }
        showError('계좌번호를 자동으로 복사하지 못했습니다. 계좌번호를 길게 눌러 직접 복사해 주세요.');
    });
}

/* ── 품목표 가로 스크롤 신호 ─────────────────────────────────────────────── */
function refreshScrollHints() {
    const wraps = document.querySelectorAll('[data-share-contract-scroll]');
    wraps.forEach(function (el) {
        const scrollable = el.scrollWidth - el.clientWidth > 2;
        el.classList.toggle('is-scrollable', scrollable);
    });
}

/* 로고·인감 로드 실패 시 숨김. defer 스크립트라 error 이벤트를 놓칠 수 있으므로
   이미 실패한 것(complete && naturalWidth===0)도 함께 판정한다. */
function bindImageFallbacks() {
    const imgs = document.querySelectorAll<HTMLImageElement>('[data-share-hide-on-error]');
    imgs.forEach(function (img) {
        if (img.complete && img.naturalWidth === 0) {
            img.classList.add('erp-est-hidden');
            return;
        }
        img.addEventListener('error', function () {
            img.classList.add('erp-est-hidden');
        }, { once: true });
    });
}

function printPage() {
    // PC 보조 수단. 인앱 브라우저에서 막히면 PNG 저장으로 안내한다.
    if (typeof window.print !== 'function') {
        showError(PRINT_FAILED);
        return;
    }
    try {
        window.print();
    } catch (err) {
        console.error('[share-contract] print 실패', err);
        showError(PRINT_FAILED);
    }
}

/* ── 배선 ────────────────────────────────────────────────────────────────── */
function handleClick(e: MouseEvent) {
    const target = e.target instanceof Element ? e.target : null;
    if (!target) { return; }
    const copyBtn = target.closest<HTMLElement>('[data-share-copy]');
    if (copyBtn) {
        e.preventDefault();
        handleCopy(copyBtn);
        return;
    }
    const saveBtn = target.closest<HTMLButtonElement>('[data-share-contract-save]');
    if (saveBtn) {
        e.preventDefault();
        void savePng(saveBtn);
        return;
    }
    if (target.closest('[data-share-print]')) {
        e.preventDefault();
        printPage();
    }
}

function init() {
    if (!docRoot()) { return; }
    document.addEventListener('click', handleClick);
    bindImageFallbacks();
    refreshScrollHints();
    window.addEventListener('resize', refreshScrollHints);
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
} else {
    init();
}
