/**
 * 승인 대기 카드 글을 사장님 말로 바꾸는 부품(2026-12-08 사장님 선택 ①·②) — FOMS_DS_INBOX_PLAIN.
 *
 * 서버가 정해진 꼴로 주는 글은 사전(DICT)으로, 자유 글은 결정 번호(D8) · 괄호 속 기록용 말 · 영어 키를 걷어 낸다.
 * 걷어 낸 원래 글은 카드 아래 접힌 '자세히(관리용)' 에 그대로 둔다(admin). 글은 textContent 로만 넣는다.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var el = dom ? dom.el : null;

  /** 정해진 꼴 → 쉬운 말(앞 일부가 맞으면 바꾼다). */
  var DICT = [
    [/이름표\s*·\s*결정 번호 채움/, '이름표와 결정 번호를 채웁니다'],
    [/새 용어 항목/, '새로 정리한 용어입니다'],
    [/기준 단계가 다르다/, '기준으로 삼는 단계가 서로 다릅니다'],
    [/정본 값(\([^()]*\))?을 글로 박았다/, '기준 값$1을 글에 그대로 적어 두었습니다'],
    [/새 규격 항목 하나를 정본으로 두고 가리킨다/, '새 규격 항목 한 곳에만 적고 나머지는 그곳을 가리키게 합니다'],
    [/정본으로 두고 가리킨다/, '한 곳에만 적고 나머지는 그곳을 가리키게 합니다'],
    [/글로 되풀이한다/, '글로 되풀이해 적고 있습니다']
  ];
  /** 영어 키 → 한글 이름(없으면 키를 감춘다). */
  var KEYS = { 'price-discretion': '가격 재량' };
  var NUM_FAIL = /숫자 출처 실패/;
  var NUM_FAIL_TEXT = '이 숫자가 어디서 왔는지 아직 못 찾았습니다 — 맞으면 승인, 틀리면 고쳐 주세요';

  function tidy(s) {
    return s.replace(/\s*[·,]\s*(?=[·,)]|$)/g, '').replace(/\(\s*\)/g, '').replace(/\s{2,}/g, ' ').replace(/^[\s·—-]+|[\s·—-]+$/g, '');
  }

  /** 자유 글에서 기록용 말을 걷어 낸 글. */
  function scrub(text) {
    var s = String(text || '');
    DICT.forEach(function (pair) { s = s.replace(pair[0], pair[1]); });
    s = s.replace(/\([^()]*(?:\bD\d+|결정 번호|새 \d+)[^()]*\)/g, '');   // (D84 ③) · (새 4) 같은 괄호
    s = s.replace(/\b[Dd]\d+\b\s*[③②①]?/g, '');                         // 남은 결정 번호
    s = s.replace(/[a-z]+(?:-[a-z]+)+/g, function (k) { return KEYS[k] || ''; });
    return tidy(s);
  }

  /** 걸린 자동 검사 한 줄 글. */
  function gateText(gate) {
    var raw = gate.label + ' ' + gate.text;
    return NUM_FAIL.test(raw) ? NUM_FAIL_TEXT : scrub(raw) || raw;
  }

  /** 제목 — 영어 키만 있으면 한글 이름을 먼저(없으면 그대로). */
  function titleOf(card) {
    var t = card.title || card.name || '';
    return /^[a-z0-9_-]+$/i.test(t) && KEYS[t] ? KEYS[t] : t;
  }

  /** 확인 글 — 값이 바뀌는 모양('설치 가능 요일'이 '월~토'로 바뀝니다). 글 칸 · 긴 값은 이름만. */
  function confirmText(label, shown, isLong, josa) {
    if (isLong) return label + ' 바뀜을 확인했습니다';
    return "'" + label + "'" + josa(label, 'i') + " '" + shown + "'" + josa(shown, 'ro') + ' 바뀝니다. 확인했습니다';
  }

  /** 접힌 '자세히(관리용)' — rows 는 문자열 목록. 없으면 null. */
  function admin(rows) {
    var lines = (rows || []).filter(Boolean);
    if (!lines.length || !el) return null;
    var box = el('details', { cls: 'fb-admin' });
    box.appendChild(el('summary', { cls: 'f-small f-muted', text: '자세히(관리용)' }));
    lines.forEach(function (t) { box.appendChild(el('p', { cls: 'f-small f-muted', text: t })); });
    return box;
  }

  var api = { scrub: scrub, gateText: gateText, titleOf: titleOf, confirmText: confirmText, admin: admin, KEYS: KEYS };
  window.FOMS_DS_INBOX_PLAIN = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
