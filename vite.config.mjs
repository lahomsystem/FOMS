import { defineConfig } from 'vite';

// 이 파일만 .mjs 다. package.json 에 "type": "module" 을 적으면 저장소의 옛 .js 가 모두 ES 모듈로 읽혀 require() 가 깨진다.
// 이름은 templates 의 asset_url('dist/<이름>.js') 와 같다.
// 파일 이름에 해시를 넣지 않는다. 배포 중에는 새 화면이 옛 서버에 파일을 달라고 할 수 있어, 이름이 바뀌면 404 가 난다.
export default defineConfig({
  publicDir: false,
  build: {
    outDir: 'static/dist',
    target: ['chrome80', 'safari14'],
    modulePreload: false,
    rolldownOptions: {
      input: { 'overlay-fab': 'frontend/shell/overlay-fab.ts' },
      output: { entryFileNames: '[name].js' },
    },
  },
});
