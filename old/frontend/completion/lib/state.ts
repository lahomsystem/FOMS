/** 지금 열린 완료 화면의 상태. 화면을 열 때마다 스크립트가 다시 돌아 새로 시작한다. */
import type { Order, ScreenView, Visit, Week } from './types';

interface State {
  view: ScreenView;
  asInstaller: boolean;
  canUpload: boolean;
  canFinance: boolean;
  directUpload: boolean;
  /** 폰에서 고른 탭. */
  tab: string;
  /** 폰에서 고른 날. 'all' 은 이번 주. */
  day: string;
  orders: Order[];
  visits: Visit[];
  /** '더 보기'로 불러온 지난 것. */
  older: Order[];
  olderVisits: Visit[];
  olderLoaded: boolean;
  today: string;
  week: Week;
  worker: string;
  manager: string;
}

export const state: State = {
  view: 'boss',
  asInstaller: false,
  canUpload: false,
  canFinance: false,
  directUpload: false,
  tab: 'today',
  day: 'all',
  orders: [],
  visits: [],
  older: [],
  olderVisits: [],
  olderLoaded: false,
  today: '',
  week: { total: 0, done: 0, as: 0, left: 0, label: '' },
  worker: '',
  manager: '',
};

/** 템플릿이 화면 뿌리에 적어 둔 갈래와 권한을 읽는다. */
export function readScreen({ dataset }: HTMLElement): void {
  state.view = (dataset.completionView || 'boss') as ScreenView;
  state.asInstaller = dataset.asInstaller === 'true';
  state.canUpload = dataset.canUpload === 'true';
  state.canFinance = dataset.canFinance === 'true';
  state.directUpload = dataset.directUpload === 'true';
  state.tab = state.view === 'sales' ? 'week' : 'today';
}
