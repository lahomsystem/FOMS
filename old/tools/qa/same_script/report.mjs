/** 견준 결과를 사람이 읽을 글로 적는다. */
import { DECLARED, DIFFERENT, FROM_SCREEN, RENAMED, SAME } from './judge.mjs';
import { snippet } from './tree.mjs';
import { linesOf, typedLinesOf } from './units.mjs';

const label = (unit, lines) => `${unit.file.path}:${lines.from} ${unit.path}`;
const total = (list) => list.reduce((sum, one) => sum + one, 0);
const oldLines = (pairs) => total(pairs.map(({ old }) => typedLinesOf(old).count));

function spotLines({ old, now }, { reason, old: before, now: after }) {
  const show = (unit, node) => (node ? snippet(unit.file.text, node) : '(없음)');
  // 타입이 있는 옛 파일은 안쪽 마디의 원래 줄을 알 수 없어, 함수의 줄만 적는다.
  const line = before && !old.file.typed ? ` (옛 ${old.file.path}:${linesOf({ file: old.file, owner: before }).from})` : '';
  return [`    - ${reason}${line}`, `        옛: ${show(old, before)}`, `        새: ${show(now, after)}`];
}

function pairLines(pair, showAll) {
  const { old, now, verdict, spots, pairs, values } = pair;
  const lines = [`  [${verdict}] ${label(old, typedLinesOf(old))} → ${label(now, typedLinesOf(now))}`];
  for (const { from, to, isProven } of pairs) lines.push(`    ${from} → ${to}${isProven ? ' (같은 것이 맞다)' : ' (같은 일을 하는지 직접 본다)'}`);
  for (const { from, to, note } of values) lines.push(`    ${from} → ${to}${note && ` · ${note}`}`);
  for (const spot of showAll ? spots : spots.slice(0, 1)) lines.push(...spotLines(pair, spot));
  if (!showAll && spots.length > 1) lines.push(`    - 이 밖에 ${spots.length - 1}곳 (--show 로 모두 본다)`);
  return lines;
}

/** 판정마다 몇 개 몇 줄인지. */
function countLine(name, pairs) {
  const counts = [SAME, DECLARED, FROM_SCREEN, RENAMED, DIFFERENT].map((verdict) => {
    const some = pairs.filter((one) => one.verdict === verdict);
    return `${verdict} ${some.length}개 ${oldLines(some)}줄`;
  });
  return `${name} ${pairs.length}개 ${oldLines(pairs)}줄: ${counts.join(' · ')}`;
}

/** 바깥 값과 함수를 나눠 센 두 줄. */
export const countLines = (pairs) => [
  countLine('바깥 값', pairs.filter((one) => one.old.kind !== 'function')),
  countLine('함수', pairs.filter((one) => one.old.kind === 'function')),
];

function unmatchedLines({ gone, left, added }) {
  return [
    ...gone.map(({ entry }) => `  [없어짐] ${entry.path}:${entry.name} → ${entry.target} 에 ${entry.newName} 이 없다`),
    ...left.map(({ unit, isPart }) => `  [표에 없음] ${label(unit, typedLinesOf(unit))}${isPart ? ' 의 나머지 줄 (안의 일부만 옮겼다)' : ''}`),
    ...added.map((unit) => `  [새것] ${label(unit, typedLinesOf(unit))}`),
  ];
}

function moduleLines(files) {
  const lines = [...files.values()].map((file) => file.lines ?? file.text.trimEnd().split('\n').length);
  return `${lines.length}개 ${total(lines)}줄`;
}

/** 보고 전체를 한 글로 준다. 같다고 나온 것은 `showAll` 일 때만 하나씩 적는다. */
export function writeReport({ pairs, gone, left, added, eyes, files }, showAll) {
  const shown = pairs.filter((one) => showAll || one.verdict !== SAME);
  const [values, counts] = countLines(pairs);
  return [
    ...shown.flatMap((one) => pairLines(one, showAll)),
    ...unmatchedLines({ gone, left, added }),
    '',
    '눈으로 볼 것 (이 도구가 증명하지 못한다)',
    ...eyes.flatMap(([title, lines]) => [`  ${title}`, ...lines.map((line) => `    - ${line}`)]),
    '  언제나',
    '    - 이벤트를 거는 차례와 파일을 읽는 때 (모듈은 문서를 다 읽은 뒤에 돈다)',
    '',
    `옛 파일 ${moduleLines(files.oldFiles)} → 새 파일 ${moduleLines(files.newFiles)}`,
    values,
    `${counts} · 없어짐 ${gone.length} · 표에 없음 ${left.length} · 새것 ${added.length}`,
  ].join('\n');
}
