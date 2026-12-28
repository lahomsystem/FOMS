/** 옮길 표와 표에 적힌 파일을 읽어 함수끼리 짝을 짓는다. */
import { execFileSync } from 'node:child_process';
import { globSync, readFileSync } from 'node:fs';
import { readScopes } from './scopes.mjs';
import { parseScript, templateOf } from './screen.mjs';
import { BrokenSource, parseNew, parseOld } from './tree.mjs';
import { collectUnits, findUnits, typedLinesOf } from './units.mjs';

const ENTRY = /^([^:]+):([^:\s]+)(?:\s+as\s+(\S+))?$/;
const PAGE = /\.html?$/;
const SCRIPT = /\.(?:ts|js|mjs)$/;

/** 표가 틀려 견줄 수 없다. */
export class WrongTable extends Error {}

const isPlain = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

function readEntry(target, entry) {
  const found = typeof entry === 'string' ? ENTRY.exec(entry.trim()) : null;
  if (!found) throw new WrongTable(`${target}: "${entry}" 를 읽을 수 없다. "파일:함수" 나 "파일:함수 as 새이름" 으로 적는다`);
  const [, path, name, renamed] = found;
  if (name.startsWith('@') && !renamed) throw new WrongTable(`${target}: "${entry}" 는 이름 없는 함수라 "as 새이름" 이 있어야 한다`);
  return { target, entry, path, name, newName: renamed ?? name.replace(/@\d+$/, '').split('.').at(-1) };
}

function readJson(path) {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    throw new WrongTable(`${path} 를 읽지 못했다: ${error.message}`);
  }
}

/** 표에서 스크립트 줄만 고른다. 파이썬 파일은 move_code.py 의 몫이다. `path` 는 틀린 표를 알릴 때만 쓴다. */
export function readMoves(table, path) {
  const { moves } = table ?? {};
  if (!isPlain(moves)) throw new WrongTable(`${path} 에 "moves" 가 없다`);
  const entries = Object.entries(moves).filter(([target]) => SCRIPT.test(target)).flatMap(([target, move]) => {
    if (!Array.isArray(move?.from) || !move.from.length) throw new WrongTable(`${target}: "from" 에 옮길 것을 적어야 한다`);
    return move.from.map((entry) => readEntry(target, entry));
  });
  if (!entries.length) throw new WrongTable(`${path} 에 옮길 스크립트가 없다`);
  for (const key of [(one) => `${one.path}:${one.name}`, (one) => `${one.target}:${one.newName}`]) {
    const twice = entries.map(key).find((name, i, all) => all.indexOf(name) !== i);
    if (twice) throw new WrongTable(`${twice} 가 표에 두 번 있다`);
  }
  return entries;
}

export const readTable = (path) => readMoves(readJson(path), path);

/** 새 스크립트가 data-* 를 읽을 새 템플릿들([경로, 글]). 표가 만드는 템플릿과 "screens" 에 적은 것이다. 아직 없는 파일은 뺀다. */
export function readPages(path) {
  const { moves, screens = [] } = readJson(path);
  if (!Array.isArray(screens)) throw new WrongTable(`${path}: "screens" 에는 경로를 목록으로 적는다`);
  const paths = new Set(globSync([...Object.keys(moves), ...screens]).map((one) => one.replaceAll('\\', '/')).filter((one) => PAGE.test(one)));
  return [...paths].sort().map((one) => [one, readFileSync(one, 'utf8')]);
}

/** 새 파일마다 맨 위에 적을 설명(표의 "about"). */
export const readAbouts = (path) => Object.fromEntries(Object.entries(readJson(path).moves).map(([target, { about }]) => [target, about]));

function readOldText(path, commit) {
  try {
    if (!commit) return readFileSync(path, 'utf8');
    return execFileSync('git', ['show', `${commit}:./${path}`], { encoding: 'utf8', stdio: 'pipe', maxBuffer: 1 << 26 });
  } catch (error) {
    throw new WrongTable(`옛 파일 ${path} 를 읽지 못했다${commit ? ` (${commit})` : ''}: ${error.message.split('\n')[0]}`);
  }
}

