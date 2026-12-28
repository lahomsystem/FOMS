/** 마법사의 여러 파일이 함께 읽고 고치는 상태. */
import type { WizardState } from './types';

interface Wizard {
  state: WizardState;
  /** 보고 있는 시트가 몇째인지(0부터). */
  current: number;
  dirty: boolean;
  /** 사람이 고친 것이 있는지. 화면이 스스로 채운 것만으로는 자동 저장하지 않는다. */
  userDirty: boolean;
  /** 남의 저장과 부딪쳐 '내 버전 유지'를 고른 뒤다. 사람이 저장 단추를 눌러야 덮어쓴다. */
  autosaveSuspended: boolean;
  /** 불러온 도면이 서버에 저장된 때. 다음 저장에 돌려보내 그 사이 남이 저장했는지 가린다. */
  baseUpdatedAt: string | null;
  /** 고른 것들의 id. 하나도 없으면 빈 목록이다. */
  selectedIds: string[];
  /** 고른 것 가운데 마지막 것의 id. */
  selected: string | null;
  /** 끌거나 크기를 바꾸는 중. 끝날 때까지 자동 저장을 미룬다. */
  dragActive: boolean;
}

export const wiz: Wizard = {
  state: { v: 1, sheets: [] },
  current: 0,
  dirty: false,
  userDirty: false,
  autosaveSuspended: false,
  baseUpdatedAt: null,
  selected: null,
  selectedIds: [],
  dragActive: false,
};
