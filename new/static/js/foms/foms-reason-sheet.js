/**
 * 공용 사유 입력 바텀시트 컨트롤러(C-D1·C-D2).
 *
 * window.prompt 를 쓰던 모바일 액션(수정 제작·제작 취소·시공 불가)이 전부 이 시트
 * 하나를 쓴다. 마크업은 templates/partials/shared/foms_reason_sheet.html 이고
 * 스타일은 static/css/components/foms-reason-sheet.css 다(인라인 style 금지).
 *
 * 공개 API:
 *   window.FomsReasonSheet.open({
 *     title,        // 시트 제목(문자열)
 *     actionLabel,  // 확인 버튼 글자(문자열, 기본 '확인')
 *     reasons,      // [{code, label}] 라디오 목록. null/빈 배열이면 사유 선택 없음
 *     detailLabel,  // 상세 textarea 라벨(문자열)
 *     detailPlaceholder, // 상세 textarea 자리 글(문자열, 없으면 틀의 기본 글)
 *     notice,       // 제목 아래 안내 상자 글(문자열, 선택). 줄바꿈 = 새 줄, **굵게** = 굵은 글. 없으면 상자를 숨긴다
 *     requireDetail,// true 면 상세가 비었을 때 닫지 않고 오류를 띄운다(기본 false)
 *     onSubmit(reason, detail)  // 확인 시 호출. reason 은 선택 없음이면 ''
 *   })
 *   window.FomsReasonSheet.close()
 *
 * document 위임 + window.__FOMS_REASON_SHEET_BOUND 싱글턴이라 셸 프래그먼트가
 * 재실행돼도 리스너가 누적되지 않는다.
 */
