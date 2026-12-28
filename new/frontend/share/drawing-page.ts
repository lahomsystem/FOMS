/** 고객이 보는 도면 화면. 묶음 받기 · 한 장으로 받기 · 그림 저장. */

/** ZIP 요청 잠금 해제까지(ms). 다운로드 시작 시점을 브라우저가 알려주지 않아 시간으로 푼다. */
const ZIP_BUSY_MS = 8000;

function showExpiryNote() {
  const note = document.querySelector<HTMLElement>('[data-share-expiry-note]');
  if (note) note.hidden = false;
}

function bindImages() {
  // 합본 사진은 presign 이 아니라 우리 라우트다 — 실패 사유가 "주소 만료"가 아니라서
  // 여기서 제외하고 자기 안내(data-share-sheet-error)를 쓴다.
  const images = document.querySelectorAll<HTMLImageElement>('.foms-share-view img:not([data-share-sheet-img])');
  images.forEach(function (img) {
    img.addEventListener('error', showExpiryNote);
    // 이미 실패해 캐시된 broken 상태(방문 복귀)도 잡는다.
    if (img.complete && img.naturalWidth === 0 && img.src) showExpiryNote();
  });
}

function bindZipButton() {
  const btn = document.querySelector<HTMLElement>('[data-share-zip]');
  if (!btn) return;
  const status = document.querySelector<HTMLElement>('[data-share-zip-status]');
  let busy = false;
  let timer: number | null = null;

  const release = function () {
    busy = false;
    timer = null;
    btn.classList.remove('is-busy');
    btn.removeAttribute('aria-busy');
    if (status) status.hidden = true;
  };

  btn.addEventListener('click', function (event) {
    if (busy) {
      // 중복 클릭 차단 — 같은 압축을 서버에서 두 번 돌리지 않는다.
      event.preventDefault();
      return;
    }
    busy = true;
    btn.classList.add('is-busy');
    btn.setAttribute('aria-busy', 'true');
    if (status) status.hidden = false;
    if (timer) window.clearTimeout(timer);
    timer = window.setTimeout(release, ZIP_BUSY_MS);
  });

  // 다운로드가 시작되면 페이지는 그대로 남지만 탭이 잠깐 백그라운드가 되기도 한다.
  // 돌아왔을 때 "준비 중" 이 남아 있지 않게 정리한다.
  window.addEventListener('pageshow', function () {
    if (busy) release();
  });
}

/** 한 장으로 받기 화면에서 쓰는 요소들. 안내 두 줄은 없을 수도 있다. */
interface SheetParts {
  btn: HTMLElement;
  result: HTMLElement;
  img: HTMLImageElement;
  status: HTMLElement | null;
  error: HTMLElement | null;
}

function findSheetParts(): SheetParts | null {
  const btn = document.querySelector<HTMLElement>('[data-share-sheet]');
  if (!btn) return null;
  const result = document.querySelector<HTMLElement>('[data-share-sheet-result]');
  const img = document.querySelector<HTMLImageElement>('[data-share-sheet-img]');
  const status = document.querySelector<HTMLElement>('[data-share-sheet-status]');
  const error = document.querySelector<HTMLElement>('[data-share-sheet-error]');
  // 마크업이 없으면 손대지 않는다 — 기본 이동(PNG 를 그대로 여는 것)이 폴백이다.
  if (!result || !img) return null;
  return { btn, result, img, status, error };
}

function lockSheet({ btn, status, error }: SheetParts) {
  btn.classList.add('is-busy');
  btn.setAttribute('aria-busy', 'true');
  btn.textContent = '사진 만드는 중…';
  if (status) status.hidden = false;
  if (error) error.hidden = true;
}

function unlockSheet({ btn, status }: SheetParts) {
  btn.classList.remove('is-busy');
  btn.removeAttribute('aria-busy');
  btn.textContent = btn.getAttribute('data-share-sheet-label') || btn.textContent;
  if (status) status.hidden = true;
}

function trySaveFile(url: string) {
  // 되는 브라우저(사파리·크롬)에서는 이걸로 바로 파일이 저장된다. 카톡 인앱은
  // download 를 무시하는데, 그때는 위에 뜬 이미지를 길게 눌러 저장하면 된다.
  const link = document.createElement('a');
  link.href = url + (url.indexOf('?') === -1 ? '?' : '&') + 'download=1';
  link.setAttribute('download', '');
  link.rel = 'noreferrer';
  link.hidden = true;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

/** 합본 사진을 불러와 화면에 띄운다. 끝나면(되든 안 되든) `done` 을 부른다. */
function showSheet(parts: SheetParts, url: string, done: () => void) {
  const { result, img, error } = parts;
  img.onload = function () {
    result.hidden = false;
    done();
    // 이미지가 확실히 만들어진 뒤에만 저장을 건다 — 503 을 파일로 저장시키지 않는다.
    trySaveFile(url);
    result.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
  img.onerror = function () {
    // 조용히 죽지 않는다 — 아래 '하나씩 저장'으로 안내한다.
    result.hidden = true;
    done();
    if (error) error.hidden = false;
  };
  img.src = url;
}

function bindSheetButton() {
  const parts = findSheetParts();
  if (!parts) return;
  const { btn } = parts;
  let busy = false;

  btn.setAttribute('data-share-sheet-label', (btn.textContent || '').trim());

  btn.addEventListener('click', function (event) {
    if (busy) {
      event.preventDefault();
      return;
    }
    const url = btn.getAttribute('href');
    if (!url) return;
    event.preventDefault();
    busy = true;
    lockSheet(parts);
    showSheet(parts, url, function () {
      busy = false;
      unlockSheet(parts);
    });
  });
}

function bindCardSaveIcons() {
  // 아이콘은 카드 <button> 의 **형제**라 지금 배선에서는 lightbox 로 이벤트가
  // 새지 않는다. 그래도 막아 둔다 — 나중에 그리드에 위임 핸들러가 붙으면
  // 저장 한 번에 확대창이 같이 뜨는 회귀가 조용히 생긴다.
  const icons = document.querySelectorAll('[data-share-card-save]');
  icons.forEach(function (icon) {
    icon.addEventListener('click', function (event) {
      event.stopPropagation();
    });
  });
}

function bind() {
  bindImages();
  bindZipButton();
  bindSheetButton();
  bindCardSaveIcons();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bind);
} else {
  bind();
}

export {};
