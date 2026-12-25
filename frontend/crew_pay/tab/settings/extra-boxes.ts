/** 설정 화면에 끼우는 나머지 상자: 운임표, AS 항목, 기사님별 지급 방식, 지난 버전 보기. */

import type { Tab } from '../state';
import type { AsItem, CrewAccount, Origin, PriceVersion, Settings, WorkerSetting } from '../types';
import { versionToEdit } from './version';

/** 상자를 그릴 때 쓰는 값. */
export interface Draft {
  settings: Settings;
  /** 칸에 채울 단가표. 저장한 것 가운데 맨 뒤의 것이고, 없으면 빈 단가표다. */
  version: PriceVersion;
  /** 출고 설정에 있는 기사님 이름. */
  names: readonly string[];
  accounts: readonly CrewAccount[];
}

/** 이 상자들의 칸에서 모은 값. */
export interface ExtraValues {
  /** 금액을 비워 둔 항목은 NaN 이다. */
  as_items: AsItem[];
  freight: Record<string, number>;
  workers: WorkerSetting[];
  origin: Origin;
}

export interface ExtraBoxes {
  /** 누르고 적는 일을 듣기 시작한다. 화면을 켤 때 한 번만 부른다. */
  listen(): void;
  freight(draft: Draft): HTMLElement | null;
  asItems(draft: Draft): HTMLElement | null;
  workers(draft: Draft): HTMLElement | null;
  /** 상자를 모두 화면에 붙인 뒤에 할 일. */
  drawn(draft: Draft): void;
  /** 틀린 칸이 있으면 직원이 읽을 글을 단 Error 를 던진다. */
  collect(settings: Settings): ExtraValues;
}

/** 칸이 없는 값은 저장해 둔 그대로 다시 보내 지워지지 않게 한다. */
function keepSaved(settings: Settings): ExtraValues {
  const { workers = [], origin = {} } = settings;
  const last = versionToEdit(settings);
  return {
    as_items: last.as_items ?? [],
    freight: last.freight ?? {},
    workers,
    origin: { address: origin.address ?? '', lat: origin.lat ?? null, lng: origin.lng ?? null },
  };
}

/** 화면을 켤 때 한 번 만든다. `form` 은 설정 칸이 모두 들어가는 자리이고, 다시 그려도 바뀌지 않는다. */
export function extraBoxes(_tab: Tab, _form: HTMLElement): ExtraBoxes {
  return {
    listen: () => undefined,
    freight: () => null,
    asItems: () => null,
    workers: () => null,
    drawn: () => undefined,
    collect: keepSaved,
  };
}
