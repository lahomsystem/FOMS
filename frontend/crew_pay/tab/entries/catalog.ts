/** 그날 쓰는 단가표의 추가 항목과 AS 항목. */

import { request } from '../server';
import type { Tab } from '../state';
import type { AsItem, ExtraItem, PriceVersion, SavedSettings } from '../types';

export interface Catalog {
  extras: ExtraItem[];
  as_items: AsItem[];
}

/** 그날까지 적용을 시작한 표 가운데 가장 늦은 것. 모두 그날 뒤에 시작하면 맨 앞의 표를 쓴다. */
export function versionFor(day: string, versions: readonly PriceVersion[]): PriceVersion | undefined {
  let found: PriceVersion | undefined;
  for (const version of versions) {
    if (version.effective_date <= day && (!found || version.effective_date >= found.effective_date)) found = version;
  }
  return found ?? versions[0];
}

/** 설정은 그사이 바뀔 수 있어 창을 열 때마다 새로 읽는다. */
export async function loadCatalog(tab: Tab, day: string): Promise<Catalog> {
  const { data } = await request<SavedSettings>('GET', tab.urls.settings);
  const version = versionFor(day, data?.settings?.price_versions ?? []);
  return { extras: version?.extras ?? [], as_items: version?.as_items ?? [] };
}
