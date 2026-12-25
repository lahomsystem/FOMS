/** 명세서 한 장을 여는 시험 도우미. */

import template from '../../../templates/partner_bills/statement_edit.html?raw';
import type { Statement } from '../../../frontend/partner_bills/statement/types';
import { need } from '../support/screen';
import { json } from '../support/server';
import type { Server } from '../support/server';
import { API, line, mount, open, statement } from './bills-screen';

export const ONE = `${API}/7`;
export const SAVE = `POST ${ONE}/save`;
export const STATUS = '[data-pse-status]';

export async function openStatement(stmt: Statement = statement(), prepare: (server: Server) => void = () => undefined) {
  const root = mount(template, '[data-pse-root]', { 'data-api': API, 'data-id': '7', 'data-list': '/list', 'data-print': '/print' });
  const server = await open(() => import('../../../frontend/partner_bills/statement/main'), (s) => {
    s.on(`GET ${ONE}`, () => json({ success: true, data: stmt }));
    prepare(s);
  });
  return { root, server, field: (label: string) => need<HTMLInputElement>(root, `[aria-label="${label}"]`),
    width: (name: string) => need<HTMLInputElement>(root, `[data-pse-w="${name}"]`) };
}

export const answer = (stmt: Statement) => () => json({ success: true, data: stmt });
/** 가로에서 폭을 뺀 답. */
export const cut = (minus: number, reason: string, version: number): Statement =>
  statement({ version, groups: [{ ...statement().groups[0]!, lines: [line({ width_minus: minus, width_reason: reason })] }] });
