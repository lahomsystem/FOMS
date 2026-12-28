/** 받은 집계를 요약 · 분석 탭에 그린다. */

import { renderAnalytics } from './analytics';
import { renderAging, renderRangeLine, renderSettlementStatus, renderStages } from './cards';
import { renderSummaryChannels } from './channels';
import { renderSummaryKpis } from './kpi';
import type { Screen } from './model';
import { renderTrend, renderUnknownCompletion, SUMMARY_TREND } from './trend';

export function renderAll(screen: Screen): void {
  renderRangeLine(screen);
  renderSummaryKpis(screen);
  renderTrend(screen, SUMMARY_TREND);
  renderUnknownCompletion(screen, SUMMARY_TREND);
  renderAging(screen);
  renderSettlementStatus(screen);
  renderStages(screen);
  renderSummaryChannels(screen);
  renderAnalytics(screen);
}
