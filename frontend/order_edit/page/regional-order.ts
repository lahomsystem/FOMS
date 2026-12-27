/** 지방 주문이면 관리 칸을 펼치고, 체크한 만큼 진행률을 보여 준다. */
const PARTNER = '협력사 시공';

const show = (element: HTMLElement | null, on: boolean): void => {
  if (element) element.style.display = on ? 'block' : 'none';
};

function barColor(percent: number): string {
  if (percent === 100) return 'bg-success';
  if (percent >= 60) return 'bg-info';
  return percent >= 30 ? 'bg-warning' : 'bg-danger';
}

/** 숨은 칸의 네모는 세지 않는다. */
function isCounted(box: HTMLInputElement): boolean {
  const line = box.closest('.form-check');
  return line !== null && window.getComputedStyle(line).display !== 'none';
}

function updateProgress(): void {
  const boxes = [...document.querySelectorAll<HTMLInputElement>('.regional-checkbox')].filter(isCounted);
  const done = boxes.filter((box) => box.checked).length;
  const percent = Math.round((done / boxes.length) * 100) || 0;
  const bar = document.getElementById('progress-bar');
  const text = document.getElementById('progress-text');
  if (bar) {
    bar.style.width = `${percent}%`;
    bar.setAttribute('aria-valuenow', String(percent));
    bar.className = `progress-bar ${barColor(percent)}`;
  }
  if (text) text.textContent = `${done}/${boxes.length} 완료`;
}

function startSection(): void {
  const regional = document.querySelector<HTMLInputElement>('#is_regional');
  const section = document.getElementById('regional-management-section');
  if (!regional || !section) return;
  const update = (): void => show(section, regional.checked);
  update();
  regional.addEventListener('change', update);
}

export function startRegionalOrder(): void {
  startSection();
  const type = document.querySelector<HTMLSelectElement>('#construction_type');
  const showPartnerSteps = (): void => {
    if (type) {
      show(document.getElementById('cargo-sent-div'), type.value === PARTNER);
      show(document.getElementById('construction-info-div'), type.value === PARTNER);
    }
    updateProgress();
  };
  type?.addEventListener('change', showPartnerSteps);
  document.querySelectorAll('.regional-checkbox').forEach((box) => box.addEventListener('change', updateProgress));
  showPartnerSteps();
}
