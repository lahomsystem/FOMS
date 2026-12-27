/** 시공자 줄마다 붙는 쉬는 날 달력. 날짜를 누르면 쉬는 날로 넣고, 다시 누르면 뺀다. */

/** 쉼표로 이어 적은 날짜를 하나씩 나눈다. 빈 것과 겹치는 것은 뺀다. */
export function parseOffDates(raw: string): string[] {
  const out: string[] = [];
  (raw || '').split(',').forEach(function(s) {
    const ds = s.trim();
    if (ds && out.indexOf(ds) < 0) out.push(ds);
  });
  return out;
}

function pad2(n: number): string { return String(n).padStart(2, '0'); }

/** 한 달을 그린다. 고른 날짜는 숨은 칸에 쉼표로 이어 두고, 저장할 때 거기서 읽는다. */
function renderWorkerCalendar(li: HTMLElement, year: number, month: number): void {
  const grid = li.querySelector<HTMLElement>('.worker-cal-grid');
  const label = li.querySelector<HTMLElement>('.worker-cal-label');
  const offInp = li.querySelector<HTMLInputElement>('.setting-worker-off-dates');
  const offCount = li.querySelector<HTMLElement>('.worker-off-count');
  if (!grid || !label || !offInp || !offCount) return;

  const offDates = parseOffDates(offInp.value);
  const first = new Date(year, month, 1);
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  grid.innerHTML = '';
  ['일', '월', '화', '수', '목', '금', '토'].forEach(function(d) {
    const hd = document.createElement('div');
    hd.className = 'worker-cal-cell is-header';
    hd.textContent = d;
    grid.appendChild(hd);
  });
  for (let i = 0; i < first.getDay(); i++) {
    const empty = document.createElement('div');
    empty.className = 'worker-cal-cell is-empty';
    grid.appendChild(empty);
  }
  for (let day = 1; day <= daysInMonth; day++) {
    const ds = year + '-' + pad2(month + 1) + '-' + pad2(day);
    const cell = document.createElement('div');
    cell.className = 'worker-cal-cell' + (offDates.indexOf(ds) >= 0 ? ' is-off' : '');
    cell.textContent = String(day);
    cell.dataset.date = ds;
    cell.addEventListener('click', function() {
      const current = parseOffDates(offInp.value);
      const idx = current.indexOf(ds);
      if (idx >= 0) current.splice(idx, 1); else current.push(ds);
      offInp.value = current.join(', ');
      renderWorkerCalendar(li, year, month);
    });
    grid.appendChild(cell);
  }
  label.textContent = year + '-' + pad2(month + 1);
  // 화면에 보이는 달의 휴무만 센다(다른 달 것은 넘겨 보아야 센다).
  const monthPrefix = year + '-' + pad2(month + 1) + '-';
  const inMonth = offDates.filter(function(d) { return d.indexOf(monthPrefix) === 0; });
  offCount.textContent = '휴무 ' + inMonth.length + '일';
}

/** 이번 달부터 그리고, 앞뒤 달로 넘기는 단추를 단다. */
export function initWorkerCalendar(li: HTMLElement): void {
  if (li.dataset.calInitialized) return;
  const today = new Date();
  li.dataset.calYear = String(today.getFullYear());
  li.dataset.calMonth = String(today.getMonth());
  li.dataset.calInitialized = '1';
  ([['.btn-cal-prev', -1], ['.btn-cal-next', 1]] as const).forEach(function(pair) {
    const btn = li.querySelector<HTMLElement>(pair[0]);
    if (!btn) return;
    btn.addEventListener('click', function() {
      let y = Number(li.dataset.calYear);
      let m = Number(li.dataset.calMonth) + pair[1];
      if (m < 0) { m = 11; y -= 1; } else if (m > 11) { m = 0; y += 1; }
      li.dataset.calYear = String(y);
      li.dataset.calMonth = String(m);
      renderWorkerCalendar(li, y, m);
    });
  });
  renderWorkerCalendar(li, today.getFullYear(), today.getMonth());
}
