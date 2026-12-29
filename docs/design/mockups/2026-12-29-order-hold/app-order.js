/* 주문 화면의 보류 자리. app-v3.js 의 그리기(draw)와 준비(setup)를 이 함수들로 바꿔 끼우고, 창과 규칙은 v3 것을 그대로 쓴다. */
function drawOrder() {
  var o = S[0], stage = $('#erp-workflow-stage'), slot = $('.hd-slot'), text = $('.hd-now');
  [].forEach.call(stage.options, function (x) { x.selected = x.textContent.trim() === o.st; });
  slot.innerHTML = act(o);
  $('.hd-mark').innerHTML = tag(o);
  text.innerHTML = o.h ? holdText(o, true) : '';
  text.hidden = !o.h;
}
function setupOrder() {
  var head = $(PC ? '#erp-order .card-header' : '#erp-mobile-sec-customer > .erp-form-section__title'), stage = $('#erp-workflow-stage'), right;
  var mark = document.createElement('span'), slot = document.createElement('span'), now = document.createElement('div');
  mark.className = 'hd-mark'; slot.className = 'hd-slot'; now.className = 'hd-now'; now.setAttribute('role', 'status');
  if (PC) {
    right = head.lastElementChild; head.classList.add('hd-head'); head.firstElementChild.append(mark);
    head.insertBefore(now, right); right.prepend(slot);
  } else { head.classList.add('hd-head'); head.append(mark, slot); head.after(now); }
  stage.onchange = function () {
    var o = S[0], to = this.selectedOptions[0].textContent.trim();
    if (o.h && to === NEXT[o.st]) { draw(); return open('next', o.id); }
    if (to === NEXT[o.st]) { o.st = to; draw(); return toast('‘' + to + '’ 단계로 넘겼습니다.'); }
    draw(); toast('시안에서는 바로 다음 단계로만 넘깁니다.');
  };
}
function sceneOrder(v) {
  back = null; close(); $('.hd-toast').hidden = true;
  S = fresh().filter(function (o) { return o.id === 9087; }); var o = S[0], h = o.h;
  delete o.h; delete o.al;
  if (v !== 'list' && v !== 'hold') o.h = h;
  if (o.h && v !== 'part') { delete o.h.items; o.h.memo = '몸통 자재'; }
  draw(); window.scrollTo(0, 0);
  if (v === 'hold') { open('hold', o.id); choose('자재가 안 들어옴'); }
  if (v === 'next') open('next', o.id);
  if (v === 'free') open('free', o.id);
}
