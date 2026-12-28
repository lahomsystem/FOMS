/**
 * 파일로 올린 도면마다 바꿀 도면을 고르는 칸.
 *
 * 고른 것은 차례가 아니라 파일에 묶는다. 그래야 파일 하나를 빼도 나머지 파일이 고른 것이 밀리지 않는다.
 * 다른 파일이 고른 도면은 서버도 받지 않으므로 단추를 끈다.
 */
import { FilePreviews, thumbBox } from './picks-thumb';
import { headReplacingAll, type Taken, whyOff, whyOffReplacingAll } from './picks-words';

/** 바꿀 도면 없이 새로 더한다는 뜻으로 서버에 보내는 값. */
export const NEW = 'NEW';

/** 지금 도면 한 장. */
interface Current {
  key: string;
  sheet_id?: string | null;
  filename?: string | null;
}

export interface PickOptions {
  /** 파일마다 한 줄씩 그릴 칸. */
  rows(): HTMLElement | null;
  /** 바깥 칸. 올린 파일이 없으면 감춘다. */
  wrap(): HTMLElement | null;
  files(): File[];
  currents(): Current[];
  /** 함께 보내려고 고른 전달 대기 시트. 이 시트가 바꿀 도면은 고를 수 없다. */
  blockedSheets?(): string[];
  /** 함께 보내는 시트가 바꾸거나 빼는 도면. */
  blockedKeys?(): string[];
  /** 전달 대기 시트를 이번 전달에서 뺀다. 없으면 그 시트가 바꿀 도면의 단추는 꺼진 채로 둔다. */
  releaseSheet?(sheetId: string | null | undefined, key: string): void;
  onChange?(): void;
  /** 전달 방식. */
  mode?(): string;
}

interface Chip {
  label: string;
  value: string;
  current?: Current;
}

/** 올리기를 마친 파일. */
interface Uploaded {
  filename?: string;
}

/** 파일마다 붙이는 열쇠. 같은 파일을 두 번 올리면 몇 번째인지로 가른다. */
export function fileKeys(files: File[]): string[] {
  const seen = new Map<string, number>();
  return files.map(({ name, size, lastModified }) => {
    const base = [name, size, lastModified].join('|');
    const count = (seen.get(base) ?? 0) + 1;
    seen.set(base, count);
    return `${base}#${count}`;
  });
}

function div(className: string, ...children: (Node | string)[]): HTMLElement {
  const element = document.createElement('div');
  element.className = className;
  element.append(...children);
  return element;
}

function currentThumb({ key, filename }: Current): HTMLElement {
  return thumbBox(`/api/files/view/${key}`, filename || key.split('/').pop() || '');
}

class Picks {
  /** 파일 열쇠 → 고른 도면 key 또는 NEW. */
  private readonly picks = new Map<string, string>();
  private readonly previews = new FilePreviews();
  /** 전체 교체가 아닐 때 되돌릴 머리 글. */
  private firstHead: string | null = null;

  constructor(private readonly opts: PickOptions) {}

  reset(): void {
    this.picks.clear();
    this.previews.keepOnly([]);
  }

  list(): string[] {
    return fileKeys(this.opts.files()).map((key) => this.picks.get(key) || '');
  }

  render(): void {
    const rows = this.opts.rows();
    const wrap = this.opts.wrap();
    if (!rows || !wrap) return;
    const files = this.opts.files();
    const keys = fileKeys(files);
    this.previews.keepOnly(keys);
    this.dropStale(keys);
    rows.textContent = '';
    this.renderHead(wrap, files.length);
    files.forEach((file, index) => rows.appendChild(this.row(file, keys[index] ?? '')));
    wrap.hidden = !files.length;
  }

  /** 올린 파일에 고른 도면(replace_of)을 적는다. 올리지 못한 파일이 있으면 차례가 어긋나므로 이름으로 짝을 짓는다. */
  attach(created: Uploaded[] | null | undefined, originals: ArrayLike<File> | null | undefined): Uploaded[] {
    const files = Array.from(originals ?? []);
    const keys = fileKeys(files);
    const used = new Set<number>();
    const uploaded = created ?? [];
    return uploaded.map((each, at) => {
      const index = uploaded.length === files.length ? at : files.findIndex((file, i) => !used.has(i) && file.name === each.filename);
      if (index < 0) return each;
      used.add(index);
      return { ...each, replace_of: this.picks.get(keys[index] ?? '') || '' };
    });
  }

