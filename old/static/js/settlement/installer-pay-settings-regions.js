/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면 '기사님별 지급 방식' 표의 기사님별 지역 운임표(설계서 §5.2.2).
 *
 * 기사님 줄 바로 아래에 [지역 운임표] 펼침 줄을 한 줄 더 둔다. 현장 주소에 지역 이름이 들어 있으면 거리 대신 그 지역 운임을 쓴다.
 * 금액 칸은 P.input('num') 이라 1000 단위 쉼표가 붙고, 저장 때는 쉼표를 빼고 정수로 모은다(P.parseWon).
 * 이 파일은 줄을 만들고(P.regionRow) 모으기만 한다(P.collectRegions) — 줄을 어디에 끼울지는 installer-pay-settings-extra.js 가 한다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var LEAD = '현장 주소에 이 지역 이름이 들어 있으면 거리 대신 이 운임을 씁니다. 표에 없는 곳은 \'확인 필요\'에서 직접 넣습니다.';
  var S = function () { return P.ipSet; };

  function line(x, worker) {
    var s = S(), tr = el('tr'); tr.setAttribute('data-ip-region-line', '1');
    return add(tr, s.td('', s.inp('text', x.region, 'data-ip-region', worker + ' 지역 이름', '지역 이름 (예: 대구)')),
      s.td('num', s.inp('num', x.amount, 'data-ip-region-amount', worker + ' 지역 운임', '원')),
      s.td('', s.btn('줄 빼기', 'data-ip-region-del', 'sm', true)));
  }

  /** 기사님 줄 아래에 끼울 지역 운임표 줄(`<tr data-ip-region-row>`). */
  P.regionRow = function (w) {
    var s = S(), list = w.freight_regions || [], worker = w.name;
    var t = s.table(['지역 이름', '#운임(원)', ''], 'data-ip-region-body');
    list.forEach(function (x) { t.body.appendChild(line(x, worker)); });
    var sum = el('summary', '', '지역 운임표' + (list.length ? ' · ' + list.length + '곳' : ''));
    var box = el('details', 's-ip-region'), more = s.btn('지역 더하기', 'data-ip-region-add', 'sm', true);
    box.open = list.length > 0;
    add(box, sum, el('p', 's-ip-set-muted', LEAD), t.table, s.acts(more));
    box.addEventListener('click', function (e) {
      if (e.target.closest('[data-ip-region-add]')) {
        var row = line({}, worker); t.body.appendChild(row); row.querySelector('[data-ip-region]').focus();
      } else if (e.target.closest('[data-ip-region-del]')) {
        e.target.closest('tr').remove();
      }
    });
    var tr = el('tr', 's-ip-region-tr'), cell = s.td('', box);
    tr.setAttribute('data-ip-region-row', '1'); cell.colSpan = 3;
    return add(tr, cell);
  };

  /** 기사님 줄(`tr`)의 지역 운임표 → `[{region, amount}]`. 빈 줄은 버리고, 반만 채운 줄은 안내를 단 Error. */
  P.collectRegions = function (tr) {
    var box = tr.nextElementSibling, out = [], worker = tr.getAttribute('data-ip-worker');
    if (!box || !box.hasAttribute('data-ip-region-row')) return out;
    Array.prototype.forEach.call(box.querySelectorAll('[data-ip-region-line]'), function (r) {
      var s = S(), region = s.val(r, 'data-ip-region'), text = s.val(r, 'data-ip-region-amount');
      if (!region && !text) return;
      if (!region) throw new Error("'" + worker + "' 기사님 지역 운임표에 지역 이름을 적어 주세요.");
      var amount = text ? s.money(text, "'" + worker + "' 기사님 '" + region + "' 운임") : null;
      if (amount === null) throw new Error("'" + worker + "' 기사님 '" + region + "' 운임 금액을 적어 주세요.");
      out.push({ region: region, amount: amount });
    });
    return out;
  };
})();
