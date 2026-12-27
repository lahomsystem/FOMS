/** 상세의 위쪽 카드. 손님 정보와 일정, 특이사항을 보여 준다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { formatScheduleDateTimeDisplay } from './core';
import type { Manager, OrderData } from './detail-types';
import { htmlAsWritten } from './html-as-written';

/** 담당자 이름들. 대표로 정한 사람이 맨 앞에 온다. 서버가 이름을 읽는 규칙과 같다. */
export function managerNames(manager: Manager | undefined): string[] {
  const saved = manager && typeof manager === 'object' ? manager : { name: manager };
  const written = String(saved.name || '').split(/[,/\n]/).map((s) => s.trim()).filter(Boolean);
  const [first] = written;
  if (first === undefined || written.length !== 1) return written;
  const { names } = saved as { names?: unknown };
  if (!Array.isArray(names) || !names.includes(first)) return written;
  return [first, ...(names as string[]).filter((name) => name !== first)];
}

/** 한 줄로 적힌 주소를 먼저 쓰고, 없으면 큰 주소와 상세 주소를 잇는다. */
function addressOf(site: OrderData['site']): string {
  const main = site?.address_main || '';
  const rest = site?.address_detail || '';
  const joined = main && rest ? `${main} ${rest}`.trim() : main;
  return site?.address_full || joined || rest || '-';
}

const line = (label: string, value: string): Html =>
  html`<div class="mb-3"><strong class="erp-detail-label">${label}:</strong> <span class="erp-detail-value">${value}</span></div>`;

/** 휴대폰에서는 접힌 줄에 이미 보이는 내용이라 그리지 않는다. */
function basicInfoHtml(sd: OrderData): Html {
  const { customer, orderer } = sd.parties || {};
  return htmlAsWritten`
            <div class="col-md-6">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold"><i class="fas fa-info-circle text-primary"></i> 기본 정보</h5>
                  <div class="erp-detail-text">
                    ${line('고객명', customer?.name || '-')}
                    ${line('발주사', orderer?.name || '-')}
                    ${line('연락처', customer?.phone || '-')}
                    ${line('주소', addressOf(sd.site))}
                  </div>
                </div>
              </div>
            </div>`;
}

function notesHtml(notes: OrderData['notes']): Html {
  const written: [string, string | null | undefined][] = [
    ['연락특이', notes?.phone_note],
    ['주소특이', notes?.address_note],
    ['실측특이', notes?.measurement_note],
  ];
  return html`${written.map(([label, note]) => {
    const text = (note || '').trim();
    return text ? line(label, text) : NOTHING;
  })}`;
}

function daysHtml(schedule: OrderData['schedule']): Html {
  const { measurement, construction } = schedule || {};
  return htmlAsWritten`${line('실측일', formatScheduleDateTimeDisplay(measurement?.date || '', measurement?.time || ''))}
                    ${line('시공일', formatScheduleDateTimeDisplay(construction?.date || '', construction?.time || ''))}`;
}

const scheduleHtml = (sd: OrderData, isMobile: boolean): Html => htmlAsWritten`
            <div class="${isMobile ? 'col-12' : 'col-md-6'}">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold"><i class="fas fa-calendar text-primary"></i> 일정 및 특이사항</h5>
                  <div class="erp-detail-text">
                    ${isMobile ? '' : daysHtml(sd.schedule)}
                    ${notesHtml(sd.notes)}
                  </div>
                </div>
              </div>
            </div>`;

export function infoCardsHtml(sd: OrderData): Html {
  const isMobile = window.innerWidth <= 992;
  return htmlAsWritten`${isMobile ? '' : basicInfoHtml(sd)}
            ${scheduleHtml(sd, isMobile)}`;
}
