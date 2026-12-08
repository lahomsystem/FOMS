/**
 * 항목 카드의 제안 단추(HAUD master brain 설계서 7.5 화면 3 → 4 · 7.7 이름 있는 액션 · 속성 틀) — templates/brain/item.html.
 *
 * - 단추는 액션 이름을 단다(data-brain-propose-open="propose_edit" | "propose_retire" | "propose_delete").
 * - '고칠 말 제안': 이름 · 글 · 유효 기간 · 그 유형 속성 틀 칸(data-brain-field · data-datatype — 서버가 틀에서 그림)을 지금 값
 *   (data-current JSON → safeJsonParse)으로 채우고, 바꾼 칸만 자료형 값으로
 *   POST /api/brain/proposals {action: 'propose_edit', key, base_version, after, reason, direct: true} 로 보낸다(직원 · AI 는 제안함으로 — 사장님은
 *   서버가 같은 승인 함수로 바로 반영하고 '저장했습니다'를 돌려준다. 글 관문에 걸리면 저장하지 않고 경고를 돌려주니, 화면이 그것을 보이고
 *   [그래도 저장]으로 같은 고침을 ack: true 와 함께 다시 보낸다). 단추 글은 글 고침만 [저장], 나머지는 [승인 요청].
 * - '은퇴 제안' · '지우기 제안': 까닭만 받아 {action: 'propose_retire' | 'propose_delete'}.
 * - 이력의 되돌리기 단추: 옛 값을 새 제안으로 {action: 'item_rollback', to_version}.
 * 쓰기는 brain-dom.js postJson 한 곳(try/catch + data.success, CSRF 는 공용 부트스트랩). 글은 textContent · value 로만.
 * 꼴 오류의 문제 글은 칸 이름표(data-display) · 해요체로 바꿔 붙인다(brain-view.js problemLine).
 */
