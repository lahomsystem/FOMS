/** 실무 탭 시험이 함께 쓰는 화면과 자료. 이름 · 금액 · 부서는 모두 지어낸 것이다. */

import { setUpOps } from '../../../frontend/settlement/ops/main';
import type { Row, RowsData } from '../../../frontend/settlement/ops/model';
import template from '../../../templates/settlement/ops.html?raw';
import { need, openShell, settled } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Sent, Server } from '../support/server';

export const LIST = 'GET /api/settlement/rows';
export const DEPARTMENT = { code: 'TEST_DEPT', label: '시험부서' };

export function row(values: Partial<Row> = {}): Row {
  return {
    order_id: 101, customer_name: '시험손님가', channel: 'GENERAL', channel_label: '일반',
    completion_date: '2026-03-05', shipping_price: 1200000, deposit: 200000, deposit_confirmed: true,
    balance: 1000000, overpaid: 0, paid: false, receivable: true, elapsed_days: 12,
    aging: 'lt30', aging_label: '30일 미만', cash_receipt_state: '미발행', settlement_issued: false,
    ...values,
  };
}

/** 진짜 서버처럼, 고른 조건과 쪽을 답에 그대로 되돌려 적는다. */
export function listReply(sent: Sent, data: Partial<RowsData> = {}) {
  const { period = 'all', settlement = 'all', channel = 'all', aging = '', page = '1' } = sent.query;
  return json({
    success: true,
    data: {
      filters: { period, settlement, channel, aging }, page: Number(page), per_page: 50,
      total_count: 120, total_pages: 3, as_of: '2026-03-17', rows: [row()], totals: {},
      aging_summary: [
        { code: 'lt30', label: '30일 미만', count: 2, amount: 300000 },
        { code: 'd30_59', label: '30~59일', count: 1, amount: 100000 },
      ],
      aging_options: [{ code: 'lt30', label: '30일 미만' }, { code: 'd30_59', label: '30~59일' }],
      ...data,
    },
  });
}

interface Options {
  data?: Partial<RowsData>;
  /** 네이버 정산을 볼 수 있는 사람의 화면인지. */
  seesNaver?: boolean;
  tab?: string;
  range?: string;
}

function addDepartment(shell: HTMLElement): void {
  const option = document.createElement('option');
  option.value = DEPARTMENT.code;
  option.textContent = DEPARTMENT.label;
  need(shell, '[data-settlement-ops-issue-department]').append(option);
}

/** 서버가 네이버 정산 권한이 없는 사람에게 내는 화면에는 그 칸의 머리와 표식이 없다. */
function dropNaverColumn(shell: HTMLElement): void {
  need(shell, '[data-foms-settlement-ops]').removeAttribute('data-settlement-ops-channel-col');
  const heads = Array.from(shell.querySelectorAll('[data-settlement-ops-gridwrap] th'));
  heads.find((head) => head.textContent === '네이버 정산')?.remove();
}

export async function openOps(options: Options = {}): Promise<{ shell: HTMLElement; server: Server }> {
  const { data, seesNaver = true, tab = 'ops', range } = options;
  const server = startServer();
  server.on(LIST, (sent) => listReply(sent, data));
  const shell = openShell(template, { tab, ...(range === undefined ? {} : { range }) });
  addDepartment(shell);
  if (!seesNaver) dropNaverColumn(shell);
  setUpOps(shell);
  await settled();
  return { shell, server };
}
