import { rmSync } from 'node:fs';
import { defineConfig } from 'vite';

// 설정 파일만 .mjs 다. package.json 에 "type": "module" 을 적으면 저장소의 옛 .js 가 모두 ES 모듈로 읽혀 require() 가 깨진다.
// 이름은 templates 의 asset_url('dist/<이름>.js') · asset_url('dist/<이름>.css') 와 같다.
// 파일 이름에 해시를 넣지 않는다. 배포 중에는 새 화면이 옛 서버에 파일을 달라고 할 수 있어, 이름이 바뀌면 404 가 난다.
const OUT_DIR = 'static/dist';

// 어느 화면에서나 문서마다 한 번만 도는 스크립트. <script type="module"> 로 싣는다.
// 함께 묶으면 같이 쓰는 코드가 이름에 해시가 붙은 조각 파일로 떨어지므로, 화면 스크립트처럼 하나씩 따로 묶는다.
const SHARED_SCRIPTS = {
  'overlay-fab': 'frontend/shell/overlay-fab.ts',
  'my-tasks': 'frontend/my_tasks/main.ts',
  'order-hold': 'frontend/order_hold/main.ts',
  'install-checklist-desk': 'frontend/install_checklist/desk/main.ts',
  'split-install': 'frontend/split_install/main.ts',
  'split-install-ask': 'frontend/split_install/ask/main.ts',
  'drawing-base-compare': 'frontend/drawing_base/compare/main.ts',
  'drawing-base-item-pick': 'frontend/drawing_base/item_pick/main.ts',
  'drawing-detail-item-link': 'frontend/drawing_detail/cards/item-link-main.ts',
  'drawing-detail-transfer-fix': 'frontend/drawing_detail/cards/transfer-fix-main.ts',
};

// 화면 조각에 들어 있어 화면을 열 때마다 다시 도는 스크립트. <script defer> 로 싣는다.
// 브라우저는 주소가 같은 모듈을 한 번만 돌리므로 모듈로 내지 않고, 파일 하나에 다 담은 보통 스크립트(iife)로 낸다.
// 여러 엔트리가 함께 쓰는 코드는 파일마다 따로 들어가서, 그 안의 변수는 서로 이어지지 않는다.
const SCREEN_SCRIPTS = {
  'settlement': 'frontend/settlement/main.ts',
  'settlement-channel': 'frontend/settlement/channel.ts',
  'completion': 'frontend/completion/main.ts',
  'order-extras': 'frontend/order_extras/main.ts',
  'install-checklist-phone': 'frontend/install_checklist/phone/main.ts',
};

const STYLES = {
  'my-tasks.css': 'frontend/my_tasks/main.css',
  'order-hold.css': 'frontend/order_hold/main.css',
  'settlement.css': 'frontend/settlement/main.css',
  'settlement-channel.css': 'frontend/settlement/channel.css',
  'completion.css': 'frontend/completion/main.css',
  'order-extras.css': 'frontend/order_extras/css/main.css',
  'install-checklist-desk.css': 'frontend/install_checklist/css/desk.css',
  'install-checklist-phone.css': 'frontend/install_checklist/css/phone.css',
  'split-install.css': 'frontend/split_install/css/split-install.css',
  'split-install-ask.css': 'frontend/split_install/css/ask.css',
  'drawing-base-compare.css': 'frontend/drawing_base/css/transfer-compare.css',
  'drawing-base-item-pick.css': 'frontend/drawing_base/css/item-pick.css',
};

/** 스크립트 하나만 빌드하는 환경. 다른 파일을 부르지 않고 파일 하나에 다 담는다. */
function scriptEnvironment([name, source], output) {
  const environment = {
    consumer: 'client',
    build: {
      rolldownOptions: {
        input: { [name]: source },
        output: { entryFileNames: '[name].js', ...output, codeSplitting: false },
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
          input: STYLES,
          output: { entryFileNames: '[name].js', assetFileNames: '[name][extname]' },
        },
      },
    },
    ...Object.fromEntries([
      ...Object.entries(SHARED_SCRIPTS).map((entry) => scriptEnvironment(entry, { format: 'es' })),
      ...Object.entries(SCREEN_SCRIPTS).map((entry) => scriptEnvironment(entry, { format: 'iife', strict: true })),
    ]),
  },
});
