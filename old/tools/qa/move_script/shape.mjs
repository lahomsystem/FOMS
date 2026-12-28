/** 새 파일의 함수마다 줄 수 · 갈래 · 깊이를 잰다. */
import { childrenOf, isFunction, isLoop, lineAt, walk } from '../same_script/tree.mjs';

const LIMITS = { lines: ['줄', 50], branches: ['갈래', 10], depth: ['깊이', 3] };
const BRANCHES = new Set(['IfStatement', 'ConditionalExpression', 'LogicalExpression', 'CatchClause', 'AssignmentPattern']);
const DEEPER = new Set(['IfStatement', 'TryStatement', 'SwitchStatement', 'ForStatement', 'ForInStatement', 'ForOfStatement', 'WhileStatement']);

const isBranch = (node) => BRANCHES.has(node.type) || isLoop(node) || (node.type === 'SwitchCase' && Boolean(node.test));

/** `else if` 인가. 한 겹 더 들어간 것으로 세지 않는다. 나무를 맞출 때 `else` 뒤를 중괄호로 감쌌으므로 그 안을 본다. */
const isElseIf = (node, block) => block?.start === node.start && node.type === 'IfStatement';

function measure(fn) {
  const found = { branches: 1, depth: 0 };
  const look = (node, depth, elseBlock) => {
    for (const child of childrenOf(node)) {
      if (isFunction(child)) continue;
      if (isBranch(child)) found.branches += 1;
      const inner = DEEPER.has(child.type) && !isElseIf(child, elseBlock) ? depth + 1 : depth;
      found.depth = Math.max(found.depth, inner);
      look(child, inner, node.type === 'IfStatement' && child === node.alternate ? child : null);
    }
  };
  look(fn, 0, null);
  return found;
}

/** 새 파일 하나의 함수들. `over` 는 기준을 넘은 것의 이름이다. */
export function shapesOf({ path, typed }) {
  const shapes = [];
  walk(typed.program, (node) => {
    if (!isFunction(node)) return;
    const unit = typed.units.find((one) => one.node === node);
    const line = lineAt(typed.text, node.start);
    const shape = { path, line, name: unit?.path ?? '(이름 없는 함수)', lines: lineAt(typed.text, node.end) - line + 1, ...measure(node) };
    shapes.push({ ...shape, over: Object.keys(LIMITS).filter((key) => shape[key] > LIMITS[key][1]).map((key) => LIMITS[key][0]) });
  });
  return shapes;
}
