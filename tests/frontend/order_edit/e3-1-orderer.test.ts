/** 발주사 · 지방주문 · 단계 칸이 옛 스크립트와 똑같이 도는지 견준다. */
import './company-words';
import { beforeEach, expect, it } from 'vitest';
import { asked, same, PAY, ORDERER, STAGE, reset } from './old-shared';

beforeEach(reset);

it('발주사 칸을 읽고 직접 입력 칸으로 바꾼다', async () => {
  const screens = [ORDERER('라홈', { typed: '적은 곳' }), ORDERER('라홈', { direct: true, typed: ' 적은 곳 ' }), '<input id="erp-orderer" value=" 혼자 ">', '<input id="erp-orderer">', ''];
  const read: unknown[] = [];
  for (const html of screens) {
    read.push((await same(html, (api) => api.getOrdererValue())).result);
    await same(html, (api) => api.toggleOrdererUI());
    await same(html.replace('id="erp-orderer"', 'id="erp-orderer" class="d-none"'), (api) => api.toggleOrdererUI());
  }
  expect(read).toEqual(['라홈', '적은 곳', '혼자', '', '']);
});

it('단가를 다시 셈하게 한다', async () => {
  for (const calc of [undefined, {}, { refreshForOrderer: (root: unknown) => { asked.push(root === document); } }]) {
    await same('', (api, page) => { page.ErpSpecCalc = calc; api.erpRefreshSpecCalcForOrderer(); });
  }
  expect(asked).toEqual([true]);
});

const REGION = ({ checked = true, locked = false, kind = '협력사 시공' } = {}) => `
  <input type="checkbox" id="erp-regional-order" ${checked ? 'checked' : ''} ${locked ? 'disabled' : ''}>
  <div id="erp-regional-construction-type-field" class="${checked ? 'd-none' : ''}"></div>
  <select id="erp-regional-construction-type"><option value=""></option><option ${kind === '협력사 시공' ? 'selected' : ''}>협력사 시공</option><option ${kind === '직접 시공' ? 'selected' : ''}>직접 시공</option></select>
  <div id="erp-partner-load-date-field" class="${kind === '협력사 시공' ? 'd-none' : ''}"></div><input id="erp-partner-load-date" value=" 2026-01-31 ">`;

it('지방주문 칸과 상차일 칸을 맞춘다', async () => {
  const loadDates: unknown[] = [];
  for (const html of [REGION(), REGION({ kind: '직접 시공' }), REGION({ checked: false }), REGION({ locked: true }), '']) {
    loadDates.push((await same(html, (api) => api.erpGetPartnerLoadDate())).result);
    await same(html, (api) => api.erpGetRegionalConstructionType());
    await same(html, (api) => api.erpSyncPartnerLoadDateVisibility());
    await same(html, (api) => api.erpSyncRegionalConstructionTypeVisibility());
    await same(html, (api) => api.erpSyncRegionalConstructionTypeVisibility({ clear: false }));
  }
  expect(loadDates).toEqual(['2026-01-31', null, null, '2026-01-31', null]);
});

it('발주사가 바뀌면 단계를 실측으로 올린다', async () => {
  const stages: unknown[] = [];
  for (const orderer of ['라홈', '다른곳']) {
    for (const stage of ['', 'RECEIVED', '주문접수', 'DRAWING']) {
      const html = `${ORDERER(orderer)}${STAGE('RECEIVED')}${PAY('deposit')}<input id="erp-deposit-amount" value="70000">`;
      stages.push((await same(html, (api, page) => {
        page.__erpLastStructuredData = { workflow: { stage } };
        api.syncWorkflowStageByOrderer();
        return document.querySelector<HTMLSelectElement>('#erp-workflow-stage')?.value;
      })).result);
    }
  }
  expect(stages).toEqual(['RECEIVED', 'RECEIVED', 'RECEIVED', 'RECEIVED', 'MEASURE', 'MEASURE', 'MEASURE', 'RECEIVED']);
  await same(`${ORDERER('다른곳')}${STAGE('RECEIVED')}`, (api, page) => {
    page.__erpLastStructuredData = { workflow: { stage: 'DRAWING' }, meta: { draft: true } };
    api.syncWorkflowStageByOrderer();
  });
  await same(`${ORDERER('다른곳')}${STAGE('RECEIVED', ['RECEIVED'])}`, (api) => api.syncWorkflowStageByOrderer());
});

it('AS 가 진행 중이면 단계 칸에 표시를 끼운다', async () => {
  const active = (label: string) => `data-erp-as-active="1" data-erp-as-label="${label}"`;
  const screens = [STAGE('MEASURE'), STAGE('MEASURE', undefined, active('처리')), STAGE('DRAWING', undefined, active('완료')), STAGE('', undefined, active('')), ''];
  for (const html of screens) {
    await same(html, (api) => { api.erpApplyAsStageDisplay(); });
    await same(html, (api) => { api.erpApplyAsStageDisplay(true); api.erpApplyAsStageDisplay(true); });
    await same(html, (api) => { api.erpApplyAsStageDisplay(true); api.erpApplyAsStageDisplay(false); });
  }
  const { html } = await same(screens[1] ?? '', (api) => { api.erpApplyAsStageDisplay(); });
  expect(html).toContain('title="AS 처리 중 · 본공정: MEASURE"');
});

it('AS 를 접수하면 단계 칸과 배지에 바로 적는다', async () => {
  for (const status of ['AS_RECEIVED', 'AS', 'AS_COMPLETED', '', undefined]) {
    for (const html of [`${STAGE('MEASURE')}<span data-erp-as-status="AS_COMPLETED" class="badge">AS: 완료</span>`, '<span class="erp-mobile-stage-row__as"></span>', '']) {
      await same(html, (api) => api.erpShowRegisteredAsStatus(document.getElementById('erp-workflow-stage'), status));
    }
  }
});

it('실측일을 넣고 빼면 단계를 한 칸 옮긴다', async () => {
  for (const orderer of ['라홈', '다른곳', '']) {
    for (const stage of ['', 'RECEIVED', 'MEASURE', 'DRAWING']) {
      for (const date of ['2026-01-31', '']) {
        await same(`${ORDERER(orderer)}${STAGE(stage)}<input id="erp-measurement-date" value="${date}">`, (api, page) => {
          const noted: unknown[] = [];
          page.FOMS_STAGE_OVERRIDE = { noteCurrentStage: (now: string) => { noted.push(now); } };
          api.syncWorkflowStageByMeasurementDate();
          return [noted, document.querySelector<HTMLSelectElement>('#erp-workflow-stage')?.value];
        });
      }
    }
  }
  const { result } = await same(`${ORDERER('라홈')}${STAGE('RECEIVED')}<input id="erp-measurement-date" value="2026-01-31">`, (api) => {
    api.syncWorkflowStageByMeasurementDate();
    return document.querySelector<HTMLSelectElement>('#erp-workflow-stage')?.value;
  });
  expect(result).toBe('MEASURE');
  await same('', (api) => api.syncWorkflowStageByMeasurementDate());
});

it('여러 줄 칸의 높이를 글에 맞춘다', async () => {
  const { result } = await same('<textarea id="t" style="height: 5px"></textarea>', (api) => {
    const area = document.querySelector<HTMLTextAreaElement>('#t');
    if (area) Object.defineProperty(area, 'scrollHeight', { value: 77 });
    api.adjustTextareaHeight(area);
    api.adjustTextareaHeight(null);
    return area?.style.height;
  });
  expect(result).toBe('77px');
});
