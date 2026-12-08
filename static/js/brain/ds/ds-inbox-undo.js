/**
 * 새 승인 대기 화면 — 방금 정한 것 되돌리기(사장님 2026-11-20 "잘못 선택했는데 고치려면?" · 상담 원장 D275).
 *
 * 거절 칩 · ③ 질문 답(회사 지식이 맞아요 · 바깥 글이 맞아요 · 둘 다 맞아요)을 누른 바로 뒤, 알림 줄 아래 한 줄
 * [data-ds-inbox-undo] 에 '방금 정한 것 「제목」 [되돌리기]' 를 보인다. 누르면 POST /api/brain/proposals/<번호>/reopen
 * {undo_edit} — 서버가 내가 하루 안에 거절한 제안만 다시 열고, 그 답으로 넣은 지식 고침(undo_edit)은 앞 글로 되돌린다.
 * 합치기 카드 승인 바로 뒤에는 같은 줄의 단추가 [합치기 되돌리기]가 되고 POST …/<번호>/merge-undo 를 부른다(설계 글 2026-11-29 6절).
 * 묶음 · 결정 기록 카드 승인 바로 뒤에는 [되돌리기]가 POST …/<번호>/bundle-undo 를 부른다(cq-ruler 3단계 5).
 * 묶음 승인 바로 뒤에는 [묶음 되돌리기]가 POST …/proposals/group/undo {group} 을 부른다 — 서버가 그 묶음으로 승인한 줄만 빼고 다시 연다.
 * 새로 고쳐도 남게 이 탭에만 기억한다(sessionStorage · 30분 — 저장이 막히면 이 화면에서만). 다음 결정이 오면 그 결정으로
 * 바뀐다(되돌릴 수 있는 것은 마지막 하나).
 * FOMS_DS_INBOX_UNDO = { offer({id, edit, title, merge, bundle, group}), clear() }. 글은 textContent 만 · 요청은 brain-dom.js 한 곳 · 듣개는 한 번만.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var kit = window.FOMS_DS_INBOX_KIT;
  var c = dom && kit ? kit.ctx() : null;
  if (!c || window.__FOMS_DS_INBOX_UNDO_BOUND) return;
  var line = c.root.querySelector('[data-ds-inbox-undo]');
  var button = line && line.querySelector('[data-ds-inbox-undo-do]');
  if (!button) return;
  window.__FOMS_DS_INBOX_UNDO_BOUND = true;

  var KEEP_MS = 30 * 60 * 1000;
  var shell = c.root.closest('[data-ds-shell]') || document.body;
  var key = 'foms-ds-inbox-undo:' + (shell.getAttribute('data-ds-uid') || 'anon');
  var text = line.querySelector('[data-ds-inbox-undo-text]');
  var label = button.textContent;
  var last = null;

  function store(value) {
    try {
      if (value) window.sessionStorage.setItem(key, JSON.stringify(value));
      else window.sessionStorage.removeItem(key);
    } catch (e) {
      return;  // 저장 막힘 — 이 화면에서만 기억
    }
  }

  function read() {
    try {
      var value = JSON.parse(window.sessionStorage.getItem(key) || 'null');
      return value && Number(value.id) > 0 && Date.now() - Number(value.at) < KEEP_MS ? value : null;
    } catch (e) {
      return null;  // 저장 막힘 · 깨진 값 = 기억 없음
    }
  }

  function show() {
    line.hidden = !last;
    if (text) text.textContent = last ? '방금 처리한 항목' + (last.title ? " '" + last.title + "'" : '') : '';
    button.textContent = last && last.merge ? '합치기 되돌리기' : last && last.group ? '묶음 되돌리기' : label;
    button.disabled = false;
  }

  /** 방금 한 결정 하나를 되돌릴 수 있게 보인다 — id 는 닫힌 제안, edit 는 그 답으로 넣은 지식 고침, link 는 ⑥ 에서 다른 곳을
   *  고르며 같이 넣은 연결 제안(없으면 비움 — 카드 다듬기 2단계 4). */
  function offer(info) {
    if (!info || !(Number(info.id) > 0)) return;
    last = { id: Number(info.id), edit: Number(info.edit) > 0 ? Number(info.edit) : null,
             link: Number(info.link) > 0 ? Number(info.link) : null,
             title: String(info.title || '').slice(0, 60), merge: !!info.merge, bundle: !!info.bundle,
             group: String(info.group || '').slice(0, 64), at: Date.now() };
    store(last);
    show();
  }

  function clear() {
    last = null;
    store(null);
    show();
  }

  async function undo() {
    if (!last || button.disabled) return;
    var status = c.root.querySelector('[data-ds-inbox-status]');
    button.disabled = true;
    dom.setStatus(status, '되돌리는 중…');
    var path = last.merge ? '/merge-undo' : last.bundle ? '/bundle-undo' : '/reopen';  // 묶음 · 결정 기록 — 만든 항목 지우기
    var url = last.group ? c.urls.proposals + '/group/undo' : c.urls.proposals + '/' + last.id + path;  // 묶음 승인은 번호 없이 묶음 번호로
    var res = await dom.postJson(url, last.group ? { group: last.group }
                                 : last.edit ? { undo_edit: last.edit } : last.link ? { undo_link: last.link } : {});
    if (!res.ok) {
      var gone = res.status === 404 || (res.data && res.data.code === 'BRAIN_TARGET');  // 이미 되돌렸거나 되돌릴 수 없는 것
      if (gone) clear(); else button.disabled = false;
      dom.setStatus(status, res.error, 'error');
      return;
    }
    clear();
    var inbox = window.FOMS_DS_INBOX;
    if (inbox && inbox.reload) await inbox.reload();
    dom.setStatus(status, (res.data && res.data.message) || '되돌렸습니다. 다시 처리해 주세요.');
  }

  button.addEventListener('click', undo);
  last = read();
  show();
  window.FOMS_DS_INBOX_UNDO = { offer: offer, clear: clear };
})();
