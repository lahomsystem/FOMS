/** 옮긴 뒤 사람이 손볼 것을 적는다. */
import { loadLines } from '../same_script/eyes.mjs';
import { DIFFERENT, RENAMED } from '../same_script/judge.mjs';
import { countLines } from '../same_script/report.mjs';
import { lineAt } from '../same_script/tree.mjs';
import { linesOf, typedLinesOf } from '../same_script/units.mjs';
import { shapesOf } from './shape.mjs';
import { errorLines } from './types.mjs';

function section(title, lines) {
  return lines.length ? [title, ...lines.map((line) => `  ${line}`), ''] : [];
}

/** 기준을 넘었거나 옛것과 다른 함수를 한 줄씩. */
function handLines({ pairs, files }) {
  const verdicts = new Map(pairs.map((one) => [`${one.now.file.path}:${one.now.path}`, one]));
  const shapes = [...files.newFiles.values()].flatMap(shapesOf);
  const rows = shapes.map((shape) => ({ shape, pair: verdicts.get(`${shape.path}:${shape.name}`) }))
    .filter(({ shape, pair }) => shape.over.length || [DIFFERENT, RENAMED].includes(pair?.verdict));
  return rows.map(({ shape, pair }) => {
    const why = [shape.over.length ? `${shape.over.join(' · ')} 넘음` : '', pair?.spots[0]?.reason ?? ''].filter(Boolean).join(' / ');
    const size = `${shape.lines}줄 갈래 ${shape.branches} 깊이 ${shape.depth}`;
    return `${shape.path}:${shape.line} ${shape.name} | ${size} | ${pair?.verdict ?? '-'} | ${why}`;
  });
}

function valueLines(pairs) {
  return pairs.filter((one) => one.old.kind !== 'function' && one.verdict === DIFFERENT)
    .map(({ now, spots }) => `${now.file.path}:${typedLinesOf(now).from} ${now.path}: ${spots[0].reason}`);
}

const keptLines = (kept) => kept.map(({ piece, group, reason }) => {
  const names = [...new Set(group.bindings.map((one) => one.name))].join(', ');
  const line = lineAt(piece.source.text, group.items[0].one.node.start);
  return `${piece.entry.target} ${piece.entry.newName} 의 ${names} (옛 ${piece.source.path}:${line}): ${reason}`;
});

const adviceOf = ({ entry, why }) => (entry ? `표에 "${entry}" 를 더한다` : why ?? '손으로 옮긴다');

function missingLines(pieces) {
  const found = new Map();
  for (const { entry, names } of pieces) {
    for (const one of names.missing) {
      const key = one.entry ?? `${entry.path}:${one.name}`;
      if (!found.has(key)) found.set(key, `${entry.path}:${one.line} ${one.name} (${entry.newName} 이 쓴다). ${adviceOf(one)}`);
    }
  }
  return [...found.values()];
}

const hiddenLines = (pieces) => pieces.flatMap(({ entry, names }) => [...names.hidden].map((name) => `${entry.path} ${entry.name}: 안에 ${name} 이라는 이름이 따로 있어 옮긴 ${name} 을 부르지 못한다`));

function typeSection(errors) {
  if (!errors) return ['타입은 재지 못했다. 타입 검사기가 깔려 있지 않다', ''];
  return errors.length ? section(`타입을 달거나 고칠 곳 ${errors.length}곳`, errorLines(errors)) : ['타입 오류 0', ''];
}

/** 무엇을 어디에 쓸지. `there` 는 이미 있는 새 파일들이다. */
export function writePreview(plan, there) {
  const placesOf = (target) => [...plan.moved].filter(([, entry]) => entry.target === target).map(([unit, { newName }]) => {
    const { from, count } = linesOf(unit);
    return `  ${unit.file.path}:${from} ${unit.path} ${count}줄 → ${newName}`;
  });
  const files = plan.targets.flatMap((target) => [`${target}${there.includes(target) ? ' (이미 있는 파일)' : ''}`, ...placesOf(target)]);
  return ['미리 보기. 아무것도 쓰지 않았다', '', ...section('어디에 무엇을 쓰나', files)].join('\n');
}

/** 보고 전체. `found` 는 다 쓴 글을 견준 결과, `errors` 는 타입 오류들이다. */
export function writeReport(plan, found, errors) {
  const files = [...found.files.newFiles.values()].map((file) => `${file.path} ${file.typed.text.trimEnd().split('\n').length}줄`);
  const left = found.left.map(({ unit, isPart }) => `${unit.file.path}:${typedLinesOf(unit).from} ${unit.path}${isPart ? ' 의 나머지' : ''}`);
  return [
    ...section('새 파일', files),
    ...section('표에 없어 옮기지 않은 것', left),
    ...section('표에 없는데 옮긴 코드가 쓰는 이름', missingLines(plan.pieces)),
    ...section('새 템플릿에 더할 속성 (더한 뒤 same_script.mjs 로 다시 견준다)', [...new Set(plan.pieces.flatMap((piece) => piece.wanted))]),
    ...section('이름이 겹치는 것 (표에서 "as 새이름" 으로 다른 이름을 준다)', hiddenLines(plan.pieces)),
    ...section('다른 파일로 갈라져 값을 넣을 수 없는 변수', plan.writtenFromOthers.map(({ piece, unit }) => `${unit.path}: ${piece.entry.target} 의 ${piece.entry.newName} 이 값을 넣는다`)),
    ...section('var 로 둔 것 (바꾸면 뜻이 달라질 수 있다)', keptLines(plan.kept)),
    ...section('옛 파일을 읽자마자 돌던 줄 (옮기지 않았다. 새 파일에 직접 적는다)', [...plan.oldFiles.values()].flatMap((file) => loadLines(file.typed ?? file))),
    ...typeSection(errors),
    ...section('옛것과 다른 값', valueLines(found.pairs)),
    ...section('손볼 함수 (자리 | 크기 | 옛것과 견준 판정 | 까닭)', handLines(found)),
    ...countLines(found.pairs),
  ].join('\n');
}
