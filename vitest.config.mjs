import { defineConfig } from 'vitest/config';

// 화면 코드 시험의 설정. 빌드 설정(vite.config.mjs)과 섞이지 않게 따로 둔다. 이 파일이 있으면 Vitest 는 빌드 설정을 읽지 않는다.
export default defineConfig({
  test: {
    environment: 'happy-dom',
    include: ['tests/frontend/**/*.test.ts'],
  },
});
