/**
 * in_step.py 가 화면 스크립트를 볼 때 부른다. 사람이 볼 글은 same_script.mjs 가 낸다. 여기서는 같은 결과를 JSON 으로 준다.
 *
 *   node in_step_script.mjs compare <옮길 표.json> [같은 구역의 다른 표.json …]
 *   node in_step_script.mjs pieces <옮길 표.json> [옛 파일을 대신 읽을 폴더]
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parseSync } from 'vite';
import { Plan } from './move_script/plan.mjs';
import { Source } from './move_script/source.mjs';
import { compareAll } from './same_script/run.mjs';
import { WrongTable, findOld, onDisk, readNewFiles, readOldFiles, readPages, readTable } from './same_script/table.mjs';

/** 새 화면 스크립트가 사는 곳. 여기서 옮긴 줄은 옛 코드가 아니다. in_step_now.py 의 NEW_SCRIPTS 와 같다. */
const NEW_SCRIPTS = 'frontend/';

const oldName = ({ path, name }) => `${path}:${name}`;
const newName = ({ target, newName: name }) => `${target}:${name}`;
const textOf = ({ file, owner }) => file.text.slice(owner.start, owner.end);

/** 옛 파일에서 옮긴 것과 주석을 뺀 나머지 글. */
function restOf({ path, text, program }, moved) {
  const { comments } = parseSync(path, text, { lang: 'js', sourceType: program.sourceType });
  const cuts = [...comments, ...moved.map((unit) => unit.owner)].sort((a, b) => a.start - b.start);
  let at = 0;
  let rest = '';
  for (const { start, end } of cuts) {
    if (start > at) rest += text.slice(at, start);
    at = Math.max(at, end);
  }
  return `${rest}${text.slice(at)}`.split('\n').map((line) => line.trim()).filter(Boolean).join('\n');
}

/** 표에서 옛 코드를 옮기는 줄. */
const readOldRows = (table) => readTable(table).filter(({ path }) => !path.startsWith(NEW_SCRIPTS));

/** 그 가운데 새 파일이 이미 있는 줄. */
const readMoved = (table) => readOldRows(table).filter(({ target }) => existsSync(target));

function findIfThere(entry, oldFiles) {
  try {
    return [findOld(entry, oldFiles)];
  } catch (error) {
    if (error instanceof WrongTable) return []; // 그 표를 볼 때 알린다
    throw error;
  }
}

/** 표들이 이 옛 파일들에서 옮겼거나 옮길 것. */
function planned(tables, oldFiles) {
  const scripts = tables.filter((path) => /\.(?:ts|js|mjs)"\s*:/.test(readFileSync(path, 'utf8')));
  return scripts.flatMap((path) => readOldRows(path)).filter((entry) => oldFiles.has(entry.path)).flatMap((entry) => findIfThere(entry, oldFiles));
}

async function compare(table, ...others) {
  const { pairs, gone, files } = await compareAll(readMoved(table), { ...onDisk(), pages: readPages(table) });
  const moved = [...pairs, ...gone].map((one) => one.old).concat(planned([table, ...others], files.oldFiles));
  return {
    pairs: [
      ...pairs.map(({ entry, old, now, verdict, pairs: names }) => ({
        old: oldName(entry), new: newName(entry), old_text: textOf(old), new_text: textOf(now), verdict,
        calls: names.filter((one) => !one.isProven).map(({ from, to }) => `${from} → ${to}`),
      })),
      ...gone.map(({ entry, old }) => ({ old: oldName(entry), new: newName(entry), old_text: textOf(old), new_text: '', verdict: '없어짐', calls: [] })),
    ],
    // 템플릿은 in_step.py 가 파일째로 지켜본다.
    rest: Object.fromEntries([...files.oldFiles].filter(([, file]) => !file.screen).map(([path, file]) => [path, restOf(file, moved.filter((unit) => unit.file === file))])),
  };
}

/** 새 파일에서 이름 하나가 차지하는 글. 바로 위 주석과 export 까지 들어간다. */
function spotOf({ typed }, name) {
  const unit = typed.units.find((one) => !one.parent && one.path === name);
  if (!unit) return null;
  const source = new Source(typed);
  const holder = typed.program.body.find((node) => node.start <= unit.owner.start && node.end >= unit.owner.end);
  return typed.text.slice(source.commentAbove(holder.start)?.start ?? holder.start, holder.end);
}

async function pieces(table, folder) {
  const entries = readMoved(table);
  const readOld = folder ? (path) => readFileSync(join(folder, path), 'utf8') : onDisk().old;
  const plan = new Plan(entries, await readOldFiles(entries, readOld, readPages(table)));
  await plan.finish();
  const newFiles = await readNewFiles(entries, onDisk().now);
  return plan.pieces.map(({ entry, text }) => ({ old: oldName(entry), new: newName(entry), text, now: spotOf(newFiles.get(entry.target), entry.newName) }));
}

const [command, ...rest] = process.argv.slice(2);
try {
  console.log(JSON.stringify(await { compare, pieces }[command](...rest)));
} catch (error) {
  if (!(error instanceof WrongTable)) throw error;
  console.error(error.message);
  process.exitCode = 1;
}
