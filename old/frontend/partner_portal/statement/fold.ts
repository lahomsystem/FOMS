/** 휴대폰에서 제품이 둘 이상이면 묶음을 접는다. 제품 줄과 소계만 보이고, 제품 줄을 누르면 펴진다. */
export function foldGroups(root: HTMLElement): void {
  const groups = root.querySelectorAll<HTMLElement>('.pp-sv__sheet .psf-lines tbody');
  if (groups.length > 1 && window.matchMedia('(max-width: 600px)').matches) groups.forEach(foldGroup);
}

function foldGroup(tbody: HTMLElement): void {
  const head = tbody.querySelector<HTMLElement>('.psf-lines__group th');
  if (!head) return;
  tbody.classList.add('is-folded');
  head.setAttribute('role', 'button');
  head.setAttribute('aria-expanded', 'false');
  head.tabIndex = 0;
  const toggle = () => head.setAttribute('aria-expanded', tbody.classList.toggle('is-folded') ? 'false' : 'true');
  head.addEventListener('click', toggle);
  head.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Enter' && ev.key !== ' ') return;
    ev.preventDefault();
    toggle();
  });
}
