/**
 * 묶은 스크립트가 낸 오류를 서버에 알린다. 서버는 이것을 세어, 이어지면 그 구역을 옛 코드로 되돌린다.
 * 오류 글이나 주소에는 손님 이름이 섞일 수 있어 파일 이름과 오류 종류만 보낸다.
 */
const KINDS = ['TypeError', 'ReferenceError', 'RangeError', 'SyntaxError'];

/** 묶은 파일은 저마다 제 코드를 다 담고 있어, 이름만 보면 어느 구역인지 안다. */
const OUR_SCRIPT = /\/static\/dist\/([a-z0-9][a-z0-9-]*)\.js/;

/**
 * 연결이 끊겨도 브라우저는 TypeError 를 낸다. 차례대로 크롬, 파이어폭스, 사파리의 글이다.
 * 사파리는 기기의 언어로 적기도 해서 한글로 시작하는 글도 연결 탓으로 본다. 프로그램이 잘못됐다는 글은 늘 영어로 시작한다.
 */
const LOST_CONNECTION =
  /^(?:failed to fetch|network error|networkerror when|load failed|cancelled$|the network connection was lost|the internet connection appears|[가-힣])/i;

/** 이 화면에서 이미 알린 파일. 타이머에서 난 오류는 1초에도 여러 번 온다. */
const told = new Set<string>();

function isOurMistake(error: unknown): error is Error {
  if (!(error instanceof Error) || error instanceof DOMException || !KINDS.includes(error.name)) return false;
  return error.name !== 'TypeError' || !LOST_CONNECTION.test(error.message);
}

/** 오류가 난 자리에서 가장 가까운 우리 파일. 브라우저 확장이 끼어 있으면 누구 탓인지 알 수 없어 찾지 않는다. */
function scriptOf(error: Error, filename: string): string | undefined {
  const path = `${error.stack ?? ''}\n${filename}`;
  return path.includes('-extension://') ? undefined : OUR_SCRIPT.exec(path)?.[1];
}

function tell(error: unknown, filename = ''): void {
  if (!isOurMistake(error)) return;
  const script = scriptOf(error, filename);
  if (!script || told.has(script)) return;
  told.add(script);
  fetch('/api/foms/screen-error', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ script, kind: error.name }),
    keepalive: true, // 오류가 나자마자 화면을 떠나도 나간다
  }).catch(() => { /* 알리지 못해도 화면 일에는 지장이 없다 */ });
}

window.addEventListener('error', (event) => tell(event.error, event.filename));
window.addEventListener('unhandledrejection', ({ reason }) => {
  // 배포하는 동안에는 오류 화면을 JSON 으로 읽다가 SyntaxError 가 난다.
  if (!(reason instanceof SyntaxError)) tell(reason);
});
for (const swapped of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped']) {
  document.addEventListener(swapped, () => told.clear());
}
