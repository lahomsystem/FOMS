import { existsSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { defineConfig } from 'vite';

// 설정 파일만 .mjs 다. package.json 에 "type": "module" 을 적으면 저장소의 옛 .js 가 모두 ES 모듈로 읽혀 require() 가 깨진다.
// 이름은 templates 의 asset_url('dist/<이름>.js') · asset_url('dist/<이름>.css') 와 같다.
// 파일 이름에 해시를 넣지 않는다. 배포 중에는 새 화면이 옛 서버에 파일을 달라고 할 수 있어, 이름이 바뀌면 404 가 난다.
const OUT_DIR = 'static/dist';

// 무엇을 빌드할지는 frontend/<폴더>/entries.json 에 적는다. 구역마다 제 폴더만 고치면 되게 하려는 것이다.
// 칸은 셋이고, 값은 { 내보내는 이름: 그 폴더에서부터 적은 소스 길 } 이다.
// - shared: 어느 화면에서나 문서마다 한 번만 도는 스크립트. <script type="module"> 로 싣는다.
//   함께 묶으면 같이 쓰는 코드가 이름에 해시가 붙은 조각 파일로 떨어지므로, 화면 스크립트처럼 하나씩 따로 묶는다.
// - screens: 화면 조각에 들어 있어 화면을 열 때마다 다시 도는 스크립트. <script defer> 로 싣는다.
//   브라우저는 주소가 같은 모듈을 한 번만 돌리므로 모듈로 내지 않고, 파일 하나에 다 담은 보통 스크립트(iife)로 낸다.
// 스크립트는 여러 파일이 함께 쓰는 코드가 파일마다 따로 들어가서, 그 안의 변수는 서로 이어지지 않는다.
// - styles: CSS. 이름에 .css 까지 적는다.
const GROUPS = ['shared', 'screens', 'styles'];

/** 폴더 이름순으로 entries.json 을 모아, 칸마다 { name, folder, source } 목록으로 돌려준다. */
export function readEntries(root) {
  const entries = Object.fromEntries(GROUPS.map((group) => [group, []]));
  for (const folder of readdirSync(join(root, 'frontend')).sort()) {
    const table = `frontend/${folder}/entries.json`;
    if (!existsSync(join(root, table))) continue;
    for (const [group, files] of Object.entries(JSON.parse(readFileSync(join(root, table), 'utf8')))) {
      if (!GROUPS.includes(group)) {
        throw new Error(`${table}: '${group}' 은(는) 모르는 칸입니다. ${GROUPS.join(', ')} 가운데 하나를 적어 주세요.`);
      }
      for (const [name, file] of Object.entries(files)) {
        const source = `frontend/${folder}/${file}`;
        if (!existsSync(join(root, source))) {
          throw new Error(`${table}: '${name}' 에 적은 파일 ${source} 이(가) 없습니다.`);
        }
        entries[group].push({ name, folder, source });
      }
    }
  }
  return entries;
}

/** 내보낼 이름이 서로 겹치거나 제 폴더 이름으로 시작하지 않으면 멈춘다. shell 은 여러 화면이 함께 쓰는 것이라 이름이 자유롭다. */
export function checkNames(entries) {
  const owners = new Map();
  for (const group of GROUPS) {
    for (const { name, folder, source } of entries[group]) {
      const output = group === 'styles' ? name : `${name}.js`;
      if (owners.has(output)) {
        throw new Error(`내보낼 파일 이름 ${output} 이(가) 겹칩니다: ${owners.get(output)} 와 ${source}`);
      }
      owners.set(output, source);
      const prefix = folder.replaceAll('_', '-');
      if (folder !== 'shell' && name !== prefix && !name.startsWith(`${prefix}-`) && !name.startsWith(`${prefix}.`)) {
        throw new Error(`frontend/${folder}/entries.json: '${name}' 은(는) 폴더 이름인 '${prefix}' (으)로 시작해야 합니다.`);
      }
    }
  }
}

const ENTRIES = readEntries('.');
checkNames(ENTRIES);

/** 목록을 rolldown 의 input 꼴 { 이름: 소스 } 로 바꾼다. */
function inputOf(list) {
  return Object.fromEntries(list.map(({ name, source }) => [name, source]));
}

// 적지 않으면 그림 같은 딸린 파일의 이름에 해시가 붙는다.
const FILE_NAMES = { entryFileNames: '[name].js', assetFileNames: '[name][extname]' };

/** 스크립트 하나만 빌드하는 환경. 다른 파일을 부르지 않고 파일 하나에 다 담는다. */
function scriptEnvironment({ name, source }, output) {
  const environment = {
    consumer: 'client',
    build: {
      rolldownOptions: {
        input: { [name]: source },
        output: { ...FILE_NAMES, ...output, codeSplitting: false },
      },
    },
  };
  // 환경 이름에는 '-' 를 쓸 수 없다.
  return [name.replaceAll('-', '_'), environment];
}

/** 폴더를 비우고 차례로 빌드한다. 하나라도 실패하면 다시 비워, 일부만 나온 폴더를 다 된 빌드로 잘못 보지 않게 한다. */
async function buildAll(builder) {
  const clear = () => rmSync(OUT_DIR, { recursive: true, force: true });
  clear();
  try {
    for (const environment of Object.values(builder.environments)) {
      await builder.build(environment);
    }
  } catch (error) {
    clear();
    throw error;
  }
}

export default defineConfig({
  // 적지 않으면 CSS 안의 그림 주소가 /month-01.webp 처럼 적혀 404 가 난다.
  base: '/static/dist/',
  publicDir: false,
  build: {
    outDir: OUT_DIR,
    // 여러 번 나누어 빌드하므로 저마다 비우면 앞서 나온 파일이 지워진다. 비우는 일은 buildAll 이 한 번만 한다.
    emptyOutDir: false,
    // 빌드는 새 문법만 낮춘다. 이 브라우저에 없는 함수는 tsconfig 의 lib(ES2020)와 clean_area.py 가 막는다.
    target: ['chrome80', 'safari14'],
    modulePreload: false,
    // 줄이면 옛 브라우저에 맞춘다며 규칙과 값을 바꿔 쓴다. 적은 그대로 내보낸다.
    cssMinify: false,
  },
  builder: { buildApp: buildAll },
  environments: {
    client: {
      build: {
        rolldownOptions: {
          input: inputOf(ENTRIES.styles),
          output: FILE_NAMES,
        },
      },
    },
    ...Object.fromEntries([
      ...ENTRIES.shared.map((entry) => scriptEnvironment(entry, { format: 'es' })),
      ...ENTRIES.screens.map((entry) => scriptEnvironment(entry, { format: 'iife', strict: true })),
    ]),
  },
});
