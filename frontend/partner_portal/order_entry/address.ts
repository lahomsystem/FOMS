/** 주소를 찾아 현장 주소 칸에 넣는 창. */
import { closeSheet } from '../shell/sheet';
import { need } from '../statement/dom';

interface Place { road_address_name?: string; address_name?: string; building_name?: string; region_3depth_name?: string }
interface Found { success?: boolean; message?: string; results?: Place[] }
type Pick = (btn: HTMLElement, value: string) => void;

function resultRow(r: Place, onPick: Pick): HTMLElement {
  const base = r.road_address_name || r.address_name || '-';
  const main = r.building_name ? base + ', ' + r.building_name : base;
  const sub = [r.building_name, r.region_3depth_name].filter(Boolean).join(' · ');
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'list-group-item list-group-item-action';
  const title = document.createElement('div');
  title.className = 'fw-semibold';
  title.textContent = main;
  btn.appendChild(title);
  if (sub) {
    const note = document.createElement('div');
    note.className = 'small text-muted';
    note.textContent = sub;
    btn.appendChild(note);
  }
  btn.addEventListener('click', function () { onPick(btn, main); });
  return btn;
}

/** 찾은 주소를 줄로 채우고, 창에 보일 말을 돌려준다. */
async function search(url: string, q: string, results: HTMLElement, pick: Pick): Promise<string> {
  try {
    const response = await fetch(`${url}?${new URLSearchParams({ q, size: '10' })}`, { credentials: 'same-origin' });
    const data = await response.json() as Found | null;
    if (!data?.success) return data?.message || '주소를 찾지 못했습니다. 잠시 뒤 다시 해 주세요.';
    const list = data.results ?? [];
    list.forEach((place) => results.append(resultRow(place, pick)));
    return list.length
      ? `${list.length}건 찾았습니다. 주소를 고르고 상세주소를 넣은 뒤 "입력"을 눌러 주세요.`
      : '찾은 주소가 없습니다. 검색어를 바꿔 보세요.';
  } catch {
    return '주소를 찾지 못했습니다. 잠시 뒤 다시 해 주세요.';
  }
}

/** 창을 열 때마다 지난번에 찾던 것을 비우고, 지금 적힌 주소를 검색어로 넣는다. */
function onOpen(modal: HTMLElement, reset: () => void): void {
  document.addEventListener('click', (ev) => {
    if (!(ev.target as Element).closest(`[data-pp-sheet-open="${modal.id}"]`)) return;
    reset();
    // 창을 여는 쪽이 첫 칸(닫기 단추)에 둔 포커스를 검색어로 옮긴다.
    window.setTimeout(() => need(modal, '[data-pp-address-query]').focus(), 0);
  });
  modal.addEventListener('click', (ev) => {
    if (ev.target === modal) closeSheet(modal);
  });
}

export function bindAddress(modal: HTMLElement): void {
  const target = document.getElementById(modal.getAttribute('data-pp-address-target')!) as HTMLInputElement | null;
  if (!target) return;
  const query = need<HTMLInputElement>(modal, '[data-pp-address-query]');
  const detail = need<HTMLInputElement>(modal, '[data-pp-address-detail]');
  const status = need(modal, '[data-pp-address-status]');
  const results = need(modal, '[data-pp-address-results]');
  let picked = '';

  const pick: Pick = (btn, value) => {
    picked = value;
    results.querySelectorAll('.list-group-item').forEach((row) => row.classList.toggle('active', row === btn));
  };
  const find = async (): Promise<void> => {
    const q = query.value.trim();
    if (!q) return;
    picked = '';
    status.textContent = '검색 중…';
    results.textContent = '';
    status.textContent = await search(modal.getAttribute('data-pp-address-url')!, q, results, pick);
  };
  const apply = (): void => {
    const full = [picked, detail.value.trim()].filter(Boolean).join(' ');
    if (!full) { status.textContent = '주소를 고르거나 상세주소를 넣어 주세요.'; return; }
    target.value = full;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    closeSheet(modal);
  };

  onOpen(modal, () => {
    picked = '';
    query.value = target.value;
    detail.value = '';
    status.textContent = '';
    results.textContent = '';
  });
  need(modal, '[data-pp-address-search]').addEventListener('click', () => void find());
  need(modal, '[data-pp-address-apply]').addEventListener('click', apply);
  query.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Enter') return;
    ev.preventDefault();
    void find();
  });
}
