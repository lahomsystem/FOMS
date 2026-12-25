/** 바꾼 까닭을 모아 보여 준다. 세는 일은 서버가 하고 화면은 그리기만 한다. */

interface Stats {
  required: number;
  attached: number;
  skipped: number;
  by_code: { label: string; count: number }[];
}

interface Page {
  endpoint: string | undefined;
  rows: HTMLElement;
  summary: HTMLElement;
  daysSelect: HTMLSelectElement;
}

/** 요약 타일 1개. */
function tile(label: string, value: number, tone?: string) {
  const col = document.createElement('div');
  col.className = 'col-6 col-md-3';
  const box = document.createElement('div');
  box.className = 'border rounded p-2 text-center' + (tone ? ' ' + tone : '');
  const num = document.createElement('div');
  num.className = 'fs-4 fw-bold';
  num.textContent = String(value);
  const cap = document.createElement('div');
  cap.className = 'small text-muted';
  cap.textContent = label;
  box.appendChild(num);
  box.appendChild(cap);
  col.appendChild(box);
  return col;
}

function render(page: Page, data: Stats) {
  const { summary, rows } = page;
  summary.textContent = '';
  summary.appendChild(tile('사유를 물은 저장', data.required));
  summary.appendChild(tile('사유가 붙은 저장', data.attached));
  summary.appendChild(tile('미입력', data.skipped, data.skipped ? 'border-warning' : ''));
  const rate = data.required ? Math.round((data.attached / data.required) * 100) : 0;
  summary.appendChild(tile('입력률(%)', rate));

  rows.textContent = '';
  data.by_code.forEach(function (entry) {
    const tr = document.createElement('tr');
    const label = document.createElement('td');
    label.textContent = entry.label;
    const count = document.createElement('td');
    count.className = 'text-end';
    count.textContent = String(entry.count);
    tr.appendChild(label);
    tr.appendChild(count);
    rows.appendChild(tr);
  });
}

function load(page: Page) {
  const url = page.endpoint + '?days=' + encodeURIComponent(page.daysSelect.value);
  fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
    .then(function (res) { return res.json(); })
    .then(function (payload) {
      if (!payload || payload.success !== true) throw new Error(payload && payload.error);
      render(page, payload.data);
    })
    .catch(function (error: Error) {
      page.rows.textContent = '';
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 2;
      td.className = 'text-danger';
      td.textContent = '집계를 불러오지 못했습니다: ' + (error.message || '');
      tr.appendChild(td);
      page.rows.appendChild(tr);
    });
}

export function startChangeReasonStats(): void {
  const root = document.getElementById('change-reason-stats');
  if (!root) return;

  // 세 자리는 집계 화면 틀에 늘 있다.
  const page: Page = {
    endpoint: root.dataset.endpoint,
    rows: root.querySelector<HTMLElement>('[data-role="rows"]')!,
    summary: root.querySelector<HTMLElement>('[data-role="summary"]')!,
    daysSelect: root.querySelector<HTMLSelectElement>('[data-role="days"]')!
  };

  page.daysSelect.addEventListener('change', function () { load(page); });
  load(page);
}
