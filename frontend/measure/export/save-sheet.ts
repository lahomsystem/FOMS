/** 찍은 그림을 저장하거나 보내는 창을 띄운다. */

import { saveImage } from '../../shell/bridges/save-image';

/** 창을 열 때 받는 것: 그림 파일, 내려받을 이름, 닫은 뒤 초점을 돌려줄 단추. */
type SheetOptions = { file: File; downloadName: string; returnFocus: HTMLElement | null };
/** 지금 열린 창. `busy` 는 저장하거나 보내는 중이라는 표시다. */
type Sheet = SheetOptions & { root: HTMLElement; msg: HTMLElement; url: string; busy: boolean };

const ROOT_ID = 'foms-meas-save-sheet';
const ua = navigator.userAgent || '';
const IS_IOS = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const IS_ANDROID = /Android/i.test(ua);

/** 공장 태블릿 앱 안인가. 앱이 화면에 넣어 주는 값으로 안다. */
function inTabletApp(): boolean {
    return !!(window as Window & { FomsTabletApp?: unknown }).FomsTabletApp;
}

// 앱 안 브라우저(카카오톡·안드로이드 웹뷰)는 blob 다운로드가 조용히 실패하고 공유도 없다.
// 공장 태블릿 앱도 웹뷰지만 화면 틀의 저장 함수로 바로 저장된다.
function inOtherApp(): boolean {
    return !inTabletApp() && (/KAKAOTALK/i.test(ua) || (IS_ANDROID && /; wv\)/.test(ua)));
}

let current: Sheet | null = null;

function canShareFile(file: File): boolean {
    try {
        return !!(typeof navigator.share === 'function' && typeof navigator.canShare === 'function' && navigator.canShare({ files: [file] }));
    } catch (e) {
        return false;
    }
}

function el<Tag extends keyof HTMLElementTagNameMap>(
    tag: Tag, className: string, text?: string,
): HTMLElementTagNameMap[Tag] {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
}

function setMsg(text: string, tone: 'ok' | 'warn'): void {
    if (!current) return;
    current.msg.textContent = text || '';
    current.msg.hidden = !text;
    current.msg.dataset.tone = tone || 'info';
}

