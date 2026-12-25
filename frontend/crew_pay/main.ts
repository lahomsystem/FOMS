/** 정산 화면의 설치 시공비 탭을 켠다. 이 스크립트는 화면이 열릴 때마다 처음부터 다시 돈다. */

import { stopWhenRemoved } from '../shell/screen';
import { startScreen } from '../shell/start';
import { readAddress } from './tab/address';
import { chartsPart } from './tab/charts/part';
import { listenToClosing } from './tab/closing/actions';
import { barPart } from './tab/closing/bar';
import { filtersPart } from './tab/filters/part';
import { issuesPart } from './tab/issues/part';
import { detailPart } from './tab/panel/part';
import { listenToTable, loadWhenActive } from './tab/screen';
import { settingsPart } from './tab/settings/part';
import { createTab } from './tab/state';
import { tablePart } from './tab/table/part';
import { totalsPart } from './tab/table/totals';

startScreen('[data-foms-settlement-installer-pay]', 'FomsSettleInstallerPay', (root) => {
  const tab = createTab(root);
  readAddress(tab);
  listenToTable(tab);
  listenToClosing(tab);
  tab.parts.table = tablePart(tab);
  tab.parts.totals = totalsPart(tab);
  tab.parts.charts = chartsPart(tab);
  tab.parts.settings = settingsPart(tab);
  tab.parts.filters = filtersPart(tab);
  tab.parts.closing = barPart(tab);
  tab.parts.issues = issuesPart(tab);
  tab.parts.detail = detailPart(tab);
  loadWhenActive(tab);
  stopWhenRemoved(root, tab.stops);
});
