/** 사람이 타입을 달아야 할 자리를 타입 검사기에게 묻는다. 타입은 이 도구가 채우지 않는다. */
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';

const CHECKER = 'node_modules/typescript/bin/tsc';
const LINE = /^(.+?)\((\d+),\d+\): error (TS\d+): (.*)$/;
const MOST = 15;

/** 타입 검사기가 낸 줄에서 새 파일의 것만 고른다. */
export function readErrors(output, targets) {
  const found = output.split(/\r?\n/).map((line) => LINE.exec(line)).filter((one) => one && targets.includes(one[1]));
  return found.map(([, path, line, code, message]) => ({ path, line, code, message }));
}

/** 매개변수는 한 줄에 모아 적고, 나머지는 앞의 몇 개만 적는다. */
export function errorLines(errors) {
  const params = new Map();
  for (const { path, line, message } of errors.filter((one) => one.code === 'TS7006')) {
    const place = `${path}:${line}`;
    params.set(place, [...(params.get(place) ?? []), /'([^']+)'/.exec(message)[1]]);
  }
  const others = errors.filter((one) => one.code !== 'TS7006').map(({ path, line, message }) => `${path}:${line} ${message}`);
  const more = others.length > MOST ? [`이 밖에 ${others.length - MOST}곳`] : [];
  return [...[...params].map(([place, names]) => `${place} 매개변수 ${names.join(', ')}`), ...others.slice(0, MOST), ...more];
}

/** 새 파일의 타입 오류들. 검사기가 깔려 있지 않으면 null. */
export function checkTypes(targets) {
  if (!existsSync(CHECKER)) return null;
  const { stdout } = spawnSync(process.execPath, [CHECKER, '--noEmit', '--pretty', 'false'], { encoding: 'utf8', maxBuffer: 1 << 26 });
  return readErrors(stdout, targets);
}
