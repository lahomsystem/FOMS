/** 대시보드의 검색 칸과, 누르면 그것만 골라 보는 단계 · 경보 칸. */

const ONE_AT_A_TIME = ['stage', 'alert_type', 'urgent', 'has_alert', 'hold', 'team', 'q'];

/** 글로 찾을 때는 단계와 팀을 가리지 않고 모두 찾는다. */
function searchEverywhere(form: HTMLFormElement): void {
  const words = form.querySelector<HTMLInputElement>('input[name="q"]');
  if (!words || words.value.trim() === '') return;
  for (const name of ['stage', 'team']) {
    const select = form.querySelector<HTMLSelectElement>(`select[name="${name}"]`);
    if (select) select.value = '';
  }
}

/** 골라 둔 경보는 다시 찾아도 풀리지 않게 함께 보낸다. */
function keepAlertType(form: HTMLFormElement): void {
  const alertType = new URLSearchParams(window.location.search).get('alert_type');
  if (!alertType) return;
  let input = form.querySelector<HTMLInputElement>('input[name="alert_type"]');
  if (!input) {
    input = document.createElement('input');
    input.type = 'hidden';
    input.name = 'alert_type';
    form.appendChild(input);
  }
  input.value = alertType;
}

export function wireFilterForm(): void {
  const form = document.querySelector<HTMLFormElement>('#erp-filters-form');
  form?.addEventListener('submit', () => {
    searchEverywhere(form);
    keepAlertType(form);
  });
}

/** 다른 것은 모두 풀고 누른 것 하나만 골라 다시 연다. */
function showOnly(name: string, value: string): void {
  const url = new URL(window.location.href);
  ONE_AT_A_TIME.forEach((one) => url.searchParams.delete(one));
  if (value) url.searchParams.set(name, value);
  window.location.href = `${url.pathname}?${url.searchParams.toString()}`;
}

/** 단계 칸 안의 '보류 N' 을 눌렀는지. 그것은 제 링크로 간다. */
function isHoldLink(event: Event): boolean {
  return event.target instanceof Element && event.target.closest('[data-hold-stage]') !== null;
}

function wireTiles(selector: string, name: string, valueOf: (tile: HTMLElement) => string | undefined): void {
  document.querySelectorAll<HTMLElement>(selector).forEach((tile) => {
    const choose = (): void => showOnly(name, valueOf(tile) || '');
    tile.addEventListener('click', (event) => {
      if (!isHoldLink(event)) choose();
    });
    tile.addEventListener('keydown', (event) => {
      if (isHoldLink(event)) return;
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      choose();
    });
  });
}

export function wireFilterTiles(): void {
  wireTiles('.erp-pro-pipeline__stage[data-stage]', 'stage', (tile) => tile.dataset.stage);
  wireTiles('.erp-pro-alert[data-alert-type]', 'alert_type', (tile) => tile.dataset.alertType);
}
