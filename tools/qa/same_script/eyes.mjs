/** 나무를 맞춰 봐도 증명되지 않는 것을 모은다. 사람이 두 파일을 나란히 놓고 봐야 한다. */
import { leansOnCaller } from './compare.mjs';
import { screenLines } from './screen.mjs';
import { calledAtOnce, chainOf, isFunction, lineAt, snippet, walk } from './tree.mjs';
import { wrapperAt } from './wrappers.mjs';

const QUIET = new Set(['ImportDeclaration', 'FunctionDeclaration', 'ClassDeclaration', 'ExportAllDeclaration']);
const EVENT = /addEventListener|\.on[a-z]+\s*=|DOMContentLoaded/;
const WINDOW = /^(?:window|globalThis|self)$/;

/** 문장을 감싼 껍데기의 문장들과, 문서를 다 읽은 뒤에 도는지. 껍데기가 아니면 null. */
function unwrap(node, wrappers) {
  const { fn, wrapper } = wrapperAt(node, wrappers) ?? { fn: calledAtOnce(node) };
  return fn && { body: fn.body.body, isReady: Boolean(wrapper?.isReady) };
}

/** 옮긴 파일을 읽자마자 차례대로 도는 문장. 통째로 감싼 함수는 벗겨서 본다. */
function runsOnLoad(body, wrappers, isLate = false) {
  return body.flatMap((node) => {
    const inside = unwrap(node, wrappers);
    if (inside) return runsOnLoad(inside.body, wrappers, isLate || inside.isReady);
    const inner = node.type.startsWith('Export') && node.declaration ? node.declaration : node;
    return isQuiet(inner) ? [] : [{ node, isLate }];
  });
}

/** 이름만 만들고 아무 일도 하지 않는 문장인가. */
function isQuiet(node) {
  if (node.type === 'VariableDeclaration') return !computes(node);
  return QUIET.has(node.type) || isFunction(node) || /^(?:Export|TS)/.test(node.type);
}

/** 선언하면서 무엇을 부르거나 다른 데서 읽어 오는가. */
function computes(declaration) {
  let found = false;
  walk(declaration, (node) => {
    if (isFunction(node)) return false;
    found ||= ['CallExpression', 'NewExpression', 'MemberExpression', 'TaggedTemplateExpression'].includes(node.type);
    return !found;
  });
  return found;
}

const markOf = (text, isLate) => {
  if (isLate) return ' [DOMContentLoaded]';
  return EVENT.test(text) ? ' [이벤트]' : '';
};

/** 파일을 읽자마자 도는 줄들. */
export function loadLines(file) {
  return runsOnLoad(file.program.body, file.wrappers).map(({ node, isLate }) => {
    const mark = markOf(file.text.slice(node.start, node.end), isLate);
    return `${file.path}:${lineAt(file.text, node.start)}${mark} ${snippet(file.text, node)}`;
  });
}

/** 다른 스크립트가 쓸 수 있게 내놓은 이름. */
function givenToOthers(file) {
  const names = new Set();
  walk(file.program, (node) => {
    const chain = node.type === 'AssignmentExpression' ? chainOf(node.left) : null;
    if (chain?.length === 2 && WINDOW.test(chain[0])) names.add(chain[1]);
  });
  for (const binding of file.program.sourceType === 'script' ? file.scopes.bindings.values() : []) {
    if (binding?.scope.node === file.program) names.add(binding.name);
  }
  return [...names];
}

const callerLines = (pairs) => pairs.filter(({ old }) => old.kind === 'function' && leansOnCaller(old.node))
  .map(({ old, now }) => `${now.file.path}: ${now.path} (옛 ${old.path}) 이 this · arguments 를 쓴다. 부르는 쪽이 같은지 본다`);

/** `a.b()` 를 `b()` 로 바꾸면 b 가 받는 this 가 달라진다. */
const shortened = (pairs) => pairs.flatMap(({ now, pairs: renamed }) => renamed
  .filter(({ from, to }) => from.includes('.') !== to.split(' ')[0].includes('.'))
  .map(({ from, to }) => `${now.file.path}: ${now.path} 안의 ${from} → ${to}. 불린 쪽이 this 를 쓰는지 본다`));

const readFromScreen = (pairs) => pairs.flatMap(({ now, values }) => values.map(({ from, to }) => `${now.file.path}: ${now.path} 의 ${from} → ${to}`));

/** 제목마다 볼 것들을 준다. */
export function thingsToSee(oldFiles, newFiles, pairs) {
  const olds = [...oldFiles.values()];
  const news = [...newFiles.values()];
  const loose = olds.filter((file) => !file.strict)
    .map((file) => `${file.path}: 엄격 모드가 아니었다. 읽기만 되는 값에 넣기, this 가 window 인 것이 모듈에서는 달라진다`);
  const given = olds.map((file) => [file.path, givenToOthers(file)]).filter(([, names]) => names.length)
    .map(([path, names]) => `${path}: ${names.join(', ')}. 다른 스크립트나 화면이 이 이름을 쓰는지 찾아본다`);
  return [
    ['파일을 읽자마자 도는 줄 — 옛 파일', olds.flatMap((file) => loadLines(file.typed ?? file))],
    ['파일을 읽자마자 도는 줄 — 새 파일', news.flatMap((file) => loadLines(file.typed))],
    ['템플릿의 Jinja 조건과 include', olds.flatMap(screenLines)],
    ['화면에서 읽는 값 — 그 요소가 화면에 있는지, 값에 & < > 따옴표가 들 수 있는지 본다(옛 화면은 그 글자를 &amp; 처럼 바꿔 찍었다)', readFromScreen(pairs)],
    ['this 가 달라질 수 있는 곳', [...callerLines(pairs), ...shortened(pairs)]],
    ['엄격 모드', loose],
    ['옛 파일이 전역으로 내놓던 이름', given],
  ].filter(([, lines]) => lines.length);
}
