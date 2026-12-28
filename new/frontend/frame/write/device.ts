/** 넣어 둔 저장을 보내는 쪽이 쓰는 기기 저장소. 어느 쪽 sync 가 실렸든 window 에 있는 것을 쓴다. */

import { page, type DeviceStore } from './device-types';

/** sync 를 받지 못했거나 옛 판이면 쓸 수 없다. 시작 파일이 먼저 보고 거른다. */
export const isDeviceReady = Boolean(page.fomsOfflineStore?.within);

export const device = page.fomsOfflineStore as DeviceStore;
