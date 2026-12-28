/** 마지막으로 받은 설정. 단가 · 분류 · AS 항목 · 기사님 이름을 고르는 칸들이 함께 쓴다. */

import { versionFor } from '../entries/catalog';
import { request } from '../server';
import type { Tab } from '../state';
import type { PriceVersion, SavedSettings, Settings } from '../types';

interface Kept {
  version: number | undefined;
  settings: Settings;
}

const kept = new WeakMap<Tab, Kept>();

function keep(tab: Tab, next: Kept): Kept {
  kept.set(tab, next);
  return next;
}

/** 받아 둔 설정. 아직 받은 적이 없으면 null 이다. */
export function keptSettings(tab: Tab): Settings | null {
  return kept.get(tab)?.settings ?? null;
}

/** 서버에서 새로 읽는다. */
export async function readSettings(tab: Tab): Promise<Settings> {
  return (await readFresh(tab)).settings;
}

async function readFresh(tab: Tab): Promise<Kept> {
  const { data } = await request<SavedSettings>('GET', tab.urls.settings);
  return keep(tab, { version: data?.version, settings: data?.settings ?? {} });
}

/** 받아 둔 설정이 있으면 그것을, 없으면 읽어서 준다. */
export async function settingsOf(tab: Tab): Promise<Settings> {
  return keptSettings(tab) ?? readSettings(tab);
}

/** 새로 읽은 설정에 `change` 를 더해 저장한다. 낡은 화면으로 남이 저장한 것을 덮지 않으려고 늘 새로 읽는다. */
export async function changeSettings(tab: Tab, change: (settings: Settings) => void): Promise<void> {
  const { version, settings } = await readFresh(tab);
  const next = JSON.parse(JSON.stringify(settings)) as Settings; // structuredClone 은 크롬 80 · 사파리 14 에 없다
  change(next);
  const { data } = await request<SavedSettings>('PUT', tab.urls.settings, { base_version: version, settings: next });
  keep(tab, { version: data?.version, settings: data?.settings ?? next });
}

/** 그날 쓰는 단가표. 받아 둔 설정에서 고른다. 날짜가 없으면 가장 늦은 표다. */
export function priceFor(tab: Tab, day: string | null | undefined): Partial<PriceVersion> {
  return versionFor(String(day), keptSettings(tab)?.price_versions ?? []) ?? {};
}

/** 그날 고를 수 있는 분류. 단가표의 분류 뒤에 규칙에만 있는 분류를 잇는다. */
export function categoriesFor(tab: Tab, day: string | null | undefined): string[] {
  const fromRules = (keptSettings(tab)?.category_rules ?? []).map((rule) => rule.category).filter(Boolean);
  return [...new Set([...Object.keys(priceFor(tab, day).rates ?? {}), ...fromRules])];
}
