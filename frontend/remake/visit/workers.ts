/** 기사를 고르는 작은 창. */

export function chosenWorkers(row: Element): (string | null)[] {
  return Array.from(row.querySelectorAll('[data-rmk-pill].is-on'), (pill) => pill.getAttribute('data-rmk-pill'));
}

export function closeWorkers(except: Element | null = null): void {
  document.querySelectorAll<HTMLElement>('[data-ship-rmk] [data-rmk-pop]:not([hidden])').forEach((pop) => {
    if (pop === except) return;
    pop.hidden = true;
    pop.parentElement?.querySelector('[data-rmk-wk]')?.setAttribute('aria-expanded', 'false');
  });
}

export function toggleWorkers(button: HTMLElement): void {
  const pop = button.parentElement?.querySelector<HTMLElement>('[data-rmk-pop]') ?? null;
  closeWorkers(pop);
  if (!pop) return;
  pop.hidden = !pop.hidden;
  button.setAttribute('aria-expanded', String(!pop.hidden));
}

export function toggleWorker(pill: HTMLElement): void {
  pill.setAttribute('aria-pressed', String(pill.classList.toggle('is-on')));
  const row = pill.closest('[data-rmk-row]');
  const button = row?.querySelector('[data-rmk-wk]');
  if (!row || !button) return;
  const names = chosenWorkers(row);
  button.textContent = `${names.join(', ') || '시공자 미정'} ▾`;
  button.classList.toggle('is-none', !names.length);
}
