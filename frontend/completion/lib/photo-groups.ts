/** 둘 이상이 시공한 집의 시공 사진을 시공자마다 묶어 그린다. 묶음과 사진 차례는 서버가 정한다. */
import { html, NOTHING, type Html } from '../../shell/html';
import type { Photo, ViewerOrder } from './types';

/** 시공자 묶음에 돌아가며 쓰는 색. */
const TONES = ['is-tone-1', 'is-tone-2', 'is-tone-3', 'is-tone-4'] as const;

interface Group {
  name: string;
  /** 이 묶음의 시공자. 함께 맡은 제품이면 두 사람이다. */
  people: readonly string[];
  note: string;
  count: number;
  /** 첫 사진이 그 집 시공 사진에서 몇째인가. */
  from: number;
  isWorker: boolean;
  tone: string;
}

/** 시공자가 아닌 묶음(사무실 · 여러 제품이 함께 나온 사진)은 색 하나로 모은다. */
export function photoGroups(order: ViewerOrder): Group[] {
  let from = 0;
  return (order.photo_groups ?? []).map(({ kind, name, people = [name], note, photo_ids: ids }, i) => {
    const isWorker = kind === 'worker';
    const group = { name, people, note, count: ids.length, from, isWorker, tone: (isWorker && TONES[i % TONES.length]) || 'is-tone-etc' };
    from += ids.length;
    return group;
  });
}

/** 이름 · 맡은 제품 · 장수 머리줄 아래 그 사람 사진. `thumbs` 가 사진 단추를 그린다. */
export function groupedPhotos(order: ViewerOrder, photos: readonly Photo[], thumbs: (part: readonly Photo[], from: number) => Html): Html[] {
  return photoGroups(order).map(({ name, note, count, from, tone }) => html`<section class="foms-cmp-pgroup ${tone}">
    <h3 class="foms-cmp-pgroup__head"><b>${name}</b><span>${note}</span><i>${count ? `사진 ${count}장` : '사진 없음'}</i></h3>
    ${count ? thumbs(photos.slice(from, from + count), from) : html`<p class="foms-cmp-pgroup__none">올린 사진이 없습니다</p>`}
  </section>`);
}

/** 큰 사진 아래의 띠: 누구의 어느 제품 사진이고 그 사람 사진 가운데 몇째인가. */
export function shotOwner(order: ViewerOrder, index: number): Html {
  const group = photoGroups(order).find(({ from, count }) => index >= from && index < from + count);
  if (!group) return NOTHING;
  const { name, note, count, from, tone } = group;
  return html`<div class="foms-cmp-viewer__who ${tone}"><b>${name}</b> ${note ? `${note} · ` : '· '}${index - from + 1}/${count}장</div>`;
}

/** 작은 사진 줄을 이름마다 나눈다. `chips` 는 사진 차례대로 그린 단추이고 고객 사인은 맨 뒤다. */
export function groupedStrip(order: ViewerOrder, chips: readonly Html[]): Html[] {
  const groups = photoGroups(order);
  const grouped = groups.reduce((sum, { count }) => sum + count, 0);
  return [
    ...groups.filter(({ count }) => count).map(({ name, count, from, tone }) => html`<div class="foms-cmp-viewer__set ${tone}">
      <span>${name} ${count}</span><div>${chips.slice(from, from + count)}</div>
    </div>`),
    ...chips.slice(grouped),
  ];
}

/** 사진을 올리지 않은 시공자인가. */
export function hasNoPhoto(order: ViewerOrder, worker: string): boolean {
  const mine = photoGroups(order).filter(({ people, isWorker }) => isWorker && people.includes(worker));
  return mine.length > 0 && mine.every(({ count }) => !count);
}
