/** 비교 칸을 그린다. 누른 것은 panel.ts 가 `data-dc` 를 보고 처리한다. */
import { type Html, html, NOTHING } from '../../shell/html';
import { type After, afterSending, type Board, type Placed, sameItemOld, type Taken, takenBy } from './choices';
import { NEW } from './files';
import { type Item, itemName, items, type Old, type Picture } from './form';

export interface Shown {
  board: Board;
  /** 지금 크게 보는 줄의 차례. */
  at: number;
  /** 보내면 저절로 빠지는 도면. */
  gone: ReadonlySet<string>;
}

const TAKEN_WORDS: Record<Taken, string> = {
  file: '다른 파일이 바꿉니다',
  sheet: '전달 대기 도면이 바꿉니다. 누르면 그 도면을 빼고 이 파일로 바꿉니다',
  gone: '보내면 빠집니다',
};

const oldOf = ({ olds }: Board, row: Placed): Old | undefined => olds.find(({ key }) => key === row.to);

const titleOf = ({ number, name }: Old): string => `${number}번 · ${name}`;

const namesOf = (refs: string[]): string => refs.map(itemName).filter(Boolean).join(', ');

function placeWords(board: Board, row: Placed): string {
  const old = oldOf(board, row);
  if (old) return `도면 ${old.number} · ${old.name}`;
  return row.to === NEW ? '새로 더하는 도면' : '바꿀 도면 고르기 전';
}

function list({ board, at }: Shown): Html {
  if (board.rows.length < 2) return NOTHING;
  return html`<div class="dc-list">${board.rows.map((row, index) => html`<button type="button" data-dc="at" data-value="${index}" class="${index === at ? 'on' : ''}" aria-pressed="${String(index === at)}">
    <b>${row.name}</b>${placeWords(board, row)}<br>
    <span class="dc-tag ${row.isDone ? 'ok' : 'todo'}">${row.isDone ? '확인함' : '확인 전'}</span>
  </button>`)}</div>`;
}

/** 큰 그림. 그림 파일이 아니면 이름과 여는 단추를 놓는다. */
function bigPicture({ big, isPicture }: Picture, label: string, name: string): Html {
  if (isPicture) {
    return html`<button type="button" class="dc-view" data-dc="zoom" aria-label="${label} 크게 보기"><img src="${big}" alt="${label} ${name}"></button>`;
  }
  return html`<div class="dc-view is-file"><span>${name}</span><a class="btn btn-outline-primary" href="${big}" target="_blank" rel="noopener">열어 보기</a></div>`;
}

function oldSide(board: Board, row: Placed): Html {
  const old = oldOf(board, row);
  if (old) return bigPicture(old, '지금 도면', titleOf(old));
  const isAdding = row.to === NEW;
  return html`<div class="dc-view is-empty">${isAdding ? '새로 더하는 도면이라 견줄 도면이 없습니다.' : '바꿀 도면을 아래에서 골라 주세요.'}</div>`;
}

function pair(board: Board, row: Placed): Html {
  const old = oldOf(board, row);
  return html`<div class="dc-pair">
    <figure class="dc-pic"><figcaption><span class="dc-tag old">지금 도면</span><span>${old ? titleOf(old) : ''}</span></figcaption>${oldSide(board, row)}</figure>
    <figure class="dc-pic is-new"><figcaption><span class="dc-tag new">새 도면</span><span>${row.name}</span></figcaption>${bigPicture(row, '새 도면', row.name)}</figure>
  </div>`;
}

function warning(board: Board, row: Placed): Html {
  const old = sameItemOld(board, row);
  if (!old) return NOTHING;
  return html`<div class="dc-warn">${old.name} 도면이 이미 있습니다. 이대로 보내면 두 장이 모두 남습니다.
    <button type="button" class="btn btn-warning fw-bold" data-dc="to" data-value="${old.key}">${old.number}번 도면과 교체하기</button></div>`;
}

function itemChip({ ref, name, day }: Item, isOn: boolean): Html {
  return html`<button type="button" class="dfx-chip${isOn ? ' is-on' : ''}" data-dc="item" data-value="${ref}" aria-pressed="${String(isOn)}">${name}${day ? html`<small> 시공 ${day}</small>` : NOTHING}</button>`;
}

function itemPart(board: Board, row: Placed): Html {
  if (!board.hasItems || row.to === null) return NOTHING;
  if (row.isAsking) return html`<span class="dc-item ask">어느 제품 도면인가요?</span>${items().map((item) => itemChip(item, row.refs.includes(item.ref)))}`;
  return html`<span class="dc-item">제품: ${namesOf(row.refs)}${oldOf(board, row)?.refs.length ? ' (바꾸는 도면과 같음)' : ''}</span>`;
}

