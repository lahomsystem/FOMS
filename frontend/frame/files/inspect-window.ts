/** 검수 사진 크게 보기 창의 모양. */

export interface Photo {
  url?: string;
  mid?: string;
  by?: string;
  at?: string;
  title?: string;
  sub?: string;
  fresh?: boolean;
}

export interface Shown {
  box: HTMLDivElement;
  roll: HTMLDivElement;
  photos: Photo[];
  i: number;
  opener?: HTMLElement | null;
  title: HTMLElement;
  sub: HTMLElement;
  count: HTMLElement;
  by: HTMLElement;
  prev: HTMLButtonElement;
  next: HTMLButtonElement;
}

export interface Actions {
  step(by: number): void;
  close(keepFocus?: unknown): void;
  settle(): void;
  onDelete?: ((index: number) => void) | null;
  index(): number;
}

function el<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, cls?: string, text?: string): HTMLElementTagNameMap[Tag] {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text) node.textContent = text;
  return node;
}

function button(text: string, label: string, act: (event: Event) => void, cls?: string): HTMLButtonElement {
  const made = el('button', cls, text);
  made.type = 'button';
  if (label) made.setAttribute('aria-label', label);
  made.addEventListener('click', act);
  return made;
}

function slide(photo: Photo): HTMLDivElement {
  const cell = el('div');
  const image = el('img');
  image.src = (photo.mid || photo.url) as string;
  image.alt = '검수 사진, 누르면 확대';
  image.addEventListener('click', () => {
    // 확대하면 원본으로 바꾼다.
    if (image.classList.toggle('is-big') && photo.url && image.getAttribute('src') !== photo.url) image.src = photo.url;
  });
  cell.appendChild(image);
  return cell;
}

export function makeShown(photos: Photo[], opener: HTMLElement | null | undefined, actions: Actions): Shown {
  const box = el('div', 'insp-v');
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', '검수 사진 크게 보기');
  return {
    box, roll: el('div', 'insp-v__roll'), photos, i: 0, opener,
    title: el('b'), sub: el('span'), count: el('b'), by: el('span'),
    prev: button('‹', '이전 사진', () => actions.step(-1)),
    next: button('›', '다음 사진', () => actions.step(1)),
  };
}

function topBar(shown: Shown, actions: Actions): { top: HTMLDivElement; closer: HTMLButtonElement } {
  const top = el('div', 'insp-v__top');
  const head = el('div');
  head.append(shown.title, shown.sub);
  top.appendChild(head);
  const { onDelete } = actions;
  if (onDelete) top.appendChild(button('사진 지우기', '', () => onDelete(actions.index()), 'insp-v__del'));
  const closer = button('×', '닫기', actions.close);
  top.appendChild(closer);
  return { top, closer };
}

function fillRoll(shown: Shown, settle: () => void): void {
  const { roll, photos } = shown;
  roll.tabIndex = 0;
  roll.setAttribute('role', 'group');
  roll.setAttribute('aria-label', '검수 사진');
  photos.forEach((photo) => roll.appendChild(slide(photo)));
  let timer = 0; // scrollend 가 없는 사파리에서도 똑같이 움직이게 한다.
  roll.addEventListener('scroll', () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(settle, 120);
  }, { passive: true });
}

function bottomBar(shown: Shown): HTMLDivElement {
  const bottom = el('div', 'insp-v__bot');
  const foot = el('div');
  foot.append(shown.count, shown.by);
  bottom.append(shown.prev, foot, shown.next);
  return bottom;
}

/** 창을 다 짜 맞추고, 처음에 초점을 줄 [닫기] 단추를 돌려준다. */
export function fillWindow(shown: Shown, actions: Actions): HTMLButtonElement {
  const { top, closer } = topBar(shown, actions);
  fillRoll(shown, actions.settle);
  shown.box.append(top, shown.roll, bottomBar(shown));
  // 창 안의 누름이 아래 화면으로 이어지지 않게 한다.
  shown.box.addEventListener('click', (event) => event.stopPropagation());
  return closer;
}
