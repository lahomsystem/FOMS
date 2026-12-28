/** 갈아 끼운 화면에 든 스크립트를 돌린다. innerHTML 로 들어온 script 는 브라우저가 돌리지 않는다. */

/** 이 속성이 붙은 공용 스크립트는 문서마다 한 번만 돌린다. 화면마다 같은 것이 들어 있어 또 돌리면 처리기가 겹친다. */
const RUN_ONCE_ATTR = 'data-foms-run-once';

/** 이미 돌린 스크립트. 화면을 처음 갈아 끼우기 직전에 채운다. */
let executedScriptKeys: Set<string> | null = null;

/** 배포로 주소의 버전이 바뀐 파일은 새 파일로 보고 다시 돌린다. */
function runOnceScriptKey(script: HTMLScriptElement): string {
  if (script.src) return script.src;
  const name = script.getAttribute(RUN_ONCE_ATTR);
  return name ? `inline:${name}` : '';
}

/** 지금 문서에 있는 스크립트는 이미 돌았거나 곧 돌 것이므로 돌린 것으로 적어 둔다. */
export function ensureExecutedScriptRegistry(): void {
  if (executedScriptKeys) return;
  const scripts = document.querySelectorAll<HTMLScriptElement>(`script[src], script[${RUN_ONCE_ATTR}]`);
  executedScriptKeys = new Set(Array.from(scripts, runOnceScriptKey).filter(Boolean));
}

function rememberRunOnce(script: HTMLScriptElement, old: HTMLScriptElement, key: string): void {
  script.setAttribute(RUN_ONCE_ATTR, old.getAttribute(RUN_ONCE_ATTR) ?? '');
  executedScriptKeys?.add(key);
  // 받지 못했으면 다음에 갈아 끼울 때 다시 받는다.
  if (old.src) script.addEventListener('error', () => { executedScriptKeys?.delete(key); });
}

function copySource(script: HTMLScriptElement, old: HTMLScriptElement): void {
  script.src = old.src;
  // 새로 만든 script 는 처음부터 async 라서, 옛 값을 넣어 꺼야 적힌 차례대로 돈다. module 도 마찬가지다.
  script.async = old.async;
  script.defer = old.defer;
  if (old.crossOrigin) script.crossOrigin = old.crossOrigin;
  if (old.integrity) script.integrity = old.integrity;
}

/** 브라우저가 돌릴 수 있게 같은 script 를 새로 만든다. */
export function copyScript(old: HTMLScriptElement, runOnceKey = ''): HTMLScriptElement {
  const script = document.createElement('script');
  if (runOnceKey) rememberRunOnce(script, old, runOnceKey);
  if (old.id) script.id = old.id;
  // 이것이 빠지면 JSON 을 담은 script 까지 코드로 돌려 오류가 난다.
  if (old.type) script.type = old.type;
  if (old.nonce) script.nonce = old.nonce;
  if (old.src) copySource(script, old);
  else script.textContent = old.textContent;
  return script;
}

export function activateScripts(container: Element): void {
  container.querySelectorAll('script').forEach((old) => {
    const runOnceKey = old.hasAttribute(RUN_ONCE_ATTR) ? runOnceScriptKey(old) : '';
    if (runOnceKey && executedScriptKeys?.has(runOnceKey)) return;
    old.parentNode!.replaceChild(copyScript(old, runOnceKey), old);
  });
}
