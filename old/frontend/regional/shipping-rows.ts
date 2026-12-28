/** 상차 그림에 넣을 줄을 화면에서 읽어 지역 차례로 세운다. */

/** 그림의 한 줄. 날짜는 'YYYY-MM-DD' 이고, 정하지 않았으면 빈 글자다. */
export interface ShippingRow {
  customer: string;
  phone: string;
  address: string;
  product: string;
  shipping_date: string;
  scheduled_date: string;
  memo: string;
  is_as_schedule: boolean;
  is_factory2: boolean;
  /** 둘째 공장 표시에 적는 이름. 서버가 회사 값에서 읽어 카드에 적어 둔다. */
  factory2_label: string;
  /** 주소에서 읽은 시/도. */
  region: string;
}

const REGION_ORDER = [
  '서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종',
  '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주'
];
// 서버 address_converter._normalize_address 의 줄임말 표와 같다.
const REGION_CANON: Record<string, string> = {
  '서울': '서울', '서울특별시': '서울',
  '부산': '부산', '부산광역시': '부산',
  '대구': '대구', '대구광역시': '대구',
  '인천': '인천', '인천광역시': '인천',
  '광주': '광주', '광주광역시': '광주',
  '대전': '대전', '대전광역시': '대전',
  '울산': '울산', '울산광역시': '울산',
  '세종': '세종', '세종시': '세종', '세종특별자치시': '세종',
  '경기': '경기', '경기도': '경기',
  '강원': '강원', '강원도': '강원', '강원특별자치도': '강원',
  '충북': '충북', '충청북도': '충북',
  '충남': '충남', '충청남도': '충남',
  '전북': '전북', '전라북도': '전북', '전북특별자치도': '전북',
  '전남': '전남', '전라남도': '전남',
  '경북': '경북', '경상북도': '경북',
  '경남': '경남', '경상남도': '경남',
  '제주': '제주', '제주도': '제주', '제주특별자치도': '제주'
};

/** 주소의 첫 낱말로 시/도를 가린다. 모르는 곳은 '기타'다. */
function regionOf(address: string): string {
  if (!address) return '기타';
  const token = String(address).trim().split(/\s+/)[0] || '';
  return REGION_CANON[token] || '기타';
}

/** 시/도의 차례. '기타'는 맨 뒤다. */
function regionIndex(canon: string): number {
  const i = REGION_ORDER.indexOf(canon);
  return i === -1 ? 999 : i;
}

function trimmed(node: Element | null | undefined): string {
  return (node?.textContent || '').trim();
}

/** 이름 칸에서 배지를 걷어 내고 이름만 읽는다. */
function readName(nameNode: Element | null | undefined) {
  if (!nameNode) return { customer: '', is_factory2: false };
  const copy = nameNode.cloneNode(true) as Element;
  copy.querySelector('.regional-as-schedule-badge')?.remove();
  const factory2 = copy.querySelector('.badge.bg-warning');
  factory2?.remove();
  return { customer: trimmed(copy), is_factory2: !!factory2 };
}

/** 고객 칸은 td > .d-flex > div > [div(이름과 배지), small(전화)] 꼴이다. */
function readCustomer(tr: Element) {
  const outer = tr.querySelector('td .d-flex.align-items-center')?.querySelector('div');
  return { ...readName(outer?.querySelector('div')), phone: trimmed(outer?.querySelector('small')) };
}

/** 칸에는 글이 잘려 보일 수 있어 title 을 먼저 읽는다. */
function fullText(cell: Element | undefined): string {
  return (cell?.getAttribute('title') || cell?.textContent || '').trim();
}

/** 적는 칸에 지금 들어 있는 값. 아직 저장하지 않은 것도 그대로 읽는다. */
function typedValue(tr: Element, selector: string): string {
  return (tr.querySelector<HTMLInputElement | HTMLTextAreaElement>(selector)?.value || '').trim();
}

function extractRow(tr: Element): Omit<ShippingRow, 'factory2_label'> {
  const [addressCell, productCell] = tr.querySelectorAll('td.cell-wrap, td.text-truncate');
  const address = fullText(addressCell);
  return {
    ...readCustomer(tr),
    address,
    product: fullText(productCell),
    shipping_date: typedValue(tr, 'input[data-field="shipping_scheduled_date"]'),
    scheduled_date: typedValue(tr, 'input[data-field="scheduled_date"]'),
    memo: typedValue(tr, 'textarea.regional-memo'),
    is_as_schedule: tr.getAttribute('data-as-shipping-schedule') === 'true',
    region: regionOf(address),
  };
}

/** 빠른 날부터. 정하지 않은 것은 맨 뒤다. */
function compareDates(a: string, b: string): number {
  if (a === b) return 0;
  if (!a) return 1;
  if (!b) return -1;
  return a < b ? -1 : 1;
}

/** 상차일 → 시/도 → 설치일 → 주소. 화면의 차례를 정하는 서버의 shipping_alerts 정렬과 같아야 한다. */
function compareRows(a: ShippingRow, b: ShippingRow): number {
  return compareDates(a.shipping_date, b.shipping_date)
    || regionIndex(a.region) - regionIndex(b.region)
    || compareDates(a.scheduled_date, b.scheduled_date)
    || a.address.localeCompare(b.address, 'ko');
}

/** 시공 구분으로 걸러 숨긴 줄은 빼고, 보이는 줄만 차례대로 모은다. */
export function collectVisibleRows(card: Element): ShippingRow[] {
  const label = (card as HTMLElement).dataset.factory2Label ?? '';
  return Array.from(card.querySelectorAll<HTMLElement>('tbody tr.construction-row'))
    .filter((tr) => tr.style.display !== 'none')
    .map((tr) => ({ ...extractRow(tr), factory2_label: label }))
    .sort(compareRows);
}