  /** 빠진 파일이 고른 것과, 이제 고를 수 없는 것을 지운다. */
  private dropStale(keys: string[]): void {
    [...this.picks.keys()].filter((key) => !keys.includes(key)).forEach((key) => this.picks.delete(key));
    keys.forEach((key) => {
      const pick = this.picks.get(key);
      if (pick && pick !== NEW && this.takenFor(key).has(pick)) this.picks.delete(key);
    });
  }

  /** 이 파일이 그대로는 고를 수 없는 도면과 그 까닭. */
  private takenFor(fileKey: string): Taken {
    const { opts } = this;
    const sheets = opts.blockedSheets?.() ?? [];
    const taken: Taken = new Map((opts.blockedKeys?.() ?? []).map((key) => [key, 'sheet']));
    opts.currents().forEach(({ key, sheet_id: sheet }) => {
      if (sheet && sheets.includes(sheet)) taken.set(key, opts.releaseSheet ? 'own' : 'sheet');
    });
    this.picks.forEach((pick, key) => {
      if (key !== fileKey && pick !== NEW && !taken.has(pick)) taken.set(pick, 'file');
    });
    return taken;
  }

  private isReplacingAll(): boolean {
    return String(this.opts.mode?.() ?? '').toUpperCase() === 'REPLACE_ALL';
  }

  private renderHead(wrap: HTMLElement, fileCount: number): void {
    const head = wrap.querySelector('.dfx-pick-head');
    if (!head) return;
    this.firstHead ??= head.textContent;
    head.textContent = this.isReplacingAll() ? headReplacingAll(this.opts.currents().length, fileCount) : this.firstHead;
  }

  private row(file: File, fileKey: string): HTMLElement {
    const taken = this.takenFor(fileKey);
    const chips = this.opts.currents().map((current, index): Chip => ({ label: `도면 ${index + 1}`, value: current.key, current }));
    const row = div('dfx-pick-row',
      div('dfx-pick-name', this.previews.thumbOf(file, fileKey), file.name),
      div('dfx-pick-chips', ...[...chips, { label: '새 도면', value: NEW }].map((chip) => this.chip(chip, fileKey, taken))));
    const why = this.why(taken);
    if (why) row.append(div('dfx-pick-why', why));
    return row;
  }

  private why(taken: Taken): string {
    const keys = this.opts.currents().map((current) => current.key);
    return this.isReplacingAll() ? whyOffReplacingAll(taken, keys, (key) => this.takerOf(key)) : whyOff(taken, keys);
  }

  /** 그 도면을 이어받는 파일의 이름. */
  private takerOf(key: string): string {
    return this.opts.files()[this.list().indexOf(key)]?.name ?? '';
  }

  private chip({ label, value, current }: Chip, fileKey: string, taken: Taken): HTMLElement {
    const isOn = this.picks.get(fileKey) === value;
    const isDropped = Boolean(current) && this.isReplacingAll() && !this.list().includes(value);
    const why = value === NEW ? undefined : taken.get(value);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `dfx-chip${isOn ? ' is-on' : ''}${current ? ' has-thumb' : ''}${isDropped ? ' is-dropped' : ''}`;
    if (current) button.append(currentThumb(current));
    button.append(label);
    if (isDropped) button.append(droppedMark());
    button.disabled = Boolean(why) && why !== 'own';
    button.setAttribute('aria-pressed', String(isOn));
    button.addEventListener('click', () => {
      if (why === 'own') this.opts.releaseSheet?.(current?.sheet_id, value);
      this.picks.set(fileKey, value);
      this.render();
      this.opts.onChange?.();
    });
    return button;
  }
}

/** 전체 교체에서 어느 파일도 이어받지 않아 빠지는 도면에 붙인다. */
function droppedMark(): HTMLElement {
  const mark = document.createElement('span');
  mark.className = 'dfx-chip-drop';
  mark.textContent = ' 빠짐';
  return mark;
}

/** 고르기 하나를 만든다. 창을 열 때와 주문이 바뀔 때 부르는 쪽이 `reset` 한다. */
export function create(opts: PickOptions) {
  const picks = new Picks(opts);
  return {
    render: () => { picks.render(); },
    reset: () => { picks.reset(); },
    list: () => picks.list(),
    missing: () => picks.list().some((pick) => !pick),
    attach: (created: Uploaded[] | null | undefined, originals: ArrayLike<File> | null | undefined) => picks.attach(created, originals),
  };
}