(function () {
  'use strict';

  if (window.__FOMS_REASON_SHEET_BOUND) {
    return;
  }
  window.__FOMS_REASON_SHEET_BOUND = true;

  var SHEET_SEL = '[data-foms-reason-sheet]';
  var state = {
    reasons: [],
    selected: '',
    requireDetail: false,
    onSubmit: null
  };

  function getSheet() {
    return document.querySelector(SHEET_SEL);
  }

  // 영어 보기(설계서 2026-12-03 §4-4): 생산 화면 영어 계정일 때만(표가 실린 화면) 글 조각을 바꾼다 — 다른 화면 · 한글은 받은 글 그대로
  function PT(s) { var L = window.FomsProdLang; return s && L && L.on && L.on() && L.text ? L.text(s) : s; }
  function setError(sheet, msg) {
    var el = sheet && sheet.querySelector('[data-foms-reason-error]');
    if (!el) {
      return;
    }
    if (msg) {
      el.textContent = PT(msg);
      el.hidden = false;
    } else {
      el.textContent = '';
      el.hidden = true;
    }
  }

  // 안내 상자: textContent 로만 채운다(**굵게** 와 줄바꿈만 해석, HTML 은 넣지 않는다).
  function setNotice(sheet, text) {
    var el = sheet.querySelector('[data-foms-reason-notice]');
    if (!el) {
      return;
    }
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
    var raw = typeof text === 'string' ? text : '';
    el.hidden = !raw;
    raw.split('\n').forEach(function (line, i) {
      if (i > 0) {
        el.appendChild(document.createElement('br'));
      }
      line.split('**').forEach(function (part, j) {
        if (!part) {
          return;
        }
        var node = j % 2 ? document.createElement('strong') : document.createElement('span');
        node.textContent = PT(part);
        el.appendChild(node);
      });
    });
  }

  function setText(sheet, selector, value) {
    var el = sheet.querySelector(selector);
    if (el && value) {
      el.textContent = PT(value);
    }
  }

  // 사유 라디오 목록을 다시 그린다(옵션이 없으면 칸 자체를 숨긴다).
  function renderReasons(sheet, reasons) {
    var box = sheet.querySelector('[data-foms-reason-list]');
    if (!box) {
      return;
    }
    var legend = box.querySelector('.foms-reason-sheet__legend');
    while (box.lastChild && box.lastChild !== legend) {
      box.removeChild(box.lastChild);
    }
    if (!reasons.length) {
      box.hidden = true;
      return;
    }
    box.hidden = false;
    reasons.forEach(function (item, idx) {
      var label = document.createElement('label');
      label.className = 'foms-reason-sheet__option';
      if (idx === 0) {
        label.classList.add('is-selected');
      }
      var input = document.createElement('input');
      input.type = 'radio';
      input.name = 'foms-reason-sheet-reason';
      input.value = item.code;
      input.setAttribute('data-foms-reason-option', item.code);
      if (idx === 0) {
        input.checked = true;
      }
      var span = document.createElement('span');
      span.textContent = PT(item.label);
      label.appendChild(input);
      label.appendChild(span);
      box.appendChild(label);
    });
  }

  function syncSelection(sheet) {
    var options = sheet.querySelectorAll('[data-foms-reason-option]');
    Array.prototype.forEach.call(options, function (input) {
      var label = input.parentNode;
      if (label && label.classList) {
        label.classList.toggle('is-selected', !!input.checked);
      }
      if (input.checked) {
        state.selected = input.value;
      }
    });
  }

  function close() {
    var sheet = getSheet();
    state.onSubmit = null;
    if (!sheet) {
      return;
    }
    sheet.hidden = true;
    sheet.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('foms-reason-sheet-open');
  }

  function open(opts) {
    var sheet = getSheet();
    if (!sheet) {
      return;
    }
    var options = opts || {};
    state.reasons = Array.isArray(options.reasons) ? options.reasons : [];
    state.selected = state.reasons.length ? state.reasons[0].code : '';
    // 기본값 false — 기존 호출부의 동작은 한 글자도 바뀌지 않는다.
    state.requireDetail = options.requireDetail === true;
    state.onSubmit = typeof options.onSubmit === 'function' ? options.onSubmit : null;

    setText(sheet, '[data-foms-reason-title]', options.title || '사유 입력');
    setText(sheet, '[data-foms-reason-detail-label]', options.detailLabel || '상세 사유 (선택)');
    setText(sheet, '[data-foms-reason-submit]', options.actionLabel === '보류' && PT('보류') !== '보류' ? '보류 걸기' : options.actionLabel || '확인'); // [보류] 단추 = 'Put on hold'(상태 글 'On hold' 아님)
    if (PT('닫기') !== '닫기') { // 영어 생산 화면 — 틀에 적힌 겉 글(사유 고르기 · 자리 글 · [취소] = Close)
      setText(sheet, '.foms-reason-sheet__legend', '사유 선택');
      setText(sheet, '[data-foms-reason-close].foms-btn', '닫기');
      var ph = sheet.querySelector('[data-foms-reason-detail]');
      if (ph && ph.getAttribute('placeholder')) { ph.setAttribute('placeholder', PT(ph.getAttribute('placeholder'))); }
    }
    renderReasons(sheet, state.reasons);
    setNotice(sheet, options.notice);

    var detail = sheet.querySelector('[data-foms-reason-detail]');
    if (detail) {
      detail.value = '';
      // 자리 글은 호출마다 되돌린다 — 틀의 기본 글을 처음 한 번 적어 두었다가 쓴다.
      if (detail.getAttribute('data-default-placeholder') === null) {
        detail.setAttribute('data-default-placeholder', detail.getAttribute('placeholder') || '');
      }
      detail.setAttribute('placeholder', options.detailPlaceholder || detail.getAttribute('data-default-placeholder'));
    }
    setError(sheet, '');

    sheet.hidden = false;
    sheet.setAttribute('aria-hidden', 'false');
    document.body.classList.add('foms-reason-sheet-open');
    var first = sheet.querySelector('[data-foms-reason-option]');
    if (first && first.focus) {
      try { first.focus(); } catch (_) { /* 포커스 실패는 무시 */ }
    }
  }

  function submit(sheet) {
    if (state.reasons.length && !state.selected) {
      setError(sheet, '사유를 먼저 선택하세요.');
      return;
    }
    var detailEl = sheet.querySelector('[data-foms-reason-detail]');
    var detail = detailEl ? (detailEl.value || '').trim() : '';
    // 사유가 반드시 필요한 호출(관리자 강제 진행)은 빈 제출로 닫히지 않는다 —
    // 닫아 버리면 호출부가 '취소' 와 '빈 사유' 를 구분하지 못한다.
    if (state.requireDetail && !detail) {
      setError(sheet, '사유를 입력하세요.');
      if (detailEl && detailEl.focus) {
        try { detailEl.focus(); } catch (_) { /* 포커스 실패는 무시 */ }
      }
      return;
    }
    var handler = state.onSubmit;
    var reason = state.reasons.length ? state.selected : '';
    close();
    if (handler) {
      handler(reason, detail);
    }
  }

  document.addEventListener('click', function (ev) {
    if (!ev.target || !ev.target.closest) {
      return;
    }
    if (ev.target.closest('[data-foms-reason-close]')) {
      ev.preventDefault();
      close();
      return;
    }
    var sheet = ev.target.closest(SHEET_SEL);
    if (!sheet) {
      return;
    }
    if (ev.target.closest('[data-foms-reason-submit]')) {
      ev.preventDefault();
      submit(sheet);
    }
  });

  document.addEventListener('change', function (ev) {
    var input = ev.target && ev.target.closest ? ev.target.closest('[data-foms-reason-option]') : null;
    if (!input) {
      return;
    }
    var sheet = input.closest(SHEET_SEL);
    if (sheet) {
      syncSelection(sheet);
      setError(sheet, '');
    }
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape') {
      return;
    }
    var sheet = getSheet();
    if (sheet && !sheet.hidden) {
      close();
    }
  });

  window.FomsReasonSheet = { open: open, close: close };
})();
