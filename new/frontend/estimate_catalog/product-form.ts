/** 제품 입력 칸을 읽고 채우고 비운다. */
import { field } from './fields';
import { addComma, readWhole, stripComma } from './numbers';
import type { CatalogProduct } from './page-data';
import { showToast } from './toast';

/** 고른 가격 방식의 칸만 보이고, 그 칸만 꼭 적게 한다. */
export function showPriceFields(): void {
  const type = field('pricingType').value;
  field('price1mGroup').classList.toggle('show', type === '1m');
  field('price30cmGroup').classList.toggle('show', type === '30cm');
  field('price1m').required = type === '1m';
  field('price30cm').required = type === '30cm';
  field('price1cm').required = type === '30cm';
}

export function showQuoteMin(): void {
  field('productQuoteMinGroup').classList.toggle('d-none', field('productQuoteRule').value !== 'floor');
}

function readPrices(type: string): object {
  if (type === '1m') return { price_1m: readWhole(field('price1m').value) };
  if (type !== '30cm') return {};
  return { price_30cm: readWhole(field('price30cm').value), price_1cm: readWhole(field('price1cm').value) };
}

/** 보낼 제품. 최소 길이를 적지 않았으면 알리고 `null`. */
export function readProductForm(id: number | null): object | null {
  const pricingType = field('pricingType').value;
  const brand = field('productBrand').value;
  const rule = field('productQuoteRule').value;
  const minimum = rule === 'floor' ? readWhole(field('productQuoteMin').value) : null;
  if (minimum !== null && minimum <= 0) {
    showToast('최소 길이(mm)를 숫자로 넣어 주세요.', false);
    return null;
  }
  return {
    id: id || null,
    name: field('productName').value,
    category: field('productCategory').value.trim(),
    pricing_type: pricingType,
    additional_options: [],
    coupon_type: field('couponType').value,
    coupon_value: parseFloat(stripComma(field('couponValue').value)) || 0,
    // 고르지 않은 칸은 보내지 않는다. 그러면 서버가 제품 이름으로 가른다.
    ...(brand ? { brand } : {}),
    ...(rule ? { quote_rule: rule } : {}),
    ...(minimum === null ? {} : { quote_min_mm: minimum }),
    ...readPrices(pricingType),
  };
}

/** 고를 수 있는 값이 아니면 맨 위의 '자동'을 고른다. */
function choose(id: string, value: string | null | undefined): void {
  const select = document.getElementById(id) as HTMLSelectElement;
  select.value = value && Array.from(select.options).some((option) => option.value === value) ? value : '';
}

export function fillProductForm(product: CatalogProduct): void {
  field('productId').value = String(product.id);
  field('productName').value = product.name;
  field('productCategory').value = product.category || '';
  choose('productBrand', product.brand);
  choose('productQuoteRule', product.quote_rule);
  showQuoteMin();
  if (product.quote_min_mm !== undefined) {
    field('productQuoteMin').value = product.quote_min_mm ? addComma(product.quote_min_mm) : '';
  }
  field('pricingType').value = product.pricing_type;
  // 휴대폰 화면의 고르기 상자도 바뀐 것을 알아야 해서 사람이 고른 것처럼 알린다.
  field('pricingType').dispatchEvent(new Event('change'));
  if (product.pricing_type === '1m') {
    field('price1m').value = addComma(product.price_1m) || '0';
  } else if (product.pricing_type === '30cm') {
    field('price30cm').value = addComma(product.price_30cm) || '0';
    field('price1cm').value = addComma(product.price_1cm) || '0';
  }
  field('couponType').value = product.coupon_type || 'percentage';
  field('couponValue').value = String(product.coupon_value || 0);
}

export function clearProductForm(): void {
  (document.getElementById('productForm') as HTMLFormElement).reset();
  field('productId').value = '';
  showQuoteMin();
  field('price1mGroup').classList.remove('show');
  field('price30cmGroup').classList.remove('show');
}
