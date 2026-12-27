/** 제품과 옵션 목록을 받아 찾기 쉽게 묶는다. */
import { defaultOrderer } from '../shared/company';

/** 고르는 창이 주는 추가옵션 하나. */
export interface OptionEntry {
  name: string;
  price: number;
  category: string;
  token: string; // '카테고리 > 이름'
}

interface Product {
  id?: number | string;
  name?: string;
}

interface OptionCategory {
  name?: string;
  options?: ({ name?: string; price?: number | string } | null)[];
}

interface OrdererData {
  parties?: { orderer?: string | { name?: string; value?: string } };
}

interface CatalogAnswer {
  success?: boolean;
  products?: (Product | null)[];
  spec_field_presets?: Record<string, ({ name?: string } | null)[]>;
  categories?: (OptionCategory | null)[];
}

// 하나 고르는 창을 붙일 글자 칸(제품명은 따로 다루고, 옵션은 여러 개 고르는 창을 쓴다).
export const PRESET_FIELDS = ['color', 'handle', 'internal', 'misc'];
export const FIELD_LABELS = { color: '색상', handle: '손잡이', internal: '내부', misc: '기타 / 설치위치' };
export const INTERNAL_CATEGORY = '내부구성'; // 내부 칸 데이터 출처(추가옵션 카테고리명)

let _catalogPromise: Promise<void[]> | null = null;
export let productNames: string[] | null = null; // 제품명 고르는 창에 보일 이름(앞뒤 빈칸 없음)
let _productByName: Map<string, Product | null> | null = null; // 맞춰 보기용 이름 → 제품
export let presets: NonNullable<CatalogAnswer['spec_field_presets']> | null = null; // 칸 이름 → 고를 값
export let optionList: OptionEntry[] | null = null; // 카테고리를 풀어 한 줄로 늘어놓은 추가옵션
export let optionsByCategory: Record<string, string[]> | null = null; // 카테고리 이름 → 옵션 이름(아직 읽는 곳은 없다)
export let optionLookup: Map<string, OptionEntry> | null = null; // 맞춰 보기용 글자 → 옵션

// ----- 목록은 처음 쓸 때 받는다 -----
function _fetchJson(url: string): Promise<CatalogAnswer | null> {
  return fetch(url, { headers: { 'Accept': 'application/json' } })
    .then(function (r) { return r.json(); });
}

/** 맞춰 보기 전에 빈칸을 없애고 '›' 는 '>' 로 바꾸고 소문자로 만든다. */
export function norm(s: unknown): string {
  return String(s == null ? '' : s).replace(/\s+/g, '').replace(/›/g, '>').toLowerCase();
}

function _structuredOrdererName(structuredData: OrdererData): string {
  const parties = structuredData && structuredData.parties;
  const orderer = parties && parties.orderer;
  if (!orderer) return '';
  if (typeof orderer === 'string') return orderer;
  return orderer.name || orderer.value || '';
}

function _currentOrdererName(): string {
  const direct = document.getElementById('erp-orderer-direct') as HTMLInputElement | null;
  const selectEl = document.getElementById('erp-orderer-select') as HTMLSelectElement | null;
  const input = document.getElementById('erp-orderer') as HTMLInputElement | null;
  if (direct && direct.checked && input) return input.value || '';
  if (selectEl) return selectEl.value || '';
  return input ? input.value : '';
}

export function isLahomOrderer(structuredData?: OrdererData | null): boolean {
  const ordererName = structuredData ? _structuredOrdererName(structuredData) : _currentOrdererName();
  return String(ordererName || '') === defaultOrderer();
}

function _buildOptionIndex(cats: (OptionCategory | null)[]): void {
  const list: OptionEntry[] = [];
  const byCategory: Record<string, string[]> = {};
  const lookup = new Map<string, OptionEntry>();
  optionList = list;
  optionsByCategory = byCategory;
  optionLookup = lookup;
  cats.forEach(function (cat) {
    const catName = (cat && cat.name) ? String(cat.name) : '';
    const names: string[] = [];
    (cat && cat.options ? cat.options : []).forEach(function (o) {
      if (!(o && o.name)) return;
      const entry = {
        name: String(o.name),
        price: Number(o.price) || 0,
        category: catName,
        token: (catName ? catName + ' > ' : '') + o.name
      };
      list.push(entry);
      names.push(entry.name);
      lookup.set(norm(entry.token), entry);
      const nk = norm(entry.name);
      if (!lookup.has(nk)) lookup.set(nk, entry); // 이름만 적어도 찾는다(같은 이름은 먼저 나온 것)
    });
    if (catName) byCategory[catName] = names;
  });
}

function _buildProductIndex(products: (Product | null)[]): void {
  const names: string[] = [];
  const byName = new Map<string, Product | null>();
  productNames = names;
  _productByName = byName;
  (products || []).forEach(function (p) {
    const nm = String((p && p.name) || '').trim();
    if (!nm) return;
    names.push(nm);
    const k = norm(nm);
    if (!byName.has(k)) byName.set(k, p);
  });
  names.sort(function (a, b) { return a < b ? -1 : (a > b ? 1 : 0); });
}

export function ensureCatalog(): Promise<void[]> {
  if (_catalogPromise) return _catalogPromise;
  _catalogPromise = Promise.all([
    _fetchJson('/api/wdcalculator/products').then(function (d) {
      _buildProductIndex((d && d.success && Array.isArray(d.products)) ? d.products : []);
    }).catch(function () { _buildProductIndex([]); }),
    _fetchJson('/api/wdcalculator/spec-field-presets').then(function (d) {
      presets = (d && d.success && d.spec_field_presets) ? d.spec_field_presets : {};
    }).catch(function () { presets = {}; }),
    _fetchJson('/api/wdcalculator/additional-options/categories').then(function (d) {
      _buildOptionIndex((d && d.success && Array.isArray(d.categories)) ? d.categories : []);
    }).catch(function () { _buildOptionIndex([]); })
  ]);
  return _catalogPromise;
}

// ----- 찾기 -----
export function findProductByName(name: string): Product | null {
  if (!_productByName) return null;
  return _productByName.get(norm(name)) || null;
}
