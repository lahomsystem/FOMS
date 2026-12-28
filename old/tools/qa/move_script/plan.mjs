/** 표대로 새 파일의 글을 만든다. 디스크에는 쓰지 않는다. */
import { compareAll, judgeAll } from '../same_script/run.mjs';
import { WrongTable, findOld, pairUp, readNewFiles } from '../same_script/table.mjs';
import { writtenUnitOf } from '../same_script/units.mjs';
import { importLines, readNames } from './names.mjs';
import { Piece } from './piece.mjs';
import { Source } from './source.mjs';
import { settleVars } from './vars.mjs';

/** 옮길 것 → 표의 줄. 타입이 있는 옛 파일이면 타입이 남은 글의 것이라, 떼어 낸 글에도 타입이 남는다. */
function readMoved(entries, oldFiles) {
  const moved = new Map();
  for (const entry of entries) {
    const unit = writtenUnitOf(findOld(entry, oldFiles));
    if (moved.has(unit)) throw new WrongTable(`${moved.get(unit).entry} 와 ${entry.entry} 는 같은 것이다. 하나만 적는다`);
    moved.set(unit, entry);
  }
  return moved;
}

function refuseNested(moved) {
  for (const [unit, { entry }] of moved) {
    for (let up = unit.parent; up; up = up.parent) {
      if (moved.has(up)) throw new WrongTable(`${entry} 는 함께 옮기는 ${up.path} 안에 있다. 둘 가운데 하나만 적는다`);
    }
  }
}

function headerOf(about) {
  if (!about) return [];
  const lines = about.trim().split('\n');
  return [lines.length === 1 ? `/** ${lines[0]} */` : `/**\n${lines.map((line) => ` * ${line}`.trimEnd()).join('\n')}\n */`];
}

export class Plan {
  /** `abouts` 는 새 파일 → 맨 위에 적을 설명이다. */
  constructor(entries, oldFiles, abouts = {}) {
    Object.assign(this, { entries, oldFiles, abouts, kept: [] });
    this.moved = readMoved(entries, oldFiles);
    refuseNested(this.moved);
    const sources = new Map([...oldFiles].map(([path, file]) => [path, new Source(file.typed ?? file)]));
    this.pieces = [...this.moved].map(([unit, entry]) => new Piece(sources.get(entry.path), entry, unit, readNames(unit.file, unit, this.moved)));
    this.targets = [...new Set(entries.map((one) => one.target))];
    this.#share();
  }

  /** 다른 새 파일에서 쓰는 것에 표시한다. */
  #share() {
    const used = new Set(this.pieces.flatMap((piece) => this.#fromOthers(piece)).map(({ unit }) => unit));
    for (const piece of this.pieces) piece.isShared = used.has(piece.unit);
  }

  #fromOthers(piece) {
    return piece.names.uses.filter(({ unit }) => this.moved.get(unit).target !== piece.entry.target);
  }

  /** 다른 파일로 갈라져 값을 넣을 수 없게 된 변수들. */
  get writtenFromOthers() {
    return this.pieces.flatMap((piece) => this.#fromOthers(piece).filter((one) => one.isWritten).map(({ unit }) => ({ piece, unit })));
  }

  textOf(target) {
    const paths = [...this.oldFiles.keys()];
    const order = (piece) => paths.indexOf(piece.entry.path);
    const pieces = this.pieces.filter((one) => one.entry.target === target)
      .sort((a, b) => order(a) - order(b) || a.unit.owner.start - b.unit.owner.start);
    const imports = importLines(target, pieces.flatMap((piece) => this.#fromOthers(piece)).map(({ unit }) => this.moved.get(unit)));
    const top = [...headerOf(this.abouts[target]), ...imports].join('\n');
    const body = pieces.map((piece, i) => `${i && !piece.follows(pieces[i - 1]) ? '\n' : ''}${piece.text}\n`).join('');
    return `${top ? `${top}\n\n` : ''}${body}`.replaceAll('\r\n', '\n');
  }

  /** 지금 글을 옛 파일과 견줘, 옛 것마다 다른 까닭들을 준다. */
  async #reasons() {
    const newFiles = await readNewFiles(this.entries, (path) => this.textOf(path));
    const pairs = judgeAll(pairUp(this.entries, { oldFiles: this.oldFiles, newFiles }), newFiles);
    return new Map(pairs.map(({ old, spots }) => [writtenUnitOf(old), spots.map((spot) => spot.reason)]));
  }

  /** 바꿀 수 있는 `var` 를 모두 바꾼 뒤, 다 된 글을 { 새 파일 → 글 } 로 준다. */
  async finish() {
    this.kept = await settleVars(this.pieces, () => this.#reasons());
    return new Map(this.targets.map((target) => [target, this.textOf(target)]));
  }
}

/** 다 된 글을 옛 파일과 견준 결과. `readOld` 는 경로를 받아 옛 글을 주고, `pages` 는 새 템플릿들이다. */
export const compareTexts = (entries, readOld, texts, pages = []) => compareAll(entries, { old: readOld, now: (path) => texts.get(path), pages });