(function () {
  'use strict';

  if (window.__FOMS_BRAIN_ITEM_ACTIONS_BOUND) return;
  var root = document.querySelector('[data-brain-card]');
  var dom = window.FOMS_BRAIN_DOM;
  var review = window.FOMS_BRAIN_REVIEW;
  var view = window.FOMS_BRAIN_VIEW;
  if (!root || !dom || !review || !view) return;
  window.__FOMS_BRAIN_ITEM_ACTIONS_BOUND = true;

  var key = root.getAttribute('data-brain-key');
  var version = Number(root.getAttribute('data-brain-version'));
  var current = dom.safeJsonParse(root.getAttribute('data-current'), {});
  var display = dom.safeJsonParse(root.getAttribute('data-display'), {});
  var url = root.getAttribute('data-proposals-url');
  var inboxPage = root.getAttribute('data-inbox-page');
  var rollbackAction = root.getAttribute('data-rollback-action') || 'item_rollback';
  var form = root.querySelector('[data-brain-propose-form]');
  var fields = root.querySelector('[data-brain-propose-fields]');
  var title = root.querySelector('[data-brain-propose-title]');
  var status = root.querySelector('[data-brain-propose-status]');
  var rollbackStatus = root.querySelector('[data-brain-rollback-status]');
  var TITLES = { propose_edit: '바꿀 항목만 수정해 주세요.',
                 propose_retire: '승인되면 AI가 이 지식을 더 이상 쓰지 않습니다.',
                 propose_delete: '승인되면 AI와 직원 모두 이 지식을 더 이상 쓸 수 없습니다. 연결도 해제되고, 변경 이력은 남습니다.' };
  var action = 'propose_edit';
  var ackFor = null;  // 경고를 보인 바로 그 고침(JSON) — 같은 고침으로 다시 누르면 [그래도 저장]으로 보낸다
  if (!form) return;

  /** 단추 글 — 글 고침은 사장님 [저장] · 그 밖(사용 중지 · 삭제)은 늘 [승인 요청]. 경고를 본 뒤엔 [그래도 저장]. */
  function setSubmitLabel() {
    var button = form.querySelector('[data-brain-propose-submit]');
    var saveLabel = button && button.getAttribute('data-save-label');
    if (!saveLabel) return;
    button.textContent = ackFor ? '그래도 저장' : (action === 'propose_edit' ? saveLabel : '승인 요청');
  }

  function showWarnings(data) {
    dom.clear(status);
    status.classList.remove('is-error');
    status.appendChild(document.createTextNode(data.message));
    status.appendChild(dom.el('ul', { children: (data.warnings || []).map(function (line) {
      return dom.el('li', { text: line });
    }) }));
  }

  function inputs() {
    return Array.prototype.slice.call(form.querySelectorAll('[data-brain-field]'));
  }

  function shown(value) {
    if (value === null || value === undefined) return '';
    return Array.isArray(value) ? value.join(', ') : String(value);
  }

  function fill() {
    inputs().forEach(function (box) { box.value = shown(current[box.getAttribute('data-brain-field')]); });
    form.querySelector('[name="reason"]').value = '';
  }

  function open(name) {
    action = name;
    ackFor = null;
    setSubmitLabel();
    fill();
    fields.hidden = name !== 'propose_edit';
    title.textContent = TITLES[name] || '';
    form.hidden = false;
    dom.setStatus(status, '');
    form.querySelector(name === 'propose_edit' ? '[data-brain-field="text"]' : '[name="reason"]').focus();
  }

  /** 칸 글 → 자료형 값 모음(이름 · 글은 글 그대로). */
  function typedValues() {
    var values = {};
    inputs().forEach(function (box) {
      var name = box.getAttribute('data-brain-field');
      var datatype = box.getAttribute('data-datatype') || 'text';
      values[name] = name === 'text' || name === 'name' ? box.value : review.fieldValue(datatype, box.value);
    });
    return values;
  }

  function done(res, box) {
    if (!res.ok) {  // 문제 글은 칸 이름표 · 해요체로(서버 글은 '칸 자리: 까닭' 그대로 — brain-view.js problemText)
      dom.setStatus(box, view.problemLine(res.error, res.data && res.data.problems, display), 'error');
      return false;
    }
    dom.clear(box);
    if (res.data.applied) {  // 사장님 저장 — 바로 반영됐으니 새 글을 보이게 다시 연다
      box.appendChild(document.createTextNode(res.data.message));
      if (typeof setTimeout === 'function') setTimeout(function () { window.location.reload(); }, 600);
      else window.location.reload();
      return true;
    }
    box.appendChild(document.createTextNode(res.data.message + ' '));
    box.appendChild(dom.el('a', { text: '승인 대기에서 보기', attrs: { href: inboxPage } }));
    return true;
  }

  async function submit(event) {
    event.preventDefault();
    var body = { action: action, key: key, base_version: version,
                 reason: form.querySelector('[name="reason"]').value.trim() };
    if (!body.reason) {
      dom.setStatus(status, '사유를 적어 주세요.', 'error');
      return;
    }
    if (action === 'propose_edit') {
      var base = {};
      Object.keys(current).forEach(function (name) {
        base[name] = current[name] === undefined || current[name] === '' ? null : current[name];
      });
      body.after = review.changedAfter(base, typedValues());
      if (!body.after) {
        dom.setStatus(status, '바뀐 항목이 없습니다.', 'error');
        return;
      }
    }
    if (action === 'propose_edit') {
      body.direct = true;  // 사장님(ADMIN)이면 서버가 바로 반영 — 그 밖은 그대로 승인 대기
      if (ackFor !== null && ackFor === JSON.stringify(body.after)) body.ack = true;
    }
    var submitButton = form.querySelector('[data-brain-propose-submit]');
    submitButton.disabled = true;
    dom.setStatus(status, '보내는 중…');
    var res = await dom.postJson(url, body);
    submitButton.disabled = false;
    if (res.ok && res.data && res.data.ask) {  // 글 관문에 걸림 — 아직 저장 안 됨. 경고를 보이고 같은 고침으로 한 번 더 누르게
      ackFor = JSON.stringify(body.after);
      showWarnings(res.data);
      setSubmitLabel();
      return;
    }
    if (done(res, status)) form.hidden = true;
  }

  async function rollbackTo(button) {
    var target = Number(button.getAttribute('data-brain-rollback-to'));
    button.disabled = true;
    dom.setStatus(rollbackStatus, '보내는 중…');
    var res = await dom.postJson(url, { action: rollbackAction, key: key, to_version: target,
                                        reason: '버전 ' + target + ' 값으로 되돌리기' });
    button.disabled = false;
    done(res, rollbackStatus);
  }

  root.addEventListener('click', function (event) {
    var opener = event.target.closest('[data-brain-propose-open]');
    if (opener && root.contains(opener)) {
      open(opener.getAttribute('data-brain-propose-open'));
      return;
    }
    if (event.target.closest('[data-brain-propose-cancel]')) {
      form.hidden = true;
      return;
    }
    var back = event.target.closest('[data-brain-rollback-to]');
    if (back && root.contains(back)) rollbackTo(back);
  });
  form.addEventListener('submit', submit);
  if (window.location.hash === '#brain-card-propose') open('propose_edit');
})();
