/**
 * 표 바깥의 조각(거래구분 합계 · 도면 판 · 달 마감)이 끼워지는 이음.
 * 표와 조회는 이 이음만 부르고 조각을 import 하지 않는다. 조각은 시작 파일에서 `tab.parts` 에 끼운다.
 */

import type { Row } from './state';

export interface Parts {
  /** 표 위의 거래구분 합계를 화면이 가진 줄로 다시 센다. */
  mix: { render(): void };
  /** 위 줄의 마감 단추를 기준에 맞춰 보이고 감춘다. */
  closeBar: { sync(): void };
  /** 고른 프리랜서의 마감 기록을 다시 받는다. */
  closings: { load(): void };
  peek: {
    /** 품목 옆에 붙일 도면 단추. 도면이 없으면 null. */
    button(row: Row): HTMLElement | null;
    close(): void;
    /** 줄이 바뀐 뒤 합계와 열린 도면 판을 맞춘다. */
    sync(): void;
  };
}

export function emptyParts(): Parts {
  const idle = (): void => {};
  return {
    mix: { render: idle },
    closeBar: { sync: idle },
    closings: { load: idle },
    peek: { button: () => null, close: idle, sync: idle },
  };
}
