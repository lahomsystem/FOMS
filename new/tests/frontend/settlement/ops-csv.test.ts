import { expect, it, onTestFinished, vi } from 'vitest';
import type { Row } from '../../../frontend/settlement/ops/model';
import { press, textOf } from '../support/screen';
import { openOps, row } from './ops-screen';

const HEADERS = '주문번호,고객명,채널,완료일,출고가,예약금,예약금확인,잔금,과입금,잔금확인,경과일,현금영수증,차감청구';
const BUTTON = '[data-settlement-ops-csv]';

/** 브라우저의 내려받기 대신 파일 이름과 내용을 모은다. */
function catchFiles(): { name: string; blob: Blob }[] {
  const files: { name: string; blob: Blob }[] = [];
  const blobs = new Map<string, Blob>();
  const make = vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => {
    const url = `blob:https://foms.test/${blobs.size}`;
    blobs.set(url, blob as Blob);
    return url;
  });
  const drop = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    const blob = blobs.get(this.href);
    if (blob) files.push({ name: this.download, blob });
  });
  onTestFinished(() => { for (const spy of [make, drop, click]) spy.mockRestore(); });
  return files;
}

async function downloaded(rows: Row[], seesNaver: boolean) {
  const files = catchFiles();
  const { shell } = await openOps({ seesNaver, data: { rows } });
  await press(shell, '[data-settlement-ops-page="2"]');
  await press(shell, BUTTON);
  expect(files).toHaveLength(1);
  const [file] = files;
  const bytes = new Uint8Array(await file!.blob.arrayBuffer());
  return { shell, name: file!.name, bytes, text: new TextDecoder().decode(bytes) };
}

it('CSV 는 기준일과 쪽을 이름에 적고, 엑셀에서 한글이 깨지지 않게 표식을 앞에 붙인다', async () => {
  const { shell, name, bytes, text } = await downloaded([row()], false);

  expect(name).toBe('정산수금_현재페이지_2026-03-17_p2.csv');
  expect(Array.from(bytes.slice(0, 3))).toEqual([0xEF, 0xBB, 0xBF]);
  expect(text).toBe(`${HEADERS}\r\n101,시험손님가,일반,2026-03-05,1200000,200000,Y,1000000,0,N,12,미발행,대기`);
  expect(textOf(shell, '[data-settlement-ops-notice-detail]')).toBe('현재 페이지 1건만 담겨 있습니다(조건 전체 120건 중).');
});

it('CSV 는 쉼표 · 따옴표 · 줄바꿈이 든 값을 한 칸으로 지키고, 모르는 값은 비워 둔다', async () => {
  const odd = row({
    customer_name: '시험"손님"', channel_label: '일반, 시험', cash_receipt_state: '미발행\n확인',
    shipping_price: null, deposit: 0, deposit_confirmed: false, overpaid: 5000, paid: true, elapsed_days: null, settlement_issued: true,
  });
  const { text } = await downloaded([odd], false);

  expect(text.split('\r\n')[1])
    .toBe('101,"시험""손님""","일반, 시험",2026-03-05,,0,N,1000000,5000,Y,,"미발행\n확인",청구완료');
});

it('네이버 정산을 볼 수 있는 사람의 CSV 에는 그 칸이 하나 더 있다', async () => {
  const rows = ['SETTLED', 'PENDING', 'UNMATCHED'].map((status) => row({ naver_settlement: { status } }));
  const { text } = await downloaded([...rows, row()], true);

  const [head, ...lines] = text.split('\r\n').map((line) => line.split(','));
  expect(head).toEqual([...HEADERS.split(','), '네이버 정산']);
  expect(lines.map((cells) => cells.slice(13))).toEqual([['정산완료'], ['정산대기'], ['미매칭'], ['']]);
});

it('목록이 비어 있으면 파일을 만들지 않고 까닭을 알린다', async () => {
  const files = catchFiles();
  const { shell } = await openOps({ data: { rows: [], total_count: 0, total_pages: 0 } });

  await press(shell, BUTTON);

  expect(files).toHaveLength(0);
  expect(textOf(shell, '[data-settlement-ops-notice-title]')).toBe('내보낼 행이 없습니다.');
});
