/** 묶음마다 거르기 단추를 눌렀을 때 남는 줄 · 제목 · 단추 모양. */

import { describe, expect, it, onTestFinished } from 'vitest';
import { startFilters } from '../../../frontend/regional/filter-others';
import { need, textOf, textsOf } from '../support/screen';

const HAUD = '하우드 시공';
const PARTNER = '협력사 시공';

const button = (filter: string, choice: string): string =>
  `<button data-regional-filter="${filter}" data-choice="${choice}"><i></i> ${choice}</button>`;

/** 제목과 단추, 줄 세 개가 있는 묶음 하나. */
function openCard(filters: Record<string, string[]>, body = 'class="card-body"'): HTMLElement {
  const root = document.createElement('div');
  const buttons = Object.entries(filters).flatMap(([filter, choices]) => choices.map((choice) => button(filter, choice)));
  root.innerHTML = `<div class="card">
    <div class="card-header"><h6>처음 제목</h6>${buttons.join('')}
      <button data-regional-fold><i id="toggle-icon" class="fas fa-eye-slash"></i> <span id="toggle-text">숨기기</span></button></div>
    <div ${body}><table><tbody>
      <tr class="construction-row" data-construction-type="${HAUD}" data-measurement-status="completed"><td>가</td></tr>
      <tr class="construction-row" data-construction-type="${HAUD}" data-measurement-status="completed"><td>나</td></tr>
      <tr class="construction-row" data-construction-type="미지정" data-measurement-status="completed"><td>다</td></tr>
    </tbody></table></div></div>`;
  document.body.append(root);
  onTestFinished(() => root.remove());
  startFilters(root);
  return root;
}

const openTypes = (filter: string): HTMLElement => openCard({ [filter]: [HAUD, PARTNER, 'all'] });
const buttonFor = (choice: string): string => `[data-choice="${choice}"]`;
const click = (root: HTMLElement, choice: string): void => need(root, buttonFor(choice)).click();
const visible = (root: HTMLElement): string[] => textsOf(root, 'tr:not([style*="none"])');

describe('시공 구분으로 거를 때', () => {
  it.each([
    ['pending', '진행 중인 주문', '협력사 시공 주문이 없습니다.'],
    ['shipping', '상차 예정 알림', '협력사 시공 상차 예정이 없습니다.'],
    ['completed', '완료된 주문', '완료된 협력사 시공 주문이 없습니다.'],
  ])('%s 묶음은 고른 줄만 남기고, 없으면 없다고 알린다', (filter, name, empty) => {
    const root = openTypes(filter);
    click(root, HAUD);
    expect(visible(root)).toEqual(['가', '나']);
    expect(textOf(root, 'h6')).toBe(`${name} - 하우드 시공 (2/3건)`);

    click(root, PARTNER);
    click(root, PARTNER);
    expect(visible(root)).toEqual([empty]);
    expect(textOf(root, 'h6')).toBe(`${name} - 협력사 시공 (0/3건)`);

    click(root, 'all');
    expect(visible(root)).toEqual(['가', '나', '다']);
    expect(textOf(root, 'h6')).toBe(`${name} (3건)`);
  });

  it('설치 예정 묶음은 맞는 줄이 없어도 안내 줄을 넣지 않는다', () => {
    const root = openTypes('scheduled');
    click(root, PARTNER);
    expect(visible(root)).toEqual([]);
    expect(textOf(root, 'h6')).toBe('설치 예정 - 협력사 시공 (0/3건)');
  });

  it('줄이 하나도 없으면 제목만 고친다', () => {
    const root = openTypes('pending');
    need(root, 'tbody').replaceChildren();
    click(root, HAUD);
    expect(visible(root)).toEqual([]);
    expect(textOf(root, 'h6')).toBe('진행 중인 주문 - 하우드 시공 (0/0건)');
  });
});

describe('실측 여부로 거를 때', () => {
  it('이름을 붙여 제목과 안내를 적는다', () => {
    const root = openCard({ measurement: ['completed', 'pending', 'all'] });
    click(root, 'pending');
    expect(visible(root)).toEqual(['실측대기 주문이 없습니다.']);
    expect(textOf(root, 'h6')).toBe('진행 중인 주문 - 실측대기 (0/3건)');
    click(root, 'completed');
    expect(visible(root)).toEqual(['가', '나', '다']);
    expect(textOf(root, 'h6')).toBe('진행 중인 주문 - 실측완료 (3/3건)');
  });

  it('방금 바뀐 실측 여부로 거른다', () => {
    const root = openCard({ measurement: ['pending'] });
    need(root, 'tr').dataset.measurementStatus = 'pending';
    click(root, 'pending');
    expect(visible(root)).toEqual(['가']);
  });
});

describe('단추 모양', () => {
  it('같은 거르기의 단추만 끄고 누른 단추를 켠다', () => {
    const root = openCard({ measurement: ['completed'], pending: [HAUD, PARTNER] });
    click(root, 'completed');
    click(root, HAUD);
    click(root, PARTNER);
    expect(textsOf(root, 'button.active')).toEqual(['completed', PARTNER]);
    expect(need(root, buttonFor('completed')).style.backgroundColor).toBe('#198754');
    expect(need(root, buttonFor(PARTNER)).style.backgroundColor).toBe('#0d6efd');
    expect(need(root, buttonFor(HAUD)).style.backgroundColor).toBe('');
  });

  it('단추 안의 그림을 눌러도 걸러진다', () => {
    const root = openTypes('pending');
    need(root, `${buttonFor(HAUD)} i`).click();
    expect(visible(root)).toEqual(['가', '나']);
  });
});

it('완료 묶음을 접었다가 편다', () => {
  const root = openCard({}, 'id="completed-orders-section" style="display: block;"');
  const seen = () => [need(root, '#completed-orders-section').style.display, textOf(root, '#toggle-text'), need(root, '#toggle-icon').className];
  need(root, '[data-regional-fold]').click();
  expect(seen()).toEqual(['none', '보이기', 'fas fa-eye']);
  need(root, '[data-regional-fold]').click();
  expect(seen()).toEqual(['block', '숨기기', 'fas fa-eye-slash']);
});
