/** 사람이 타입을 달아야 할 자리를 타입 검사기에게 묻는다. 타입은 이 도구가 채우지 않는다. */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

const CONFIG = 'tsconfig.json';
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

function runChecker(cwd) {
  const { stdout } = spawnSync(process.execPath, [resolve(CHECKER), '--noEmit', '--pretty', 'false'], { cwd, encoding: 'utf8', maxBuffer: 1 << 26 });
  return stdout;
}

/** 새 파일의 타입 오류들. 검사기가 깔려 있지 않으면 null. */
export function checkTypes(targets) {
  return existsSync(CHECKER) ? readErrors(runChecker('.'), targets) : null;
}

/** 저장소와 `folder` 를 한 폴더인 듯 겹쳐 보는 설정. 저장소에 이미 있는 새 파일은 `folder` 의 것이 대신한다. */
function overlayConfig(folder, targets) {
  const { include = ['.'] } = JSON.parse(readFileSync(CONFIG, 'utf8'));
  return {
    extends: resolve(CONFIG),
    compilerOptions: { rootDirs: [resolve('.'), folder] },
    include: [...include.map((path) => resolve(path)), folder],
    exclude: targets.map((path) => resolve(path)),
  };
}

/** 아직 쓰지 않은 글(새 파일 → 글)의 타입 오류들. 임시 폴더에 써서 재고 지운다. */
export function checkUnwritten(texts) {
  if (!existsSync(CHECKER) || !existsSync(CONFIG)) return null;
  const folder = mkdtempSync(join(tmpdir(), 'foms-move-'));
  try {
    for (const [path, text] of texts) {
      mkdirSync(dirname(join(folder, path)), { recursive: true });
      writeFileSync(join(folder, path), text);
    }
    const targets = [...texts.keys()];
    writeFileSync(join(folder, CONFIG), JSON.stringify(overlayConfig(folder, targets)));
    return readErrors(runChecker(folder), targets);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}
