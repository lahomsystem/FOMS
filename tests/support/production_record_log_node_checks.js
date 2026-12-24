// 작업 시트 · PC 도면 목록 창이 같이 쓰는 '바뀐 기록' 줄(renderLog)을 화면 없이 그려 줄마다 글을 돌려준다.
// 파이썬 쪽은 tests/support/production_record_log.py. argv[2] = foms-production-sheet-parts.js,
// argv[3] = {items: [서버 바뀐 기록], args: [지금 도면 목록, 취소된 도면 목록]}. 결과는 stdout JSON {out: [줄 글]}.
const fs = require('fs');

function el(tag) { return { tag, kids: [], textContent: '', setAttribute() {}, appendChild(c) { this.kids.push(c); } }; }
global.window = {};
global.document = { addEventListener() {}, createElement: el, createTextNode: (t) => ({ text: t }), querySelector: () => null };
eval(fs.readFileSync(process.argv[2], 'utf8'));
const want = JSON.parse(process.argv[3]);
const list = el('ul');
window.FomsSheetParts.renderLog.apply(null, [list, want.items].concat(want.args));
const out = list.kids.map((li) => li.kids.map((k) => (k.text != null ? k.text : k.textContent)).join(''));
process.stdout.write(JSON.stringify({ out }));