function readNewText(path) {
  try {
    return readFileSync(path, 'utf8');
  } catch {
    throw new WrongTable(`새 파일 ${path} 가 없다`);
  }
}

/** 디스크에서 읽는 법. `commit` 을 주면 옛 파일은 그 커밋에서 읽는다. */
export const onDisk = (commit) => ({ old: (path) => readOldText(path, commit), now: readNewText });

function prepare(file) {
  file.scopes = readScopes(file.program);
  file.units = collectUnits(file);
  if (file.typed) prepare(file.typed);
  return file;
}

/** 읽다가 난 오류를 표가 틀렸다는 오류로 바꾼다. */
function explain(error) {
  if (error instanceof WrongTable) return error;
  return new WrongTable(error instanceof BrokenSource ? error.message : `타입을 지우지 못했다: ${error.message}`);
}

/** 벌써 타입이 있는 옛 파일은 새 파일과 똑같이 읽는다. */
function parseOldFile(path, readText, pages) {
  const template = templateOf(path);
  if (template) return parseScript(path, readText(template.file), pages);
  return path.endsWith('.ts') ? parseNew(path, readText(path)) : parseOld(path, readText(path));
}

async function readFiles(paths, parse) {
  const files = new Map();
  try {
    for (const path of new Set(paths)) files.set(path, prepare(await parse(path)));
  } catch (error) {
    throw explain(error);
  }
  return files;
}

/** 표에 적힌 옛 파일을 모두 읽는다(경로 → 파일). `readText` 는 경로를 받아 글을 준다. `pages` 는 readPages 가 준 새 템플릿들이다. */
export const readOldFiles = (entries, readText, pages = []) => readFiles(entries.map((one) => one.path), (path) => parseOldFile(path, readText, pages));

/** 표에 적힌 새 파일을 모두 읽는다(경로 → 파일). */
export const readNewFiles = (entries, readText) => readFiles(entries.map((one) => one.target), (path) => parseNew(path, readText(path)));

/** 이름이 가리키는 하나. 없으면 null 이고, 여럿이면 표가 틀린 것이다. */
function pickOne(file, name, label) {
  const found = findUnits(file, name);
  if (found.length < 2) return found[0] ?? null;
  const places = found.map((unit) => `${unit.path}(${typedLinesOf(unit).from}줄)`).join(', ');
  const [plain] = label.split('@');
  throw new WrongTable(`${label} 가 ${file.path} 에 ${found.length}개다: ${places}. 앞 이름까지 적거나 "${plain}@${typedLinesOf(found[0]).from}" 처럼 줄번호를 붙인다`);
}

/** 표의 한 줄이 가리키는 옛 함수나 값. */
export function findOld(entry, oldFiles) {
  const file = oldFiles.get(entry.path);
  if (file.typed && entry.name.startsWith('@')) throw new WrongTable(`${entry.path} 는 타입이 있는 파일이라 ${entry.name} 처럼 줄 번호만으로는 찾을 수 없다`);
  const old = pickOne(file, entry.name, entry.name);
  if (!old) throw new WrongTable(`${entry.path} 에 ${entry.name} 이 없다`);
  return old;
}

/** 표의 줄마다 { entry, old, now } 를 준다. 새 파일에 없으면 now 가 null 이다. */
export function pairUp(entries, { oldFiles, newFiles }) {
  return entries.map((entry) => ({
    entry,
    old: findOld(entry, oldFiles),
    now: pickOne(newFiles.get(entry.target), entry.newName, entry.newName),
  }));
}

/** 표에 없는 것. 일부만 옮긴 것은 `isPart` 이고, 그 안에서 빠진 것도 따로 준다. */
export function leftOut(file, moved) {
  const childrenOf = (unit) => file.units.filter((one) => one.parent === unit);
  const holdsMoved = (unit) => childrenOf(unit).some((one) => moved.has(one) || holdsMoved(one));
  const look = (unit) => {
    if (moved.has(unit)) return [];
    if (!holdsMoved(unit)) return [{ unit, isPart: false }];
    return [{ unit, isPart: true }, ...childrenOf(unit).flatMap(look)];
  };
  return childrenOf(null).flatMap(look);
}
