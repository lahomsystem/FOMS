/** 화면 조각을 갈아 끼우는 htmx 의 설정. 서버는 요청 머리글을 보고 조각만 보낸다. */

export interface Htmx { config: { defaultSwapStyle: string; historyEnabled: boolean } }

document.addEventListener('DOMContentLoaded', () => {
  const { htmx } = window as Window & { htmx?: Htmx };
  if (!htmx) return;
  htmx.config.defaultSwapStyle = 'innerHTML';
  htmx.config.historyEnabled = false;
  document.body.addEventListener('htmx:configRequest', (event) => {
    (event as CustomEvent<{ headers: Record<string, string> }>).detail.headers['X-Requested-With'] = 'foms-htmx';
  });
});
