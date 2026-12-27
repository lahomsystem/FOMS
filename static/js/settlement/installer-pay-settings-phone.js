/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면의 ⑥ 기사님 폰에 보일 범위(시안 ⑦ pc7 · installer-pay-dashboard.html 467~477).
 *
 * 칸 세 개 — 보일 범위(phone_level: off | daily | basic | all) · 사무실 전화번호(office_phone) · 돈 드리는 날(pay_day: 1~31 또는 비움).
 * 따로 저장하지 않는다: 이 칸 묶음의 [저장] 은 설정 화면의 저장(installer-pay-settings.js)을 그대로 부르고(data-ip-save),
 * 세 칸의 값은 collectSettingsForm 이 P.collectPhone 으로 가져가 설정 한 벌에 실어 보낸다.
 * 전화번호가 틀리면 서버가 400 과 한글 안내를 주고, 설정 화면이 그 글을 그대로 보인다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;
  var S = P.ipSet = P.ipSet || {};
  var RADIO_NAME = 'foms-settle-ip-phone-visibility';
  var DAY_ASK = '돈 드리는 날은 1일부터 31일까지 숫자로 적어 주세요.';

  // 시안 470~473 — no 가 true 인 줄은 그 범위에서 안 보이는 것(줄 그어 표시).
  // 처음 값은 '일 마감한 날만'이다(사장님 12-27). 옛 처음 값 hidden 도 서버가 daily 로 읽는다.
  var LEVELS = [
    { value: 'off', title: '안 보임', items: [
      ["기사님 폰에서 '내 시공비' 화면과 홈의 금액 칸이 사라집니다"], ['문의와 문의 답 알림도 멈춥니다'],
      ['이 정산 화면은 그대로입니다']] },
    { value: 'daily', title: '일 마감한 날만', items: [
      ['회계팀이 일 마감한 날의 한 일과 금액만 보입니다'], ['일 마감을 풀면 그날은 다시 사라집니다'],
      ['마감하지 않은 날', true], ['1자 단가 · 세금 줄 · 가불', true]] },
    { value: 'basic', title: '한 일 · 금액만', items: [
      ['날짜별로 한 일(제품 · 주문 번호 · 자수)'], ['줄마다 금액 · 이번 달 합계 · 받으실 돈'],
      ['1자 단가', true], ['같이 시공 나누기 전 자수(÷ 몇 명)', true], ['소득세 · 지방소득세 · 부가세 줄', true]] },
    { value: 'all', title: '전부', items: [
      ["'한 일 · 금액만'에 있는 것 모두"], ['1자 단가'], ['같이 시공 나누기 전 자수와 내 몫'], ['세금 줄(소득세 · 지방소득세 · 부가세)']] },
  ];

  function levelOption(lv, current) {
    var label = el('label', 's-ip-ph-opt' + (lv.value === current ? ' is-on' : '')), head = el('b', 's-ip-ph-opt-ttl');
    var radio = el('input');
    radio.type = 'radio'; radio.name = RADIO_NAME; radio.value = lv.value; radio.checked = lv.value === current;
    radio.setAttribute('data-ip-phone-vis', '1');
    var list = el('ul', 's-ip-ph-list');
    lv.items.forEach(function (it) { list.appendChild(el('li', it[1] ? 's-ip-ph-no' : '', it[0])); });
    return add(label, add(head, radio, el('span', '', lv.title)), list);
  }

  function fieldRow(labelText, inputId) {
    var row = el('div', 's-ip-ph-row'), lb = el('label', 's-ip-ph-fl', labelText);
    if (inputId) lb.htmlFor = inputId;
    return add(row, lb);
  }

  P.buildPhoneBox = function (settings) {
    var s = settings || {};
    var current = LEVELS.some(function (lv) { return lv.value === s.phone_level; }) ? s.phone_level : 'daily';
    var box = S.box('⑥ 기사님 폰에 보일 범위',
      "기사님이 폰 '내 시공비'에서 볼 수 있는 범위입니다. '한 일 · 금액만'과 '전부'는 마감 전에도 숫자가 보입니다. 모든 기사님에게 똑같이 적용됩니다.",
      's-ip-set-box--wide s-ip-ph');
    box.setAttribute('data-ip-phone-box', '1');

    var levels = el('div', 's-ip-ph-lvl');
    LEVELS.forEach(function (lv) { levels.appendChild(levelOption(lv, current)); });
    levels.addEventListener('change', function () {   // 고른 쪽 상자만 보라색 테두리
      levels.querySelectorAll('.s-ip-ph-opt').forEach(function (o) {
        o.classList.toggle('is-on', o.querySelector('input').checked);
      });
    });

    var phone = S.inp('text', s.office_phone || '', 'data-ip-phone', '사무실 전화번호');
    phone.id = 'foms-settle-ip-phone-office'; phone.inputMode = 'tel'; phone.classList.add('s-ip-ph-in');
    var day = S.inp('text', s.pay_day == null ? '' : s.pay_day, 'data-ip-payday', '돈 드리는 날(매달 몇 일)');
    day.id = 'foms-settle-ip-phone-payday'; day.inputMode = 'numeric'; day.classList.add('s-ip-ph-in', 's-ip-ph-in--day');

    var phoneRow = add(fieldRow('사무실 전화번호', phone.id), phone,
      el('span', 's-ip-ph-note', '비워 두면 기사님 폰에 [사무실에 전화하기] 단추가 안 보입니다.'));
    var dayRow = add(fieldRow('돈 드리는 날'), add(el('span', 's-ip-ph-day'), '매달 ', day, ' 일'),
      el('span', 's-ip-ph-note', "비워 두면 날짜 없이 '돈 드림'만 보입니다."));
    var foot = add(el('div', 's-ip-ph-foot'), S.btn('저장', 'data-ip-save', 'pri'),
      el('span', 's-ip-ph-note', '저장하면 기사님 폰에 바로 반영됩니다.'));
    return add(box, levels, phoneRow, dayRow, foot);
  };

  /** 세 칸의 값 → 설정에 실을 키 셋. 날짜가 틀리면 한글 안내를 단 Error. */
  P.collectPhone = function (body) {
    var box = body.querySelector('[data-ip-phone-box]');
    if (!box) return {};
    var pick = box.querySelector('input[type=radio]:checked'), dayText = S.val(box, 'data-ip-payday'), day = null;
    if (dayText !== '') {
      day = /^\d{1,2}$/.test(dayText) ? parseInt(dayText, 10) : NaN;
      if (!(day >= 1 && day <= 31)) throw new Error(DAY_ASK);
    }
    return { phone_level: pick ? pick.value : 'daily', office_phone: S.val(box, 'data-ip-phone'), pay_day: day };
  };

  P.settingsPhone = true;
})();
