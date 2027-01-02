/**
 * 정산 대시보드 · 탭 "설치 시공비" — 확인 필요 '주소가 없어 지역 운임을 못 정함'(NO_REGION) 카드의 고치기 칸.
 *
 * 그날 운임을 직접 넣어 푸는 것이라 '운임 보류'(FREIGHT_HELD) 카드와 같은 [운임 직접 넣기]를 쓴다.
 * installer-pay-issues-fix.js 의 P.ipFixCell 을 감싸 종류 이름만 바꿔 넘긴다 — 그 파일 다음에 싣는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var fixCell = P.ipFixCell;
  if (typeof fixCell !== 'function') return;

  P.ipFixCell = function (ctx, kind, it, side, done) {
    var asHeld = kind && kind.code === 'NO_REGION' ? Object.assign({}, kind, { code: 'FREIGHT_HELD' }) : kind;
    return fixCell.call(this, ctx, asHeld, it, side, done);
  };
})();
