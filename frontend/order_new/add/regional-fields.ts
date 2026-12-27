/** 지방 주문으로 정하면 관리 칸을 펼치고, 협력사 시공이면 발송 확인 칸도 보여 준다. */
import { field } from './field';

const PARTNER = '협력사 시공';

function uncheck(box: HTMLInputElement | null): void {
  if (box) box.checked = false;
}

export function startRegionalFields(): void {
  const regional = field('is_regional');
  const fields = document.getElementById('regional_fields');
  const type = document.querySelector<HTMLSelectElement>('#construction_type');
  if (fields) {
    regional?.addEventListener('change', () => {
      fields.classList.toggle('d-none', !regional.checked);
      if (regional.checked) return;
      fields.querySelectorAll<HTMLInputElement>('input[type="checkbox"]').forEach(uncheck);
      if (type) type.value = '';
    });
  }
  type?.addEventListener('change', () => {
    const partner = type.value === PARTNER;
    document.getElementById('cargo-sent-div')?.classList.toggle('d-none', !partner);
    document.getElementById('construction-info-div')?.classList.toggle('d-none', !partner);
    if (partner) return;
    uncheck(field('regional_cargo_sent'));
    uncheck(field('regional_construction_info_sent'));
  });
}
