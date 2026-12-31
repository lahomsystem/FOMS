/** 설정 화면에 끼우는 나머지 상자: 운임표, AS 항목, 기사님별 지급 방식, 지사, 지난 버전 보기. */

import type { Tab } from '../state';
import type { AsItem, CrewAccount, Origin, PriceVersion, Settings, WorkerSetting } from '../types';
import { addAsRow, asBox, collectAsItems, removeAsRow } from './as-box';
import { collectFreight, collectOrigin, freightBox } from './freight-box';
import { FreightPreview } from './freight-preview';
import { branchBox } from './branch/box';
import { toggleHistory } from './history';
import { collectWorkers, showPayNote, workersBox } from './workers-box';

/** 상자를 그릴 때 쓰는 값. */
export interface Draft {
  settings: Settings;
  /** 칸에 채울 단가표. 저장한 것 가운데 맨 뒤의 것이고, 없으면 빈 단가표다. */
  version: PriceVersion;
  /** 출고 설정에 있는 기사님 이름. */
  names: readonly string[];
  accounts: readonly CrewAccount[];
  /** 그리고 나서 거점 주소 칸으로 갈 지사 이름. */
  focusBranch?: string;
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
  branch(draft: Draft): HTMLElement | null;
  /** 상자를 모두 화면에 붙인 뒤에 할 일. */
  drawn(draft: Draft): void;
  /** 틀린 칸이 있으면 직원이 읽을 글을 단 Error 를 던진다. */
  collect(settings: Settings): ExtraValues;
}

/** 화면을 켤 때 한 번 만든다. `form` 은 설정 칸이 모두 들어가는 자리이고, 다시 그려도 바뀌지 않는다. */
export function extraBoxes(tab: Tab, form: HTMLElement): ExtraBoxes {
  const preview = new FreightPreview(tab, form);
  /** 화면에 그려 둔 설정. 지난 버전 목록이 읽는다. */
  let shown: Settings = {};
  const onClick = (event: Event): void => {
    const target = event.target as Element;
    const removing = target.closest('[data-ip-as-del]');
    const history = target.closest('[data-ip-history]');
    if (target.closest('[data-ip-add-as]')) addAsRow(form);
    else if (removing) removeAsRow(removing);
    else if (history) toggleHistory(form, history, shown.price_versions ?? []);
  };
  return {
    listen: () => {
      preview.listen();
      form.addEventListener('click', onClick);
      form.addEventListener('change', (event) => { showPayNote(event.target as Element); });
    },
    freight: ({ settings, version }) => freightBox(version.freight ?? {}, settings.origin ?? {}),
    asItems: ({ version }) => asBox(version),
    workers: ({ settings, names, accounts }) => workersBox(settings.workers ?? [], names, accounts),
    branch: ({ settings, names, focusBranch }) => branchBox(tab, settings, names, focusBranch),
    drawn: ({ settings }) => {
      shown = settings;
      void preview.run();
    },
    // 위에 있는 상자의 틀린 칸부터 알린다. 운임은 틀린 칸을 빼고 보내므로 알릴 것이 없다.
    collect: (settings) => ({
      as_items: collectAsItems(form),
      workers: collectWorkers(form, settings),
      origin: collectOrigin(form, settings.origin ?? {}),
      freight: collectFreight(form),
    }),
  };
}
