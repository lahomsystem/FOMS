/**
 * 옮긴 화면 스크립트가 옛것과 같은지 함수끼리 맞춰 본다.
 *
 *   node tools/qa/same_script.mjs <옮길 표.json> [--old <깃 커밋>] [--show]
 *
 * 저장소 맨 위에서 돌린다. 표에 적는 경로도 맨 위에서부터 적는다.
 *   {"moves": {"frontend/x/a.ts": {"from": ["static/js/x.js:open", "static/js/x.js:FomsX.close as shut", "static/js/x.js:@120 as onTap"]}}}
 * 표에는 함수뿐 아니라 함수 밖의 변수도 적는다. 그래야 함수들이 같은 변수를 쓰는지까지 증명된다.
 * 파일을 겹겹이 감싼 함수 안의 변수도 함수 밖의 변수처럼 적는다. 이름이 겹치면 "static/js/x.js:open@120" 처럼 줄 번호를 붙인다.
 * 감싼 함수가 한 번만 돈다고 증명되지 않으면, 그 안의 변수를 밖으로 옮긴 것은 '다름'으로 남는다.
 *
 * 템플릿 안에 든 스크립트는 몇 번째 덩이인지 적는다. src 로 싣는 것과 JSON 덩이는 세지 않는다.
 *   {"moves": {"frontend/x/a.ts": {"from": ["templates/x.html#2:open"]}}, "screens": ["templates/x/new.html"]}
 * 거기에 찍히던 Jinja 값은 새 코드가 읽는 data-* 와 짝지어, 새 템플릿의 그 속성에 같은 식이 찍히는지 본다.
 * 새 템플릿은 이 표가 만드는 것과 "screens" 에 적은 것을 본다.
 *
 * 새 파일은 타입을 지운 뒤 옛 파일과 문법 나무를 견준다. 자리 · 주석 · 따옴표 · 쉼표 · 중괄호 차이는 보지 않는다.
 * 같다고 증명된 것만 '같음'이고, 판단할 수 없는 것은 '다름'이다.
 * 끝난 값: 0 은 견주기를 마쳤다는 뜻이고(다른 것이 있어도 0), 1 은 표가 틀렸거나 옮긴다던 함수가 새 파일에 없다는 뜻이다.
 */
import { parseArgs } from 'node:util';
import { writeReport } from './same_script/report.mjs';
import { compareAll } from './same_script/run.mjs';
import { WrongTable, onDisk, readPages, readTable } from './same_script/table.mjs';

const USAGE = '쓰는 법: node tools/qa/same_script.mjs <옮길 표.json> [--old <깃 커밋>] [--show]';

function readArguments() {
  try {
    const { values, positionals } = parseArgs({ allowPositionals: true, options: { old: { type: 'string' }, show: { type: 'boolean' } } });
    if (positionals.length === 1) return { table: positionals[0], ...values };
  } catch (error) {
    throw new WrongTable(`${error.message}\n${USAGE}`);
  }
  throw new WrongTable(USAGE);
}

async function main() {
  const { table, old: commit, show } = readArguments();
  const found = await compareAll(readTable(table), { ...onDisk(commit), pages: readPages(table) });
  console.log(writeReport(found, show));
  if (found.gone.length) process.exitCode = 1;
}

try {
  await main();
} catch (error) {
  if (!(error instanceof WrongTable)) throw error;
  console.error(error.message);
  process.exitCode = 1;
}
