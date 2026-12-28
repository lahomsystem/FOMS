/**
 * 화면 스크립트의 함수와 바깥 변수를 옛 파일에서 글자 그대로 떼어 새 파일에 넣는다.
 *
 *   node tools/qa/move_script.mjs <옮길 표.json> [--old <깃 커밋>] [--force] [--dry]
 *
 * 저장소 맨 위에서 돌린다. 표는 same_script.mjs 와 같고, 새 파일 맨 위에 적을 설명을 "about" 에 적을 수 있다.
 *   {"moves": {"frontend/x/a.ts": {"about": "주문 찾기 창.", "from": ["static/js/x.js:open", "static/js/x.js:@120 as onTap"]}}}
 *
 * 바로 위에 붙은 주석까지 옛 차례대로 옮기고, 감싸던 함수의 들여쓰기를 벗긴다. 다른 새 파일이 쓰는 것에는 export 와 import 를 붙인다.
 * 옛 파일에 export 나 타입이 있으면 그대로 옮긴다. interface 와 type 은 옮기지 않으니 손으로 옮긴다.
 * 템플릿 안의 스크립트에 찍히던 Jinja 값은 새 템플릿의 data-* 에서 읽는 코드로 바꾸고, 새 템플릿에 없는 속성은 알려 준다.
 * `var` 는 뜻이 같다고 증명될 때만 const · let 으로 바꾼다. 타입은 채우지 않고 달아야 할 자리만 알려 준다.
 * 이미 있는 파일은 --force 가 없으면 덮지 않는다. 끝난 값은 다 썼으면 0, 표가 틀렸거나 쓰지 못했으면 1 이다.
 * --dry 는 아무것도 쓰지 않고 어디에 무엇을 쓸지와 손볼 것만 보여 준다. 끝난 값은 정말 쓸 때와 같다.
 */
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { posix } from 'node:path';
import { parseArgs } from 'node:util';
import { Plan, compareTexts } from './move_script/plan.mjs';
import { writePreview, writeReport } from './move_script/report.mjs';
import { checkTypes, checkUnwritten } from './move_script/types.mjs';
import { WrongTable, onDisk, readAbouts, readOldFiles, readPages, readTable } from './same_script/table.mjs';

const USAGE = '쓰는 법: node tools/qa/move_script.mjs <옮길 표.json> [--old <깃 커밋>] [--force] [--dry]';

function readArguments() {
  try {
    const { values, positionals } = parseArgs({ allowPositionals: true, options: { old: { type: 'string' }, force: { type: 'boolean' }, dry: { type: 'boolean' } } });
    if (positionals.length === 1) return { table: positionals[0], ...values };
  } catch (error) {
    throw new WrongTable(`${error.message}\n${USAGE}`);
  }
  throw new WrongTable(USAGE);
}

function refuseToOverwrite(there) {
  if (there.length) throw new WrongTable(`이미 있는 파일이다: ${there.join(', ')}. 덮어써도 되면 --force 를 붙인다`);
}

function write(texts) {
  for (const [path, text] of texts) {
    mkdirSync(posix.dirname(path), { recursive: true });
    writeFileSync(path, text);
  }
}

async function main() {
  const { table, old: commit, force, dry } = readArguments();
  const entries = readTable(table);
  const readOld = onDisk(commit).old;
  const pages = readPages(table);
  const plan = new Plan(entries, await readOldFiles(entries, readOld, pages), readAbouts(table));
  const there = plan.targets.filter((path) => existsSync(path));
  if (!force && !dry) refuseToOverwrite(there);
  const texts = await plan.finish();
  const found = await compareTexts(entries, readOld, texts, pages);
  if (dry) console.log(writePreview(plan, there));
  else write(texts);
  console.log(writeReport(plan, found, dry ? checkUnwritten(texts) : checkTypes(plan.targets)));
  // 미리 보기는 덮어쓸 파일이 있어도 끝까지 보여 준 뒤에, 정말 쓸 때처럼 틀렸다고 끝낸다.
  if (!force && dry) refuseToOverwrite(there);
}

try {
  await main();
} catch (error) {
  if (!(error instanceof WrongTable)) throw error;
  console.error(error.message);
  process.exitCode = 1;
}