/** 화면 가득 보는 단추. 한쪽만 그림이면 견줄 수 없으므로 무엇이 보이는지와 나머지를 보는 길을 적는다. */
function zoomPart(old: Old | undefined, row: Placed): Html {
  if (!row.isPicture && !old?.isPicture) return NOTHING;
  const isPair = Boolean(old?.isPicture && row.isPicture);
  const words = isPair ? '화면 가득 견줘 보기' : `${row.isPicture ? '새 도면' : '지금 도면'} 화면 가득 보기`;
  const missing = row.isPicture ? '지금 도면' : '새 도면';
  return html`<button type="button" class="btn btn-outline-primary" data-dc="zoom"><i class="fas fa-expand"></i> ${old ? words : '화면 가득 보기'}</button>
    ${old && !isPair ? html`<span class="dc-only">${missing}은 그림 파일이 아니라서 [열어 보기]로 봐 주세요.</span>` : NOTHING}`;
}

function under(board: Board, row: Placed): Html {
  const old = oldOf(board, row);
  const isLeft = board.rows.some((other) => other.id !== row.id && !other.isDone);
  return html`<div class="dc-under">
    ${zoomPart(old, row)}
    ${itemPart(board, row)}
    ${row.isGuess ? html`<button type="button" class="btn btn-primary ms-auto" data-dc="see">${isLeft ? '맞아요, 다음 도면' : '맞아요'}</button>` : NOTHING}
  </div>`;
}

function smallPicture({ small, big, isPicture }: Picture): Html {
  if (!isPicture) return html`<span class="dc-file"><i class="fas fa-file"></i></span>`;
  return html`<img src="${small}" data-full="${big}" alt="" loading="lazy" decoding="async">`;
}

function oldChoice({ board, gone }: Shown, row: Placed, old: Old): Html {
  const taken = takenBy(board, row, old.key, gone);
  const isOn = row.to === old.key;
  return html`<button type="button" class="dc-old${isOn ? ' on' : ''}" data-dc="to" data-value="${old.key}" aria-pressed="${String(isOn)}"${taken === 'file' ? html` disabled` : NOTHING}>
    ${smallPicture(old)}${titleOf(old)}${taken ? html`<small>${TAKEN_WORDS[taken]}</small>` : NOTHING}</button>`;
}

function chooser(shown: Shown, row: Placed): Html {
  const { olds } = shown.board;
  if (!olds.length) return NOTHING;
  if (row.isFixed) return html`<p class="dc-h">같은 마법사 시트의 새 도면이라 이 자리에서 바뀝니다.</p>`;
  const isAdding = row.to === NEW;
  return html`<p class="dc-h">${oldOf(shown.board, row) ? '다른 도면을 바꾸는 것이면 눌러 주세요' : '어느 도면을 바꾸나요?'}</p>
    <div class="dc-olds">${olds.map((old) => oldChoice(shown, row, old))}
      <button type="button" class="dc-old plus${isAdding ? ' on' : ''}" data-dc="to" data-value="${NEW}" aria-pressed="${String(isAdding)}"><i class="fas fa-plus"></i><br>바꾸지 않고<br>새로 더하기</button>
    </div>`;
}

const label = ({ number, name }: After): string => (number ? `${number}번 · ${name}` : name);

/** 다 확인했을 때만 보이는, 보낸 뒤의 도면. */
function after({ board, gone }: Shown): Html {
  if (!board.rows.every(({ isDone }) => isDone)) return NOTHING;
  const result = afterSending(board, gone, itemName);
  const words = (['바뀜', '새로 더함', '그대로', '빠짐'] as const).flatMap((word) => {
    const { length } = result.filter((one) => one.word === word);
    return length ? [`${length}장 ${word}`] : [];
  });
  const out = result.filter(({ kind }) => kind === 'out');
  return html`<div class="dc-after">
    ${out.length ? html`<div class="dc-gone" role="alert">${out.map(label).join(', ')} 도면이 빠집니다. 계속 쓰는 도면이면 파일을 더 올리거나 전달 모드를 교체로 바꿔 주세요.</div>` : NOTHING}
    <p class="dc-h">보내고 나면: ${words.join(' · ')}</p>
    <ul>${result.map((one) => html`<li class="${one.kind}">${smallPicture(one.picture)}<span class="dc-tag ${one.kind}">${one.word}</span> ${label(one)}</li>`)}</ul>
  </div>`;
}

export function panelHtml(shown: Shown): Html {
  const row = shown.board.rows[shown.at];
  if (!row) return NOTHING;
  return html`<div class="dc-work${shown.board.rows.length > 1 ? ' has-list' : ''}">${list(shown)}<div>
    ${warning(shown.board, row)}${pair(shown.board, row)}${under(shown.board, row)}${chooser(shown, row)}
  </div></div>${after(shown)}`;
}
