/**
 * 화면 스크립트의 함수와 바깥 변수를 옛 파일에서 글자 그대로 떼어 새 파일에 넣는다.
 *
 *   node tools/qa/move_script.mjs <옮길 표.json> [--old <깃 커밋>] [--force]
 *
 * 저장소 맨 위에서 돌린다. 표는 same_script.mjs 와 같고, 새 파일 맨 위에 적을 설명을 "about" 에 적을 수 있다.
 *   {"moves": {"frontend/x/a.ts": {"about": "주문 찾기 창.", "from": ["static/js/x.js:open", "static/js/x.js:@120 as onTap"]}}}
 *
 * 바로 위에 붙은 주석까지 옛 차례대로 옮기고, 감싸던 함수의 들여쓰기를 벗긴다. 다른 새 파일이 쓰는 것에는 export 와 import 를 붙인다.
 * `var` 는 뜻이 같다고 증명될 때만 const · let 으로 바꾼다. 타입은 채우지 않고 달아야 할 자리만 알려 준다.
 * 이미 있는 파일은 --force 가 없으면 덮지 않는다. 끝난 값은 다 썼으면 0, 표가 틀렸거나 쓰지 못했으면 1 이다.
 */
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { posix } from 'node:path';
import { parseArgs } from 'node:util';
import { Plan, compareTexts } from './move_script/plan.mjs';
import { writeReport } from './move_script/report.mjs';
import { checkTypes } from './move_script/types.mjs';
import { WrongTable, onDisk, readAbouts, readOldFiles, readTable } from './same_script/table.mjs';

const USAGE = '쓰는 법: node tools/qa/move_script.mjs <옮길 표.json> [--old <깃 커밋>] [--force]';

function readArguments() {
  try {
    const { values, positionals } = parseArgs({ allowPositionals: true, options: { old: { type: 'string' }, force: { type: 'boolean' } } });
    if (positionals.length === 1) return { table: positionals[0], ...values };
  } catch (error) {
    throw new WrongTable(`${error.message}\n${USAGE}`);
  }
  throw new WrongTable(USAGE);
}

function refuseToOverwrite(targets) {
  const there = targets.filter((path) => existsSync(path));
  if (there.length) throw new WrongTable(`이미 있는 파일이다: ${there.join(', ')}. 덮어써도 되면 --force 를 붙인다`);
}

async function main() {
  const { table, old: commit, force } = readArguments();
  const entries = readTable(table);
  const readOld = onDisk(commit).old;
  const plan = new Plan(entries, readOldFiles(entries, readOld), readAbouts(table));
  if (!force) refuseToOverwrite(plan.targets);
  const texts = await plan.finish();
  const found = await compareTexts(entries, readOld, texts);
  for (const [path, text] of texts) {
    mkdirSync(posix.dirname(path), { recursive: true });
    writeFileSync(path, text);
  }
  console.log(writeReport(plan, found, checkTypes(plan.targets)));
}

try {
  await main();
} catch (error) {
  if (!(error instanceof WrongTable)) throw error;
  console.error(error.message);
  process.exitCode = 1;
}
