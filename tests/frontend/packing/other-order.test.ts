/** 새 포장 스크립트. 시험은 옛것과 함께 쓰는 `other-order-cases.ts` 에 있다. 빌드처럼 두 창이 저마다 제 상태를 갖게 새로 불러온다. */
import { vi } from 'vitest';
import { otherOrderCases } from './other-order-cases';

otherOrderCases(async () => {
  vi.resetModules();
  await import('../../../frontend/packing/factory/main');
  vi.resetModules();
  await import('../../../frontend/packing/main');
});
