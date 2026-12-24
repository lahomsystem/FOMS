/**
 * 온톨로지 · AI 직원 화면의 '쉬운 말 사전' — 개발 담당자가 쓰는 이름(표준 이름 · 도구 이름 · 칸 이름)을 사장님이 쓰는 말로 바꾼다.
 * 본문에는 쉬운 말만 쓰고, 원래 이름은 닫혀 있는 '자세히(관리용)' 칸에만 둔다(열어서 볼 수는 있다).
 * window.FOMS_DS_WORDS = {plain(이름), details(제목쓰기, [[이름, 원래 말]…]), PLAIN}. 글은 textContent 만.
 */
(function () {
  'use strict';

  var PLAIN = {
    // 지식 종류의 표준 이름
    'schema:Brand': '브랜드', 'schema:ProductGroup': '제품 묶음', 'schema:Product': '제품', 'schema:PropertyValue': '규격 값',
    'sh:NodeShape': '만드는 규칙', 'odrl:Policy': '정책', 'schema:PriceSpecification': '가격 기준', 'prov:Activity': '결정 기록',
    'skos:Concept': '용어', 'schema:Claim': '사실', 'schema:HowToStep': '업무 단계', 'schema:Question': '손님 질문',
    'schema:Answer': '답변', 'prov:Entity': '기록', 'schema:CreativeWork': '글', 'sosa:Observation': '관찰 기록',
    // 속성의 표준 이름
    'skos:definition': '뜻풀이', 'dcterms:modified': '마지막으로 고친 날', 'schema:validFrom': '쓰기 시작한 날',
    'schema:validThrough': '쓰는 마지막 날', 'prov:wasDerivedFrom': '근거', 'skos:prefLabel': '대표 이름', 'skos:altLabel': '다른 이름',
    'skos:hiddenLabel': '검색용 이름', 'skos:broader': '더 큰 묶음', 'qudt:unit': '단위', 'schema:value': '값',
    'schema:minValue': '가장 작은 값', 'schema:maxValue': '가장 큰 값', 'schema:areaServed': '가능한 지역',
    'schema:dayOfWeek': '가능한 요일', 'schema:hoursAvailable': '가능한 시간', 'dcterms:identifier': '번호',
    'dcterms:date': '날짜', 'sosa:resultTime': '일어난 때', 'schema:deliveryLeadTime': '준비 기간', 'schema:category': '분류',
    // 연결의 표준 이름
    'odrl:target': '적용 대상', 'foms:requires': '필요한 것', 'foms:excludes': '함께 쓸 수 없는 것',
    'prov:wasQuotedFrom': '값을 가져온 곳', 'prov:alternateOf': '같은 내용의 복사본', 'dcterms:replaces': '바꿔 쓰는 것',
    '^prov:wasDerivedFrom': '근거가 되는 것', 'foms:causedBy': '원인', 'foms:fixedBy': '해결 방법', 'dcterms:subject': '다루는 주제',
    'prov:wasGeneratedBy': '결정한 곳', '^schema:step': '이 단계가 속한 업무', 'prov:used': '쓰는 것',
    '^schema:acceptedAnswer': '이 질문의 답', 'prov:wasRevisionOf': '고치기 전 글', 'schema:isPartOf': '속한 곳',
    'schema:eligibleQuantity': '수량 기준',
    // AI 가 쓰는 도구
    'knowledge.search': '회사 지식 찾아보기', 'cs.thread.read': '상담 글 읽기', 'erp.order.find': '주문 · 방문 일정 찾기',
    'risk.check': '위험 문장 검사', 'actions.propose': '업무 제안 올리기', 'mask.apply': '개인정보 가리기',
    'erp.order.get': '주문 읽기', 'erp.visit.list': '방문 일정 읽기', 'erp.order.list': '주문 목록 보기',
    'drawing.digest': '도면 학습 요약 읽기'
  };

  /** 쉬운 말 — 사전에 없으면 '관리용 이름', 우리 회사 전용 이름(foms:)은 뜻이 없으니 '—'(원래 말은 자세히 칸에서 본다). */
  function plain(name) {
    var key = String(name === null || name === undefined ? '' : name);
    if (PLAIN[key]) return PLAIN[key];
    return /^\^?foms:/.test(key) ? '—' : '관리용 이름';
  }

  /** 닫혀 있는 '자세히(관리용)' 칸 — rows = [[이름, 원래 말]…]. 비면 null. 기본은 닫힘. */
  function details(rows) {
    var dom = window.FOMS_BRAIN_DOM;
    var list = (rows || []).filter(function (row) { return row && row[1]; });
    if (!dom || !list.length) return null;
    var el = dom.el;
    return el('details', { cls: 'fb-words-more', attrs: { 'data-ds-words-more': '' }, children: [
      el('summary', { cls: 'f-small', text: '자세히(관리용)' }),
      el('dl', { cls: 'f-kv f-small', children: list.reduce(function (all, row) {
        return all.concat([el('dt', { text: row[0] }), el('dd', { cls: 'f-mono', text: String(row[1]) })]);
      }, []) })] });
  }

  window.FOMS_DS_WORDS = { plain: plain, details: details, PLAIN: PLAIN };
  if (typeof module !== 'undefined' && module.exports) module.exports = window.FOMS_DS_WORDS;
})();
