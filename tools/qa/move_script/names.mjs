/** 옮길 글 안에서 쓴 바깥 이름을 찾아 새 이름으로 고친다. */
import { posix } from 'node:path';
import { isInside } from '../same_script/meaning.mjs';
import { lineAt, walk } from '../same_script/tree.mjs';

const WIDEST = 120;
const OWN_NAME = new Set(['VariableDeclarator', 'FunctionDeclaration', 'ClassDeclaration']);

/** `X.open` 처럼 이어진 이름을 뒤에서부터 줄여 가며, 표에 있는 것을 가리키는 가장 긴 자리를 찾는다. */
function longestMoved(file, node, root, moved) {
  const chain = [{ unit: root, at: node }];
  let path = root.path;
  for (let at = node, up = file.scopes.parents.get(at); up?.type === 'MemberExpression' && up.object === at && !up.computed && !up.optional; at = up, up = file.scopes.parents.get(at)) {
    path += `.${up.property.name}`;
    chain.push({ unit: file.units.find((one) => one.path === path), at: up });
  }
  return chain.reverse().find(({ unit }) => moved.has(unit));
}

function isWritten(file, node) {
  const up = file.scopes.parents.get(node);
  return (up.type === 'AssignmentExpression' && up.left === node) || up.type === 'UpdateExpression';
}

/** 줄임 표기 `{ a }` 의 이름을 바꾸면 `{ a: b }` 가 된다. */
function editFor(file, node, at, newName) {
  let up = file.scopes.parents.get(node);
  if (up?.type === 'AssignmentPattern') up = file.scopes.parents.get(up);
  const isShort = up?.type === 'Property' && up.key.start === node.start;
  return { start: at.start, end: at.end, text: isShort ? `${node.name}: ${newName}` : newName };
}

/** 그 자리에서 `name` 이라고 적으면 함수 안의 같은 이름이 먼저 잡히는가. */
function isHidden(file, unit, name, node) {
  const covers = ({ scope }) => scope.node.start <= node.start && scope.node.end >= node.end;
  return [...file.scopes.bindings.values()].some((one) => one?.name === name && isInside(unit, one) && covers(one));
}

/** { edits: 고칠 자리, uses: 쓴 것들, missing: 표에 없는 이름, hidden: 안쪽 이름에 가린 새 이름 } 을 준다. `moved` 는 옛 것 → 표의 줄이다. */
export function readNames(file, unit, moved) {
  const names = { edits: [], uses: [], missing: [], hidden: new Set() };
  const root = OWN_NAME.has(unit.owner.type) ? unit.owner : unit.node;
  walk(root, (node) => {
    const binding = node.type === 'Identifier' ? file.scopes.bindings.get(node) : null;
    if (!binding || isInside(unit, binding)) return;
    const owner = file.units.find((one) => one.owner === binding.owner || one.node === binding.owner);
    const found = owner && longestMoved(file, node, owner, moved);
    if (!found) {
      names.missing.push({ name: node.name, line: lineAt(file.text, node.start) });
      return;
    }
    const { newName } = moved.get(found.unit);
    names.uses.push({ unit: found.unit, isWritten: isWritten(file, found.at) });
    if (file.text.slice(found.at.start, found.at.end) === newName) return;
    names.edits.push(editFor(file, node, found.at, newName));
    if (isHidden(file, unit, newName, node)) names.hidden.add(newName);
  });
  return names;
}

function pathTo(from, target) {
  const path = posix.relative(posix.dirname(from), target).replace(/\.ts$/, '');
  return path.startsWith('.') ? path : `./${path}`;
}

function importLine(names, path) {
  const line = `import { ${names.join(', ')} } from '${path}';`;
  return line.length <= WIDEST ? line : `import {\n${names.map((name) => `  ${name},\n`).join('')}} from '${path}';`;
}

/** 다른 새 파일의 것을 쓰는 import 줄들. */
export function importLines(target, entries) {
  const byFile = new Map();
  for (const one of entries) byFile.set(one.target, new Set([...(byFile.get(one.target) ?? []), one.newName]));
  const paths = [...byFile.keys()].sort();
  return paths.map((path) => importLine([...byFile.get(path)].sort(), pathTo(target, path)));
}
