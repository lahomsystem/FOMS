/** 빌려 쓰는 창에 딸린 모양과 스크립트. 창을 처음 열 때 한 번만 싣는다. */

let ready: Promise<boolean> | null = null;

function load(element: HTMLLinkElement | HTMLScriptElement): Promise<boolean> {
  return new Promise((resolve) => {
    element.addEventListener('load', () => resolve(true));
    element.addEventListener('error', () => {
      element.remove();
      resolve(false);
    });
    document.head.append(element);
  });
}

function loadStyle(url: string): Promise<boolean> {
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = url;
  return load(link);
}

function loadScript(url: string): Promise<boolean> {
  const script = document.createElement('script');
  script.src = url;
  return load(script);
}

async function loadAll(style: string, scripts: string[]): Promise<boolean> {
  if (!(await loadStyle(style))) return false;
  // 뒤의 것이 앞의 것을 쓰므로 하나씩 차례로 싣는다.
  for (const url of scripts) if (!(await loadScript(url))) return false;
  return true;
}

/** 다 실렸으면 참. 실패하면 다음에 누를 때 다시 싣는다. */
export async function borrowedFilesReady({ dataset }: HTMLElement): Promise<boolean> {
  ready ??= loadAll(dataset.dialogStyle ?? '', JSON.parse(dataset.dialogScripts ?? '[]') as string[]);
  const isReady = await ready;
  if (!isReady) ready = null;
  return isReady;
}
