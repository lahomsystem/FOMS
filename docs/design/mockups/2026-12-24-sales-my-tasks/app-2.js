  /* ── 그리기 ─────────────────────────────────────────────── */
  function draw() {
    if (PC) {
      var b0 = $('.dwrd-body'), y0 = b0 ? b0.scrollTop : 0;
      $('#nt-pc').innerHTML = pcHTML();
      if ($('.dwrd-body')) $('.dwrd-body').scrollTop = y0;
      return;
    }
    if (K === 'm1') {
      $('#nt-top').innerHTML = total() ? '<div class="foms-draft-resume nt-top"><button type="button" class="foms-draft-resume__bar" data-act="jump"><span class="foms-draft-resume__count">내 할 일 ' + total() + '건</span><span class="foms-draft-resume__hint' + (lates() ? ' is-late' : '') + '">' + (lates() ? '고객 컨펌 늦음 ' + lates() + '건 <i class="fas fa-chevron-down" aria-hidden="true"></i>' : '보기 <i class="fas fa-chevron-down" aria-hidden="true"></i>') + '</span></button></div>' : '';
      var pipe = $('.foms-tower__pipeline'), wasOpen = !!(pipe && pipe.open);
      $('#nt-root').innerHTML = '<section class="nt-box"><div class="foms-tower__head"><h2 class="foms-tower__head-title">✅ 내 할 일</h2></div>' + tabs() + '<div class="nt-list">' + listHTML() + '</div></section>' +
        pipeline(wasOpen, quick()) + QUEUE;
      return;
    }
    if (K === 'm2') {
      var fab = $('.nt-fab');
      fab.innerHTML = '✅ 내 할 일 <b' + (lates() ? ' class="is-late"' : '') + '>' + total() + '</b>';
      fab.hidden = S.sheet;
      if (pos && !S.sheet) pos = place(pos.x, pos.y);
      var host = $('#nt-sheet'), body = $('.foms-tower__sheet-body', host), y = body ? body.scrollTop : 0;
      host.innerHTML = !S.sheet ? '' : '<div class="foms-tower__sheet"><button type="button" class="foms-tower__sheet-backdrop" data-act="sheet" aria-label="닫기"></button><section class="foms-tower__sheet-panel" role="dialog" aria-modal="true" aria-label="내 할 일">' +
        '<div class="foms-tower__sheet-head"><span class="foms-tower__sheet-handle"></span><div class="foms-tower__sheet-bar"><span class="foms-tower__sheet-icon" aria-hidden="true"></span><div class="foms-tower__sheet-titlebox"><h2 class="foms-tower__sheet-title">내 할 일</h2></div><button type="button" class="foms-tower__sheet-icon" data-act="sheet" aria-label="닫기"><i class="fas fa-times" aria-hidden="true"></i></button></div>' + tabs() + '</div>' +
        '<div class="foms-tower__sheet-body nt-list">' + listHTML() + '</div></section></div>';
      body = $('.foms-tower__sheet-body', host);
      if (body) body.scrollTop = y;
    }
  }

  /* ── 창 · 알림 ──────────────────────────────────────────── */
  var toastT;
  function toast(t) {
    var el = $('#nt-toast');
    el.textContent = t; el.hidden = false;
    clearTimeout(toastT);
    toastT = setTimeout(function () { el.hidden = true; }, 3600);
  }
  var back;
  function modal(html, cls, id) {
    closeModal(); $('#nt-toast').hidden = true;
    back = document.activeElement;
    var w = document.createElement('div');
    w.id = 'nt-modal';
    w.innerHTML = '<div class="modal-backdrop fade show"></div><div class="modal fade show"' + (id ? ' id="' + id + '"' : '') + ' style="display:block" role="dialog" aria-modal="true"><div class="modal-dialog modal-dialog-centered ' + (cls || '') + '"><div class="modal-content">' + html + '</div></div></div>';
    document.body.appendChild(w);
    var f = $('.modal [data-first]', w) || $('.modal .btn-close', w) || $('.modal button', w);
    if (f) f.focus({ preventScroll: true });
    return w;
  }
  function closeModal() { var m = $('#nt-modal'); if (m) m.remove(); if (back && back.isConnected) back.focus({ preventScroll: true }); back = null; }
  function head(t) { return '<div class="modal-header"><h5 class="modal-title">' + t + '</h5><button type="button" class="btn-close" data-act="close" aria-label="닫기"></button></div>'; }
  function thumb(img) { return '<img class="img-thumbnail" height="64" src="' + IMG[img] + '" alt="">'; }
  function radio(name, id, text, on, tone) { return '<input type="radio" class="btn-check" name="' + name + '" id="' + id + '"' + (on ? ' checked' : '') + '><label class="btn btn-outline-' + tone + ' btn-sm" for="' + id + '">' + text + '</label>'; }

  function askAs(key) {
    modal('<div class="modal-body nt-ask">이 AS 도면을 확인했어요. 도면팀에 알려요.</div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-primary" data-first data-act="do-as-ok" data-for="' + key + '">확인</button></div>', 'modal-sm');
  }
  function askAsRev(key) {
    var a = find(key);
    modal(head('<i class="fas fa-undo"></i> 수정 요청') + '<div class="modal-body"><p class="nt-who">' + who(a) + ' · AS 도면 ' + a.ver + '</p><label class="form-label fw-bold" for="nt-memo">무엇을 고쳐야 하나요</label><textarea class="form-control" id="nt-memo" rows="4" data-first></textarea><div class="nt-err" id="nt-err" role="alert"></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-danger" data-act="do-as-rev" data-for="' + key + '">수정 요청 보내기</button></div>', 'modal-fullscreen-sm-down');
  }
  function askOk(key) {
    modal('<div class="modal-header"><h5 class="modal-title dw-fh-ok-title">고객컨펌 완료</h5><button type="button" class="btn-close" data-act="close" aria-label="닫기"></button></div><div class="modal-body"><p class="nt-who">' + who(find(key)) + ' · ' + find(key).ver + ' 도면</p><div class="dw-fh-ok-field"><label class="dw-fh-ok-label" for="nt-okmemo">메모</label><input type="text" class="dw-fh-ok-input" id="nt-okmemo" maxlength="200" placeholder="예: 이대로 해 주세요" data-first></div><div class="dw-fh-ok-notice">누르면 도면팀에 알림이 가요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.</div></div>' +
      '<div class="modal-footer"><button type="button" class="dw-fh-btn dw-fh-btn--quiet" data-act="close">닫기</button><button type="button" class="dw-fh-btn dw-fh-btn--confirm" data-act="do-ok" data-for="' + key + '">고객컨펌 완료</button></div>', 'modal-fullscreen-sm-down', 'dwCustomerOkModal');
  }
  function askSend(key) {
    var c = find(key);
    modal(head('<i class="fas fa-paper-plane"></i> ' + c.nm + ' 고객님께 ' + c.ver + ' 도면 보내기') + '<div class="modal-body">' +
      (c.ver !== '1차' ? '<div class="alert alert-primary py-2 small mb-2">고객이 예전 링크를 눌러도 이제 ' + c.ver + '만 보여요.</div>' : '') +
      (c.sent ? '<div class="alert alert-warning py-2 small mb-2"><span>' + c.sent + ' · ' + c.open + '</span> — 한 번 더 보낼까요? 새 링크가 가지만 예전 링크도 똑같이 최신 도면을 보여 줘요.</div>' : '') +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">받는 분</div><div class="d-flex align-items-center gap-2 flex-wrap"><span>' + c.nm + ' · 010-****-' + String(c.id) + '</span><button type="button" class="btn btn-link btn-sm p-0" data-act="else">번호 바꾸기</button></div></div>' +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">보낼 것</div><div class="d-flex gap-2 flex-wrap mb-2">' + thumb(c.img) + '</div><div class="btn-group flex-wrap dw-send-choice">' + radio('nt-kind', 'nk1', '도면만', 1, 'primary') + radio('nt-kind', 'nk2', '계약서만', 0, 'primary') + radio('nt-kind', 'nk3', '도면+계약서', 0, 'primary') + '</div></div>' +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">보내는 방법</div><div class="btn-group flex-wrap">' + radio('nt-ch', 'nc1', '카카오 알림톡', 1, 'secondary') + radio('nt-ch', 'nc2', '내 폰 문자', 0, 'secondary') + '</div></div>' +
      '<div class="mb-2"><div class="small fw-semibold text-muted mb-1">고객이 받는 모습</div><div class="small border rounded p-2 bg-light" id="nt-prev">링크 없는 알림톡이 가요. 고객이 [문서 받기]를 누르면 상담방에 [도면 보기] 버튼이 가요.</div></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">닫기</button><button type="button" class="btn btn-primary" id="nt-send" data-act="do-send" data-for="' + key + '">알림톡 보내기</button></div>', 'modal-dialog-scrollable modal-fullscreen-sm-down', 'dwCustomerSendModal');
  }
  function askRev(key) {
    var c = find(key);
    modal(head('<i class="fas fa-undo"></i> <span>수정 요청</span>') + '<div class="modal-body"><div class="mb-3"><label class="form-label fw-bold">대상 도면 선택 (다중 선택 가능)</label><div class="dw-revision-drawing-preview mb-2"><div class="dw-revision-drawing-preview__stage" id="nt-stage"><div class="text-muted small py-4 text-center">아래 도면을 선택하면 크게 표시됩니다.</div></div></div>' +
      '<div class="row g-2 mb-2" id="dw-revision-target-cards"><div class="col-6 col-md-4"><div class="drawing-target-card border rounded p-2 text-center" role="button" tabindex="0" aria-pressed="false" data-act="pick" data-img="' + c.img + '"><div class="drawing-target-preview mb-2"><img src="' + IMG[c.img] + '" alt=""></div><div class="fw-bold small">1번</div><div class="small text-muted text-truncate">' + c.nm + '_' + c.ver + '.jpg</div></div></div></div><div class="form-text">수정이 필요한 도면을 선택하세요. 도면이 2장 이상이면 꼭 골라요.</div></div>' +
      '<div class="mb-3"><label class="form-label fw-bold" for="nt-memo">수정 요청 메모 (필수)</label><textarea class="form-control" id="nt-memo" rows="4" placeholder="예: 거실장 높이 2400으로 변경 필요"></textarea><div class="nt-err" id="nt-err" role="alert"></div></div>' +
      '<div class="mb-3"><label class="form-label fw-bold">참고 이미지/파일 (선택)</label><div class="border border-dashed rounded p-4 text-center mb-2"><i class="fas fa-cloud-upload-alt fa-2x text-muted mb-2"></i><div class="text-muted">파일을 드래그하거나 클릭하여 선택하세요 · Ctrl+V 붙여넣기 가능</div></div></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-danger" data-act="do-rev" data-for="' + key + '">수정 요청 보내기</button></div>', 'modal-xl modal-fullscreen-sm-down modal-dialog-scrollable', 'dwRevisionModal');
  }
  function zoom(img) {
    closeZoom();
    var z = document.createElement('div');
    z.className = 'foms-lightbox'; z.id = 'nt-zoom';
    z.innerHTML = '<div class="foms-lightbox__stage"><img class="foms-lightbox__img" src="' + IMG[img] + '" alt="도면" data-act="zoom-in"></div><button type="button" class="foms-lightbox__close" data-act="zoom-out" aria-label="닫기">×</button>';
    document.body.appendChild(z);
    $('.foms-lightbox__close', z).focus({ preventScroll: true });
  }
  function closeZoom() { var z = $('#nt-zoom'); if (z) z.remove(); }

  function memo(msg) {
    var m = $('#nt-memo');
    if (m.value.trim()) return true;
    $('#nt-err').textContent = msg; m.focus();
    return false;
  }
  function toDrawing(key) { var x = find(key); drop(key); S.dw.unshift({ id: x.id, nm: x.nm, days: 0 }); }

  /* ── 누르기 ─────────────────────────────────────────────── */
  /* 펼친 줄의 도면과 단추가 한 화면에 다 들어오게 맞춘다 */
  function keepTop(key) {
    var el = $('[data-key="' + key + '"]'), box = $('.foms-tower__sheet-body');
    if (!el) return;
    var r = el.getBoundingClientRect(), top, end;
    if (box) { var b = box.getBoundingClientRect(); top = b.top; end = b.bottom; }
    else { top = $('.erp-mobile-shell-header').getBoundingClientRect().bottom + $('.nt-tabs').offsetHeight; end = $('.erp-mobile-bottom-nav').getBoundingClientRect().top; }
    if (r.top >= top && (S.open !== key || r.bottom <= end - 6)) return;
    var by = r.top - top - 8;
    if (box) box.scrollTop += by; else window.scrollBy(0, by);
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest('[data-act]'), link = e.target.closest('a,button[type=submit]');
    if (link) e.preventDefault();
    if (!a) {
      if (e.target.classList && e.target.classList.contains('modal')) { closeModal(); return; }
      if (PC && S.drawer && !e.target.closest('.dwrd,#nt-modal,#nt-zoom')) { S.drawer = false; draw(); return; }
      if (link || e.target.closest('button')) toast('목업에서는 이 단추가 움직이지 않습니다.');
      return;
    }
    var act = a.getAttribute('data-act'), it = a.closest('[data-key]'), key = a.getAttribute('data-for') || (it ? it.getAttribute('data-key') : '');
    var sc = a.closest('[data-sc]'), num = sc ? sc.getAttribute('data-sc') : key.split(':')[1];
    switch (act) {
      case 'toggle': S.open = S.open === key ? '' : key; draw(); keepTop(key); break;
      case 'tab': S.tab = a.getAttribute('data-tab'); S.open = ''; draw(); var bx = $('.foms-tower__sheet-body') || $('.dwrd-body'); if (bx) bx.scrollTop = 0; break;
      case 'dw': S.dwOpen = !S.dwOpen; draw(); break;
      case 'gone': S.goneOpen = !S.goneOpen; draw(); break;
      case 'jump': S.tab = 'todo'; draw(); toBox('smooth'); break;
      case 'drawer': S.drawer = !S.drawer; draw(); break;
      case 'sheet': S.sheet = !S.sheet; draw(); break;
      case 'zoom': zoom(a.getAttribute('data-img')); break;
      case 'zoom-in': a.parentNode.classList.toggle('is-zoom'); break;
      case 'zoom-out': closeZoom(); break;
      case 'close': closeModal(); break;
      case 'call': toast('실제 화면에서는 고객에게 전화가 걸립니다.'); break;
      case 'order': toast('실제 화면에서는 #' + num + ' 주문이 열립니다.'); break;
      case 'else': toast('지금 쓰는 화면으로 넘어가는 단추입니다. 목업에는 넣지 않았습니다.'); break;
      case 'as-ok': askAs(key); break;
      case 'as-rev': askAsRev(key); break;
      case 'ok': askOk(key); break;
      case 'send': askSend(key); break;
      case 'rev': askRev(key); break;
      case 'pick': a.classList.toggle('selected'); var on = a.classList.contains('selected'); a.setAttribute('aria-pressed', on); $('#nt-stage').innerHTML = on ? '<img class="nt-stage-img" src="' + IMG[a.getAttribute('data-img')] + '" alt="">' : '<div class="text-muted small py-4 text-center">아래 도면을 선택하면 크게 표시됩니다.</div>'; break;
      case 'do-as-ok': closeModal(); drop(key); draw(); toast('확인했어요.'); break;
      case 'do-as-rev': if (!memo('무엇을 고쳐야 하는지 적어 주세요.')) return; toDrawing(key); closeModal(); draw(); toast('수정 요청 전송 완료'); break;
      case 'do-rev': if (!memo('수정 요청 메모를 입력해주세요.')) return; toDrawing(key); closeModal(); draw(); toast('수정 요청 전송 완료'); break;
      case 'do-ok': closeModal(); drop(key); S.sc.forEach(function (x) { if (String(x.id) === num) x.step = '생산 전'; }); draw(); toast('고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.'); break; case 'do-date': saveDate(a.getAttribute('data-for'), a.getAttribute('data-v')); break;
      case 'do-send':
        var c = find(key), mine = $('#nc2').checked;
        c.link = mine; c.sent = '12/24 16:00 ' + (mine ? '링크만 만듦' : '알림톡'); c.open = mine ? '보냈는지는 기록되지 않음' : '링크 아직 안 열림'; c.days = 0;
        closeModal(); S.open = ''; draw(); toast(mine ? '문자 앱을 열었어요.' : c.nm + ' 고객님께 ' + c.ver + ' 도면을 보냈어요.'); break;
    }
    tell();
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t.name === 'nt-ch' || t.name === 'nt-kind') {
      var mine = $('#nc2').checked, k = $('#nk2').checked ? '[계약서 보기] 버튼이 가요.' : $('#nk3').checked ? '[도면 보기][계약서 보기] 버튼이 함께 가요.' : '[도면 보기] 버튼이 가요.';
      $('#nt-send').textContent = mine ? '내 문자 앱 열기' : '알림톡 보내기';
      $('#nt-prev').textContent = mine ? '내 휴대폰 문자 앱이 열리고 링크가 적혀 있어요.' : '링크 없는 알림톡이 가요. 고객이 [문서 받기]를 누르면 상담방에 ' + k;
    }
    var id = t.getAttribute && t.getAttribute('data-date');
    if (id && t.value) {
      var x = S.sc.filter(function (s) { return String(s.id) === id; })[0], v = t.value;
      t.value = '';
      modal('<div class="modal-body nt-ask">' + x.nm + ' 고객 ' + KIND[x.k] + '일을 ' + md(v) + '로 저장할까요?</div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-primary" data-first data-act="do-date" data-for="' + id + '" data-v="' + v + '">저장</button></div>', 'modal-sm');
      tell();
    }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.matches && e.target.matches('.drawing-target-card')) e.target.click();
    if (e.key !== 'Escape') return;
    if ($('#nt-zoom')) closeZoom(); else if ($('#nt-modal')) closeModal(); else if (S.sheet) { S.sheet = false; draw(); } else if (PC && S.drawer) { S.drawer = false; draw(); }
  });

  /* ── 단추 옮기기 ─────────────────────────────────────────
     꾹 누르면(0.4초) 단추가 들리고, 끌어서 놓은 자리에 그대로 있다. 그냥 누르면 창이 열린다.
     누르자마자 밀면 화면이 움직인다. 마우스는 화면을 밀 일이 없어 바로 끌어도 옮겨진다 */
  var HOLD = 400, GAP = 8, pos = null, hold = null, skip = 0, touched = 0;
  function area() {
    return { t: $('.erp-mobile-shell-header').getBoundingClientRect().bottom + GAP, b: $('.erp-mobile-bottom-nav').getBoundingClientRect().top - GAP, l: GAP, r: document.documentElement.clientWidth - GAP };
  }
  function place(x, y) {
    var f = $('.nt-fab'), a = area();
    x = Math.round(Math.max(a.l, Math.min(x, a.r - f.offsetWidth)));
    y = Math.round(Math.max(a.t, Math.min(y, a.b - f.offsetHeight)));
    f.style.left = x + 'px'; f.style.top = y + 'px'; f.style.bottom = 'auto';
    return { x: x, y: y };
  }
  /* + 단추를 덮으면 새 주문을 못 만든다 — 겹친 만큼 위로 비켜 놓는다 */
  function aside(p) {
    var f = $('.nt-fab'), q = $('.foms-shell-fab').getBoundingClientRect();
    if (p.x + f.offsetWidth + GAP <= q.left || p.x >= q.right + GAP || p.y + f.offsetHeight + GAP <= q.top || p.y >= q.bottom + GAP) return p;
    return place(p.x, q.top - f.offsetHeight - GAP);
  }
  function lift() { if (!hold) return; hold.up = true; $('.nt-fab').classList.add('is-up'); if (navigator.vibrate) navigator.vibrate(15); }
  function letGo() { if (hold) clearTimeout(hold.t); hold = null; $('.nt-fab').classList.remove('is-up'); }
  function press(x, y, mouse) {
    var r = $('.nt-fab').getBoundingClientRect();
    hold = { x: x, y: y, dx: x - r.left, dy: y - r.top, mouse: mouse, t: setTimeout(lift, HOLD) };
  }
  function drag(x, y, e) {
    if (!hold) return;
    var far = Math.abs(x - hold.x) + Math.abs(y - hold.y) > 8;
    if (!hold.up) { if (!far) return; if (!hold.mouse) { letGo(); return; } clearTimeout(hold.t); lift(); }
    if (e.cancelable) e.preventDefault();
    if (far) hold.moved = true;
    if (hold.moved) pos = place(x - hold.dx, y - hold.dy);
  }
  function drop1(e) {
    if (!hold) return;
    var moved = hold.moved;
    letGo();
    if (!moved) return;
    pos = aside(pos); skip = Date.now() + 400;
    if (e && e.cancelable) e.preventDefault();
  }
  function movable() {
    var f = $('.nt-fab');
    f.addEventListener('touchstart', function (e) { touched = Date.now(); if (e.touches.length > 1) { letGo(); return; } press(e.touches[0].clientX, e.touches[0].clientY); }, { passive: true });
    f.addEventListener('touchmove', function (e) { drag(e.touches[0].clientX, e.touches[0].clientY, e); }, { passive: false });
    f.addEventListener('touchend', function (e) { touched = Date.now(); drop1(e); });
    f.addEventListener('touchcancel', letGo);
    f.addEventListener('mousedown', function (e) { if (e.button === 0 && Date.now() - touched > 800) { skip = 0; e.preventDefault(); press(e.clientX, e.clientY, true); } });
    document.addEventListener('mousemove', function (e) { if (hold && hold.mouse) drag(e.clientX, e.clientY, e); });
    document.addEventListener('mouseup', function (e) { if (hold && hold.mouse) drop1(e); });
    f.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    f.addEventListener('click', function (e) { if (Date.now() < skip) { e.stopPropagation(); e.preventDefault(); } }, true);
    window.addEventListener('resize', function () { if (pos && !f.hidden) pos = place(pos.x, pos.y); });
  }
  /* 장면 [단추 옮기기] — 손가락 자국이 단추를 꾹 눌러 오른쪽 가운데로 옮긴다 */
  var demo = 0;
  function show() {
    var f = $('.nt-fab'), me = ++demo, dot = $('#nt-dot'), a;
    f.removeAttribute('style'); pos = null;
    var r = f.getBoundingClientRect(), a0 = { x: r.left, y: r.top }; a = area();
    var a1 = { x: a.r - f.offsetWidth, y: a.t + (a.b - a.t) * .42 };
    function at(p) { dot.style.left = p.x + f.offsetWidth / 2 + 'px'; dot.style.top = p.y + f.offsetHeight / 2 + 'px'; }
    function end() { f.classList.remove('is-up'); dot.hidden = true; }
    at(a0); dot.hidden = false; dot.className = 'nt-dot';
    setTimeout(function () { if (me !== demo) return; dot.classList.add('is-down'); }, 300);
    setTimeout(function () {
      if (me !== demo) return;
      f.classList.add('is-up');
      var t0 = 0;
      requestAnimationFrame(function step(t) {
        if (me !== demo) return;
        t0 = t0 || t;
        var k = Math.min(1, Math.max(0, (t - t0 - 350) / 1100)), z = k < .5 ? 2 * k * k : 1 - Math.pow(2 - 2 * k, 2) / 2;
        var p = { x: a0.x + (a1.x - a0.x) * z, y: a0.y + (a1.y - a0.y) * z };
        pos = place(p.x, p.y); at(pos);
        if (k < 1) requestAnimationFrame(step); else setTimeout(function () { if (me === demo) end(); }, 350);
      });
    }, 300 + HOLD);
    return end;
  }
  function stopShow() { demo++; var d = $('#nt-dot'); if (d) d.hidden = true; if (!hold && $('.nt-fab')) $('.nt-fab').classList.remove('is-up'); }

  /* ── 장면(바깥 단추) ───────────────────────────────────── */
  function toBox(how) {
    var el = NOW || K === 'm2' ? $('#nt-root') : $('.nt-box'), hd = $('.erp-mobile-shell-header');
    if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - (hd ? hd.getBoundingClientRect().height : 0) - 10, behavior: how || 'auto' });
  }
  function scene(n) {
    closeModal(); closeZoom(); S.open = ''; S.tab = n === 'sched' ? 'sched' : 'todo';
    if (PC) { S.drawer = n !== 'closed'; draw(); if ($('.dwrd-body')) $('.dwrd-body').scrollTop = 0; if (n === 'draw') zoom('as1'); tell(); return; }
    if (n === 'draw') { var first = S.as[0] ? 'as:' + S.as[0].id : S.cf[0] ? 'cf:' + S.cf[0].id : ''; S.open = first; }
    S.sheet = K === 'm2' && n !== 'top' && n !== 'move';
    stopShow();
    draw();
    if (n === 'top') window.scrollTo(0, 0); else if (K === 'm2') window.scrollTo(0, 0); else toBox();
    if (NOW && n !== 'top') toBox();
    if (n === 'move' && K === 'm2') show();
    tell();
  }
  function tell() { try { parent.postMessage({ nt: 'state', k: K, n: total() }, '*'); } catch (x) { /* 혼자 열렸을 때 */ } }
  window.addEventListener('message', function (e) {
    var d = e.data || {};
    if (d.nt === 'scene') scene(d.v);
    if (d.nt === 'reset') { S = fresh(); pos = null; if ($('.nt-fab')) $('.nt-fab').removeAttribute('style'); draw(); scene(d.v); }
  });

  if (NOW || K === 'm2') $('#nt-root').innerHTML = nowHTML();
  if (K === 'm2') movable();
  if (!NOW) draw();
  tell();
  try { parent.postMessage({ nt: 'ready', k: K }, '*'); } catch (x) { /* 혼자 열렸을 때 */ }
})();
