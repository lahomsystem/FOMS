/** 대시보드에 들어올 때만 스크립트를 싣는다. */

/** 옛 스크립트와 함께 보는 표시. 화면을 갈아 끼워도 남아 같은 파일을 두 번 싣지 않는다. */
type EntryPage = Window & {
  __fomsErpDashboardChainLoads?: Record<string, Promise<void>>;
  __fomsErpDashboardBundlePromise?: Promise<void> | null;
  __fomsErpDashboardBundleLoaded?: boolean;
};

const entryPage = (): EntryPage => window;

/** 실을 파일은 js_chains/erp-dashboard-entry.html 에 적혀 있고, 주소는 서버가 파일 내용에서 만든다. */
function chainUrls(): string[] {
  const urls = document.getElementById('foms-chain-erp-dashboard-entry')?.getAttribute('data-urls')?.trim();
  return urls ? urls.split(/\s+/) : [];
}

/**
 * 파일마다 싣는 일을 기억한다. 하나가 실패해 다시 부를 때 이미 돈 파일까지 또 돌면 화면 듣기가 겹친다.
 * 새로 배포되면 `?v=` 뒤가 바뀌므로 그 앞의 주소로 기억한다.
 */
function loads(): Record<string, Promise<void>> {
  return entryPage().__fomsErpDashboardChainLoads ??= {};
}

function loadScript(src: string): Promise<void> {
  const path = src.replace(/\?.*$/s, '');
  return loads()[path] ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    // 한꺼번에 받되 넣은 차례대로 돌게 한다.
    script.async = false;
    script.onload = () => resolve();
    script.onerror = () => {
      delete loads()[path];
      script.remove();
      reject(new Error('Failed to load ' + src));
    };
    document.head.appendChild(script);
  });
}

function hasDashboardRoot(): boolean {
  return document.querySelector('.erp-dashboard') !== null;
}

/** 하나씩 기다리며 받으면 파일 수만큼 느려지므로 한꺼번에 넣고 모두 끝나기를 기다린다. */
async function loadAll(urls: string[]): Promise<void> {
  const page = entryPage();
  try {
    await Promise.all(urls.map(loadScript));
    page.__fomsErpDashboardBundleLoaded = true;
  } catch (err) {
    console.error('[erp-dashboard-entry]', err);
    throw err;
  } finally {
    page.__fomsErpDashboardBundlePromise = null;
  }
}

function ensureBundle(): void {
  const page = entryPage();
  if (page.__fomsErpDashboardBundleLoaded || page.__fomsErpDashboardBundlePromise || !hasDashboardRoot()) return;
  const urls = chainUrls();
  if (!urls.length) {
    // 다 실은 것으로 치지 않는다. 화면이 다시 바뀌면 그때 또 찾는다.
    console.error('[erp-dashboard-entry] 싣는 파일 목록이 없습니다: #foms-chain-erp-dashboard-entry');
    return;
  }
  page.__fomsErpDashboardBundlePromise = loadAll(urls);
}

function kick(): void {
  ensureBundle();
}

let started = false;

/** 처음 열 때와 화면을 갈아 끼울 때마다 대시보드가 있는지 본다. */
export function startDashboardEntry(): void {
  if (started) return;
  started = true;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', kick); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  else kick();
  document.addEventListener('foms:erp-shell-fragment-swapped', kick); // perf-ok: 바깥 틀이 문서마다 한 번만 싣는다
}