/** 안드로이드·PC: blob 주소로 내려받는다(data: 주소는 크롬 2MB 한도에 걸려 조용히 실패할 수 있다). */
function downloadBlob(url: string, name: string): void {
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

/** 공유 창. 반드시 클릭 핸들러의 첫 동작으로 부른다(앞에 await 를 두면 탭 효력이 사라진다). */
function shareFile(state: Sheet, doneText: string): void {
    if (state.busy) return; // 공유 창이 뜨는 중 두 번 누르면 InvalidStateError — 무시한다.
    state.busy = true;
    navigator.share({ files: [state.file] }).then(function () {
        setMsg(doneText, 'ok');
    }).catch(function (err) {
        const name = err && err.name;
        if (name === 'AbortError' || name === 'InvalidStateError') return; // 닫음·겹침 — 실패가 아니다.
        if (name === 'NotAllowedError') {
            setMsg('한 번 더 눌러 주세요.', 'warn');
            return;
        }
        setMsg(IS_IOS
            ? '저장하지 못했어요. 위 사진을 길게 눌러 "사진 앱에 추가"를 눌러 주세요.'
            : '저장하지 못했어요. 위 사진을 길게 눌러 "이미지 저장"을 눌러 주세요.', 'warn');
    }).then(function () {
        state.busy = false;
    });
}

function onPrimary(): void {
    if (!current) return;
    const file = current.file;
    if (IS_IOS) {
        if (canShareFile(file)) {
            shareFile(current, '공유 창에서 "이미지 저장"을 누르면 사진 앱에 들어가요.');
        } else {
            setMsg('이 화면에서는 바로 저장이 안 돼요. 위 사진을 길게 눌러 "사진 앱에 추가"를 눌러 주세요.', 'warn');
        }
        return;
    }
    if (inOtherApp()) {
        setMsg('이 앱 안에서는 바로 저장이 안 돼요. 위 사진을 길게 눌러 "이미지 저장"을 누르거나, 크롬·삼성 인터넷으로 열어 주세요.', 'warn');
        return;
    }
    if (current.busy) return; // 두 번 누르면 "(1)" 사본이 생긴다.
    current.busy = true;
    const state = current;
    if (inTabletApp()) {
        saveImage(file, current.downloadName).then(function (saved) {
            if (!saved) throw new Error('화면을 새로 고친 뒤 다시 눌러 주세요.');
            setMsg('저장을 시작했습니다. 태블릿의 다운로드 폴더에서 볼 수 있습니다.', 'ok');
        }).catch(function (err) {
            setMsg('이미지를 저장하지 못했습니다. ' + (err && err.message ? err.message : ''), 'warn');
        }).then(function () { state.busy = false; });
        return;
    }
    downloadBlob(current.url, current.downloadName);
    setTimeout(function () { state.busy = false; }, 1500);
    setMsg(IS_ANDROID
        ? '저장을 시작했어요. 갤러리의 "Download(다운로드)" 앨범에서 볼 수 있어요. 안 보이면 사진을 길게 눌러 주세요.'
        : '다운로드 폴더에 저장했어요.', 'ok');
}

function onShare(): void {
    if (!current) return;
    shareFile(current, '');
}

function close(): void {
    if (!current) return;
    const state = current;
    current = null;
    document.removeEventListener('keydown', onKey, true);
    if (state.root.parentNode) state.root.parentNode.removeChild(state.root);
    document.documentElement.classList.remove('foms-meas-save-sheet-open');
    // 공유·다운로드가 파일을 비동기로 읽는다 — 바로 해제하면 저장이 빈 파일이 될 수 있다.
    setTimeout(function () { URL.revokeObjectURL(state.url); }, 60000);
    if (state.returnFocus && state.returnFocus.focus) {
        try { state.returnFocus.focus(); } catch (e) { /* 이미 사라진 버튼 */ }
    }
}

function onKey(e: KeyboardEvent): void {
    if (e.key === 'Escape') close();
}

/** 그림 미리보기 칸. */
function previewFrame(url: string, downloadName: string): HTMLElement {
    const frame = el('div', 'foms-meas-save-sheet__frame');
    const img = el('img', 'foms-meas-save-sheet__img');
    img.src = url;
    img.alt = downloadName || '실측 일정 이미지';
    frame.appendChild(img);
    return frame;
}

/** 저장 단추. 기기마다 되는 방법이 달라 단추 글도 다르다. */
function primaryButton(): HTMLButtonElement {
    const primary = el('button', 'foms-meas-save-sheet__btn foms-meas-save-sheet__btn--primary',
        IS_IOS ? '사진 앱에 저장' : (inOtherApp() ? '저장 방법 보기' : (IS_ANDROID ? '갤러리에 저장' : '이미지 다운로드')));
    primary.type = 'button';
    primary.addEventListener('click', onPrimary);
    return primary;
}

/** 저장 단추와, 보내기가 되는 기기에서만 보이는 보내기 단추. */
function actionButtons(primary: HTMLElement, file: File): HTMLElement {
    const acts = el('div', 'foms-meas-save-sheet__acts');
    acts.appendChild(primary);
    if (!IS_IOS && canShareFile(file)) {
        const share = el('button', 'foms-meas-save-sheet__btn', '카카오톡 등으로 보내기');
        share.type = 'button';
        share.addEventListener('click', onShare);
        acts.appendChild(share);
    }
    return acts;
}

function messageLine(): HTMLElement {
    const msg = el('p', 'foms-meas-save-sheet__msg');
    msg.setAttribute('role', 'status');
    msg.setAttribute('aria-live', 'polite');
    msg.hidden = true;
    return msg;
}

function closeButton(): HTMLElement {
    const closeBtn = el('button', 'foms-meas-save-sheet__close', '닫기');
    closeBtn.type = 'button';
    closeBtn.addEventListener('click', close);
    return closeBtn;
}

/** 화면을 덮는 창의 바탕. 바깥쪽을 누르면 닫힌다. */
function sheetRoot(card: HTMLElement): HTMLElement {
    const root = el('div', 'foms-meas-save-sheet');
    root.id = ROOT_ID;
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-labelledby', ROOT_ID + '-title');
    root.appendChild(card);
    root.addEventListener('click', function (e) {
        if (e.target === root) close();
    });
    return root;
}

/** 찍은 그림을 보여 주고 저장하거나 보낼 수 있는 창을 연다. 열린 창이 있으면 먼저 닫는다. */
export function open(opts: SheetOptions): void {
    close();
    const file = opts.file;
    const url = URL.createObjectURL(file);

    const card = el('div', 'foms-meas-save-sheet__card');
    const title = el('h2', 'foms-meas-save-sheet__title', '이미지가 준비됐어요');
    title.id = ROOT_ID + '-title';

    const primary = primaryButton();
    const msg = messageLine();
    const hint = el('p', 'foms-meas-save-sheet__hint', IS_IOS
        ? '안 되면 위 사진을 길게 눌러 "사진 앱에 추가"를 누르세요.'
        : '안 되면 위 사진을 길게 눌러 "이미지 저장"을 누르세요.');

    card.appendChild(title);
    card.appendChild(previewFrame(url, opts.downloadName));
    card.appendChild(actionButtons(primary, file));
    card.appendChild(msg);
    card.appendChild(hint);
    card.appendChild(closeButton());
    const root = sheetRoot(card);

    current = {
        root: root, msg: msg, file: file, url: url,
        downloadName: opts.downloadName || file.name,
        busy: false,
        returnFocus: opts.returnFocus || null
    };
    document.body.appendChild(root);
    document.documentElement.classList.add('foms-meas-save-sheet-open');
    document.addEventListener('keydown', onKey, true);
    try { primary.focus(); } catch (e) { /* 포커스 불가 환경 */ }
}
