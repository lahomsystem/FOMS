/** 첨부 창의 분류 단추와 파일 카드. */
import { html, NOTHING } from '../../shell/html';
import type { Html } from '../../shell/html';
import { plain } from './detail-data';
import type { Attachment } from './shared-parts';

const CATEGORIES = {
  measurement: { label: '실측', icon: 'fa-ruler-combined' },
  drawing: { label: '도면', icon: 'fa-drafting-compass' },
  construction: { label: '시공', icon: 'fa-hammer' },
  as: { label: 'AS', icon: 'fa-wrench' },
  production: { label: '생산', icon: 'fa-pen-nib' },
};

export type Category = keyof typeof CATEGORIES;
export type Groups = Record<Category, Attachment[]>;

const KEYS = Object.keys(CATEGORIES) as Category[];

/** 모르는 분류는 실측으로 본다. */
export function categoryOf(name: unknown): Category {
  const key = String(name || '').trim().toLowerCase();
  return KEYS.find((each) => each === key) ?? 'measurement';
}

export function groupFiles(list: readonly Attachment[]): Groups {
  const groups: Groups = { measurement: [], drawing: [], construction: [], as: [], production: [] };
  for (const file of list) {
    const category = categoryOf(file.category);
    groups[category].push({ ...file, category });
  }
  return groups;
}

/** 생산 단추는 파일이 있을 때만 보인다. */
export function tabsHtml(groups: Groups, active: Category): Html {
  const shown = KEYS.filter((key) => key !== 'production' || groups.production.length);
  const tab = (key: Category): Html => {
    const { label, icon } = CATEGORIES[key];
    const on = key === active;
    return html`
      <button type="button" class="btn btn-sm ${on ? 'btn-primary' : 'btn-outline-primary'}" data-attachment-category="${key}">
        <i class="fas ${icon}"></i> ${`${label} `}
        <span class="badge ${on ? 'bg-light text-dark' : 'bg-primary text-white'} ms-1">${groups[key].length}</span>
      </button>`;
  };
  return html`${shown.map(tab)}`;
}

function mediaHtml(file: Attachment, index: number): Html {
  if (file.file_type === 'video') {
    return html`
      <div class="ratio ratio-16x9 bg-dark rounded foms-cons-attach__video">
        <video src="${plain(file.view_url || '#')}" controls preload="metadata"></video>
      </div>`;
  }
  const thumb = plain(file.mid_url || file.thumbnail_view_url || file.view_url || '#');
  return html`<img src="${thumb}" alt="${plain(file.filename)}" class="img-fluid rounded foms-cons-attach__photo" data-attachment-open="${index}">`;
}

function cardHtml(file: Attachment, index: number): Html {
  const name = plain(file.filename);
  const remove = html`
    <button class="btn btn-outline-danger" type="button" title="삭제" data-attachment-delete="${index}">
      <i class="fas fa-trash"></i>
    </button>`;
  return html`
    <div class="col-md-4 col-sm-6 col-12">
      <div class="card h-100">
        <div class="card-body p-2">
          ${mediaHtml(file, index)}
          <div class="d-flex justify-content-between align-items-center mt-2">
            <div class="small text-truncate foms-cons-attach__name" title="${name}">${name}</div>
            <div class="btn-group btn-group-sm">
              <button class="btn btn-outline-secondary" type="button" title="미리보기" data-attachment-open="${index}">
                <i class="fas fa-eye"></i>
              </button>
              <a class="btn btn-outline-primary" href="${plain(file.download_url || '#')}" title="다운로드" target="_blank" rel="noopener">
                <i class="fas fa-download"></i>
              </a>
              ${file.can_delete === true ? remove : NOTHING}
            </div>
          </div>
        </div>
      </div>
    </div>`;
}

export function cardsHtml(groups: Groups, active: Category): Html {
  const list = groups[active];
  if (list.length) return html`${list.map(cardHtml)}`;
  return html`
    <div class="col-12">
      <div class="text-muted small p-3 border rounded bg-light">${CATEGORIES[active].label} 카테고리에 첨부 파일이 없습니다.</div>
    </div>`;
}
