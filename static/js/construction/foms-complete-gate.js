/**
 * B5 시공 완료 게이트 바텀시트 컨트롤러.
 * - 카드 "완료 준비"([data-action="openCompleteGate"], .erp-construction-action 위임) → 시트를 열고
 *   order-id 주입 + 현재 증빙 상태(structured) 시딩.
 * - before/after: input[file] → 멀티파트 업로드(category=construction) → evidence 등록(kind).
 * - 서명: canvas 드로잉 → toBlob(PNG) 업로드 → evidence 등록(kind=signature).
 * - 게이트(after >= 2 AND 서명) 충족 시 [시공 완료] 활성 → 기존 complete API 호출.
 * - document 위임 + __FOMS_CGATE_BOUND 싱글톤 → 셸 프래그먼트 재실행에도 중복 바인딩 없음(G4).
 * - 나눠 시공(2단계): 서명 칸 아래 "오늘 끝낸 제품" 체크 목록(foms-visit-items.js) · 단추 글 · done_item_uids.
 *   나눠 시공하는 주문이 아니면 목록이 없고 창이 지금과 같다.
 * - 3칸 진행 줄(사진 · 서명 · 완료)과 단추 위 한 문장(무엇이 남았는지)을 paintGate 가 그린다(2026-12-09).
 * - 증빙이 바뀌면 document 에 'foms:cgate-evidence' {orderId, afterCount, signed} — 폰 카드가 장수를 고친다.
 */
(function () {
  'use strict';

  if (window.__FOMS_CGATE_BOUND) {
    return;
  }
  window.__FOMS_CGATE_BOUND = true;

  var SHEET_SEL = '[data-foms-cgate-sheet]';
  // 사진 단추는 글 없는 카메라 그림 하나(2026-12-13 사장님 '찍기 아이콘을 삭제' — 고르는 창 안에 카메라가 있다). 협력사 photo_zone 과 같게 안드로이드만 그 칸에
  // 사진 밖 형식 하나를 섞는다 — 크롬이 기기 앱 고르기로 열어 삼성 갤러리에서 만든 앨범까지 보인다. 아이폰 · PC 는 사진 · 동영상만.
  var ANDROID = /Android/i.test(navigator.userAgent || '');
  var ALBUM_ACCEPT = ANDROID ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*';
  var THUMBS = window.FomsCgateThumbs || null;  // 썸네일 · 크게 보기 · x 지우기(foms-cgate-thumbs.js)
  var BASE_LABEL = '시공 완료';

  // 단추 글 · 켜짐 — 체크 목록이 있으면 고른 것에 따라 [시공 완료] / "오늘 시공 끝 — 남은 제품 N개",
  // 하나도 안 골랐거나 목록을 못 읽었으면 끈다(사진 · 서명 문은 updateGate 가 sheet.__cgateEvidenceOk 로 남긴다).
  function refreshLabel(sheet) {
    var btn = sheet.querySelector('[data-foms-cgate-complete]');
    var api = window.FomsVisitItems;
    if (!btn) {
      return;
    }
    btn.textContent = api ? api.buttonLabel(sheet, BASE_LABEL) : BASE_LABEL;
    // 보내는 중(data-busy)이면 켜지 않는다 — 늦게 온 목록 · 사진 응답이 단추를 다시 켜 두 번 보내지 않게.
    btn.disabled = btn.hasAttribute('data-busy') || !sheet.__cgateEvidenceOk || !!(api && api.blocked(sheet));
    paintGate(sheet, !!(api && api.blocked(sheet)));
  }

  // 무엇이 남았는지 한 문장 + 진행 줄. 서명을 그렸는데 저장 안 했으면(canvas.__cgateDirty) 저장을 먼저 부탁한다.
  function gateMessage(left, signed, drawn, itemsBlocked) {
    var photo = '시공 후 사진 ' + left + '장';
    if (left && !signed) return photo + '을 더 올리고 ' + (drawn ? '서명 저장을 눌러 주세요.' : '고객 서명을 받아 주세요.');
    if (left) return photo + ' 더 올려 주세요.';
    if (!signed) return drawn ? '서명 저장을 눌러 주세요.' : '고객 서명을 받아 주세요.';
    return itemsBlocked ? '오늘 끝낸 제품을 골라 주세요.' : '다 됐습니다. 시공 완료를 눌러 주세요.';
  }

  function paintGate(sheet, itemsBlocked) {
    var after = sheet.__cgateAfter || 0;
    var signed = !!sheet.__cgateSigned;
    var canvas = sheet.querySelector('[data-foms-cgate-canvas]');
    var drawn = !!(canvas && canvas.__cgateDirty);
    var on = { photo: after >= 2, sign: signed, done: after >= 2 && signed && !itemsBlocked };
    Object.keys(on).forEach(function (k) {
      var step = sheet.querySelector('[data-foms-cgate-step="' + k + '"]');
      if (step) step.classList.toggle('is-on', on[k]);
    });
    var status = sheet.querySelector('[data-foms-cgate-status]');
    if (status) {
      status.textContent = gateMessage(Math.max(0, 2 - after), signed, drawn, itemsBlocked);
      status.classList.toggle('is-ok', on.done);
    }
    var state = sheet.querySelector('[data-foms-cgate-sign-state]');
    if (state) {
      state.textContent = signed ? '받음' : (drawn ? '저장 전' : '받기 전');
      state.classList.toggle('is-signed', signed);
    }
  }

  function mountVisitItems(sheet, orderId) {
    var api = window.FomsVisitItems;
    if (!api) {
      return;
    }
    api.mount(sheet, function () { return sheet.querySelector('.foms-cgate-sign'); }, orderId,
      function () { return sheet.getAttribute('data-order-id') === String(orderId); },
      function () { refreshLabel(sheet); });
  }

  function getSheet() {
    return document.querySelector(SHEET_SEL);
  }

  function setError(sheet, msg) {
    var err = sheet && sheet.querySelector('[data-foms-cgate-error]');
    if (!err) {
      return;
    }
    if (msg) {
      err.textContent = msg;
      err.hidden = false;
    } else {
      err.textContent = '';
      err.hidden = true;
    }
  }

  function setCount(sheet, kind, n) {
    var el = sheet.querySelector('[data-foms-cgate-count="' + kind + '"]');
    if (el) {
      var short = kind === 'after' && n < 2;
      el.textContent = short ? n + '장 · ' + (2 - n) + '장 더' : n + '장';
      el.classList.toggle('is-ok', kind === 'after' && !short);
    }
  }

  function updateGate(sheet, after, signed) {
    sheet.__cgateAfter = after;
    sheet.__cgateSigned = !!signed;
    var btn = sheet.querySelector('[data-foms-cgate-complete]');
    sheet.__cgateEvidenceOk = after >= 2 && signed;
    if (btn) {
      btn.disabled = !sheet.__cgateEvidenceOk;
    }
    refreshLabel(sheet);
  }

  if (THUMBS) {
    THUMBS.init(function (sheet, ev) { applyEvidence(sheet, ev); });
  }

  function applyEvidence(sheet, ev) {
    ev = ev || {};
    var after = (ev.after || []).length;
    setCount(sheet, 'before', (ev.before || []).length);
    setCount(sheet, 'after', after);
    var signed = !!ev.signature_att_id;
    updateGate(sheet, after, signed);
    document.dispatchEvent(new CustomEvent('foms:cgate-evidence', {
      detail: { orderId: sheet.getAttribute('data-order-id'), afterCount: after, signed: signed }
    }));
  }

  function clearCanvas(sheet) {
    var canvas = sheet.querySelector('[data-foms-cgate-canvas]');
    if (canvas) {
      var ctx = canvas.getContext('2d');
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      canvas.__cgateDirty = false;
      refreshLabel(sheet);
    }
  }

  function resetSheet(sheet) {
    if (window.FomsVisitItems) {
      window.FomsVisitItems.remove(sheet);  // 다른 주문의 목록 · 못 읽은 자리를 남기지 않는다
    }
    ['before', 'after'].forEach(function (kind) {
      var thumbs = sheet.querySelector('[data-foms-cgate-thumbs="' + kind + '"]');
      if (thumbs) {
        thumbs.innerHTML = '';
      }
      setCount(sheet, kind, 0);
    });
    var note = sheet.querySelector('[data-foms-cgate-note]');
    if (note) {
      note.value = '';
    }
    setError(sheet, '');
    clearCanvas(sheet);
    updateGate(sheet, 0, false);
  }

  function openSheet(orderId) {
    var sheet = getSheet();
    if (!sheet || !orderId) {
      return;
    }
    sheet.setAttribute('data-order-id', String(orderId));
    resetSheet(sheet);
    Array.prototype.forEach.call(sheet.querySelectorAll('[data-foms-cgate-album]'), function (el) {
      el.setAttribute('accept', ALBUM_ACCEPT);
    });
    var cust = sheet.querySelector('[data-foms-cgate-customer]');
    if (cust) {
      // 이름은 폰 새 화면(카드 · 현장 상세) → 모바일 큐 카드 → PC 표 '고객' 칸 → 작업 모드 카드(태블릿 가로) 차례로 찾고, 없을 때만 #번호.
      var titleEl = document.querySelector('.fld-card[data-order-id="' + orderId + '"] .fld-card__name')
        || document.querySelector('.fld-detail[data-order-id="' + orderId + '"] .fld-card__name')
        || document.querySelector('.foms-queue-card-v2[data-order-id="' + orderId + '"] .foms-queue-card-v2__title')
        || document.querySelector('tr.erp-main-row[data-order-id="' + orderId + '"] td[data-label="고객"] span')
        || document.querySelector('.foms-cwork-card[data-order-id="' + orderId + '"] .foms-cwork-card__name');
      cust.textContent = (titleEl ? titleEl.textContent.trim() : '') || ('#' + orderId);
    }
    // 남은 시공 한 줄 — 서버가 줄 · 카드 뿌리에 실어 준 글(data-remaining-construction)을 그대로 보인다.
    var remainEl = sheet.querySelector('[data-foms-cgate-remaining]');
    if (remainEl) {
      var remainSrc = document.querySelector('[data-remaining-construction][data-order-id="' + orderId + '"]');
      var remainText = remainSrc ? (remainSrc.getAttribute('data-remaining-construction') || '') : '';
      remainEl.textContent = remainText;
      remainEl.hidden = !remainText;
    }
    sheet.hidden = false;
    sheet.setAttribute('aria-hidden', 'false');
    document.body.classList.add('foms-cgate-open');
    // 쓸어 닫기 손짓은 창이 열려 있는 동안만 듣는다 — 늘 걸어 두면 첫 화면 위아래 밀기마다 이 코드를 기다린다.
    document.addEventListener('touchmove', onSwipeMove, { passive: false });

    fetch('/api/orders/' + encodeURIComponent(orderId) + '/structured', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (d && d.success && d.structured_data) {
          var ev = ((d.structured_data.construction || {}).evidence) || {};
          applyEvidence(sheet, ev);
          if (THUMBS) {
            THUMBS.seed(sheet, orderId, ev);
          }
        }
      })
      .catch(function () { /* 시딩 실패는 무시: 0부터 시작 */ });
    mountVisitItems(sheet, orderId);
  }
  // 기존 .erp-construction-action 위임(construction/partials/scripts.html)이 호출한다.
  window.openCompleteGate = openSheet;

  function closeSheet() {
    var sheet = getSheet();
    if (!sheet) {
      return;
    }
    sheet.hidden = true;
    sheet.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('foms-cgate-open');
    document.removeEventListener('touchmove', onSwipeMove, { passive: false });
    swipe = null;
    var panel = sheet.querySelector('.foms-cgate-sheet__panel');
    if (panel) {
      panel.classList.remove('is-dragging', 'is-settling');
      panel.style.removeProperty('--foms-cgate-drag');
    }
  }

  // 아래로 쓸어내려 닫기(사장님 2026-12-13 '시공완료준비 drawer가 아래로 스와이프 다운이 안돼').
  // 창이 맨 위까지 올라가 있을 때만 끈다 — 창 안을 위로 올려 둔 채 내리면 원래대로 창 안이 움직인다.
  // 서명 칸 · 메모 칸에서 시작한 손짓은 건드리지 않는다(서명을 그리다 창이 닫히면 안 된다).
  var SWIPE_CLOSE_PX = 90;
  var swipe = null;
  function swipePanel(target) {
    var sheet = getSheet();
    if (!sheet || sheet.hidden || !target || !target.closest) return null;
    if (target.closest('[data-foms-cgate-canvas], textarea, input, select')) return null;
    var panel = target.closest('.foms-cgate-sheet__panel');
    return panel && sheet.contains(panel) ? panel : null;
  }
  document.addEventListener('touchstart', function (ev) {
    var panel = swipePanel(ev.target);
    if (!panel || ev.touches.length !== 1 || panel.scrollTop > 0) {
      swipe = null;
      return;
    }
    swipe = { panel: panel, y0: ev.touches[0].clientY, t0: Date.now(), dy: 0, on: false };
  }, { passive: true });
  function onSwipeMove(ev) {
    if (!swipe || ev.touches.length !== 1) return;
    var dy = ev.touches[0].clientY - swipe.y0;
    if (!swipe.on) {
      if (dy < 8) {
        if (dy < -4) swipe = null;  // 위로 올리면 창 안 스크롤에 맡긴다
        return;
      }
      swipe.on = true;
      swipe.panel.classList.add('is-dragging');
    }
    swipe.dy = Math.max(0, dy);
    swipe.panel.style.setProperty('--foms-cgate-drag', swipe.dy + 'px');
    if (ev.cancelable) ev.preventDefault();  // 창 뒤 화면이 같이 끌리거나 새로 고침되지 않게
  }
  function endSwipe() {
    var s = swipe;
    swipe = null;
    if (!s || !s.on) return;
    var fast = s.dy > 40 && s.dy / Math.max(1, Date.now() - s.t0) > 0.6;
    s.panel.classList.remove('is-dragging');
    if (s.dy >= SWIPE_CLOSE_PX || fast) {
      closeSheet();
      return;
    }
    s.panel.classList.add('is-settling');
    s.panel.style.setProperty('--foms-cgate-drag', '0px');
    setTimeout(function () {
      s.panel.classList.remove('is-settling');
      s.panel.style.removeProperty('--foms-cgate-drag');
    }, 200);
  }
  document.addEventListener('touchend', endSwipe, { passive: true });
  document.addEventListener('touchcancel', endSwipe, { passive: true });

  // ERR-UX-01: 공용 mutation 에러 parser 경유(timeout/malformed JSON/403/409/428 분류,
  // 절대 reject 하지 않음). 폴백은 공용 parser 미로드 시에만(로드 순서 방어).
  function mutationFetch(url, opts) {
    if (window.fomsMutationFetch) return window.fomsMutationFetch(url, opts);
    return fetch(url, opts)
      .then(function (r) {
        return r.json().catch(function () { return null; }).then(function (data) {
          if (data === null) {
            return { ok: false, kind: 'malformed', status: r.status, data: {}, message: '서버 응답을 해석하지 못했습니다.' };
          }
          var ok = r.ok && data.success !== false;
          return {
            ok: ok, kind: ok ? 'ok' : 'error', status: r.status, data: data,
            message: (data && (data.error || data.message)) || ('HTTP ' + r.status)
          };
        });
      })
      .catch(function () {
        return { ok: false, kind: 'network', status: 0, data: {}, message: '네트워크 오류가 발생했습니다.' };
      });
  }

  function isVideo(file) {
    return !!file && (/^video\//.test(file.type || '') || /\.(mp4|mov|avi|mkv|webm)$/i.test(file.name || ''));
  }

  // 동영상은 크니 저장소로 바로 올린다(주문 첨부 탭 erpDoDirectUploadOne 과 같은 길) — 안 되면 아래 멀티파트로.
  function uploadDirect(orderId, file) {
    var folder = 'orders/' + orderId + '/construction';
    return mutationFetch('/api/upload/session', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: file.name, size: file.size, folder: folder, category: 'construction' })
    }).then(function (sess) {
      var s = sess.data || {};
      if (!sess.ok || !s.upload_url) {
        return null;
      }
      return fetch(s.upload_url, {
        method: 'PUT',
        headers: { 'Content-Type': file.type || 'application/octet-stream' },
        body: file
      }).then(function (put) {
        if (!put.ok) {
          return null;
        }
        return mutationFetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/complete', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ key: s.key, filename: file.name, category: 'construction', size: file.size })
        }).then(function (done) {
          return done.ok && done.data.attachment ? done.data.attachment : null;
        });
      }).catch(function () { return null; });
    });
  }

  function uploadMedia(orderId, file) {
    if (!isVideo(file)) {  // 시공 사진도 주문 화면과 같은 규칙으로 줄여 올린다(800KB 넘으면 긴 변 1920px · 품질 0.8)
      var shrink = typeof window.compressImageFile === 'function'
        ? window.compressImageFile(file, { quality: 0.8 }).catch(function () { return file; }) : Promise.resolve(file);
      return shrink.then(function (small) { return uploadAttachment(orderId, small || file, file.name); });
    }
    return uploadDirect(orderId, file).then(function (att) {
      return att || uploadAttachment(orderId, file, file.name);
    });
  }

  function uploadAttachment(orderId, file, filename) {
    var fd = new FormData();
    fd.append('file', file, filename);
    fd.append('category', 'construction');
    return mutationFetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments', {
      method: 'POST',
      credentials: 'same-origin',
      body: fd
    }).then(function (result) {
      if (!result.ok || !result.data.attachment) {
        var err = new Error('upload failed');
        err.fomsMessage = result.message;
        throw err;
      }
      return result.data.attachment;
    });
  }

  function registerEvidence(orderId, kind, attachmentId) {
    return mutationFetch('/api/orders/' + encodeURIComponent(orderId) + '/construction/evidence', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: kind, attachment_id: attachmentId })
    }).then(function (result) {
      if (!result.ok) {
        var err = new Error('register failed');
        err.fomsMessage = result.message;
        throw err;
      }
      return result.data.data || {};
    });
  }

  function handlePhotoUpload(sheet, kind, file) {
    var orderId = sheet.getAttribute('data-order-id');
    if (!orderId || !file) {
      return;
    }
    setError(sheet, '');
    var thumbs = sheet.querySelector('[data-foms-cgate-thumbs="' + kind + '"]');
    var img = null;
    if (thumbs && THUMBS) {
      var src = '';
      try {
        src = URL.createObjectURL(file);
      } catch (_) { /* preview 실패는 무시 */ }
      img = THUMBS.add(thumbs, kind, { video: isVideo(file), src: src, name: file.name });
    }
    var attId = null;
    uploadMedia(orderId, file)
      .then(function (att) { attId = att.id; return registerEvidence(orderId, kind, att.id); })
      .then(function (ev) {
        if (img) {
          THUMBS.done(img, attId);
        }
        applyEvidence(sheet, ev);
      })
      .catch(function (err) {
        // DOM rollback: 실패 시 낙관적으로 붙였던 미리보기 썸네일을 되돌린다.
        if (img && img.parentNode) {
          img.parentNode.removeChild(img);
        }
        setError(sheet, (err && err.fomsMessage) || '사진 업로드에 실패했습니다. 다시 시도하세요.');
      });
  }

  function saveSignature(sheet) {
    var orderId = sheet.getAttribute('data-order-id');
    var canvas = sheet.querySelector('[data-foms-cgate-canvas]');
    if (!orderId || !canvas) {
      return;
    }
    if (!canvas.__cgateDirty) {  // 저장한 뒤 또 누르면 새 파일이 쌓였다(#6362 사인 4장) — 다시 그려야 저장된다.
      setError(sheet, sheet.__cgateSigned ? '서명은 이미 저장했습니다.' : '서명을 먼저 입력하세요.');
      return;
    }
    setError(sheet, '');
    var saveBtn = sheet.querySelector('[data-foms-cgate-sign-save]');
    if (saveBtn) {
      saveBtn.disabled = true;
    }
    var paper = document.createElement('canvas');  // 투명 바탕은 어두운 화면에서 선이 안 보인다 — 흰 바탕에 옮겨 저장.
    paper.width = canvas.width; paper.height = canvas.height;
    var pctx = paper.getContext('2d');
    pctx.fillStyle = '#ffffff'; pctx.fillRect(0, 0, paper.width, paper.height); pctx.drawImage(canvas, 0, 0);
    paper.toBlob(function (blob) {
      if (!blob) {
        if (saveBtn) { saveBtn.disabled = false; }
        setError(sheet, '서명 이미지를 생성하지 못했습니다.');
        return;
      }
      var filename = 'signature_' + orderId + '_' + Date.now() + '.png';
      uploadAttachment(orderId, blob, filename)
        .then(function (att) { return registerEvidence(orderId, 'signature', att.id); })
        .then(function (ev) { canvas.__cgateDirty = false; applyEvidence(sheet, ev); })
        .catch(function (err) {
          setError(sheet, (err && err.fomsMessage) || '서명 저장에 실패했습니다. 다시 시도하세요.');
        })
        .then(function () { if (saveBtn) { saveBtn.disabled = false; } });
    }, 'image/png');
  }

  function submitComplete(sheet) {
    var orderId = sheet.getAttribute('data-order-id');
    if (!orderId) {
      return;
    }
    var noteEl = sheet.querySelector('[data-foms-cgate-note]');
    var note = noteEl ? (noteEl.value || '').trim() : '';
    var btn = sheet.querySelector('[data-foms-cgate-complete]');
    if (btn) {
      btn.disabled = true;
      btn.setAttribute('data-busy', '1');
    }
    setError(sheet, '');
    var body = { completion_note: note };
    if (window.FomsVisitItems) {
      window.FomsVisitItems.extendBody(sheet, orderId, body);  // 나눠 시공: done_item_uids · visit_date
    }
    mutationFetch('/api/orders/' + encodeURIComponent(orderId) + '/construction/complete', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    }).then(function (result) {
      if (!result.ok) {
        // 나눠 시공 거절(DONE_ITEMS_REQUIRED · PRODUCTION_NOT_DONE · ITEMS_CONSTRUCTION_OPEN)도 서버 글 그대로.
        setError(sheet, result.message || '완료 처리에 실패했습니다.');
        if (btn) { btn.removeAttribute('data-busy'); btn.disabled = false; }
        refreshLabel(sheet);  // 목록이 막는 경우(체크 0개 · 못 읽음)는 다시 끈다
        // 목록을 연 뒤 제품 · 기록이 바뀌었다(409 VISIT_ITEMS_STALE) — 목록을 다시 읽는다. 오류 글은 그대로 둔다.
        if (window.FomsVisitItems && window.FomsVisitItems.isStale(result.data)) {
          mountVisitItems(sheet, orderId);
        }
        return;
      }
      closeSheet();
      // 부분 방문(오늘 시공 끝)이면 짧은 알림을 보인 뒤, 아니면 곧바로 다시 읽는다.
      var payload = result.data && result.data.data;
      var api = window.FomsVisitItems;
      var wait = (api && api.notifyVisit(payload)) ? api.TOAST_WAIT_MS : 0;
      setTimeout(function () { window.location.reload(); }, wait);
    });
  }

  // --- 서명 패드 드로잉(pointer 위임) ---------------------------------------
  var activeCanvas = null;
  var activeCtx = null;

  function canvasPoint(canvas, ev) {
    var rect = canvas.getBoundingClientRect();
    var sx = rect.width ? (canvas.width / rect.width) : 1;
    var sy = rect.height ? (canvas.height / rect.height) : 1;
    return { x: (ev.clientX - rect.left) * sx, y: (ev.clientY - rect.top) * sy };
  }

  document.addEventListener('pointerdown', function (ev) {
    var canvas = ev.target && ev.target.closest ? ev.target.closest('[data-foms-cgate-canvas]') : null;
    if (!canvas) {
      return;
    }
    ev.preventDefault();
    activeCanvas = canvas;
    activeCtx = canvas.getContext('2d');
    activeCtx.lineWidth = 2.5;
    activeCtx.lineCap = 'round';
    activeCtx.strokeStyle = '#111827';
    var pt = canvasPoint(canvas, ev);
    activeCtx.beginPath();
    activeCtx.moveTo(pt.x, pt.y);
    var firstStroke = !canvas.__cgateDirty;
    canvas.__cgateDirty = true;
    var sheet = canvas.closest(SHEET_SEL);
    if (firstStroke && sheet) refreshLabel(sheet);  // '받기 전' → '저장 전', 안내 글도 '서명 저장을 눌러 주세요.'
    if (canvas.setPointerCapture) {
      try { canvas.setPointerCapture(ev.pointerId); } catch (_) { /* noop */ }
    }
  });

  document.addEventListener('pointermove', function (ev) {
    if (!activeCanvas || !activeCtx) {
      return;
    }
    var pt = canvasPoint(activeCanvas, ev);
    activeCtx.lineTo(pt.x, pt.y);
    activeCtx.stroke();
  });

  function endStroke() {
    activeCanvas = null;
    activeCtx = null;
  }
  document.addEventListener('pointerup', endStroke);
  document.addEventListener('pointercancel', endStroke);

  // --- 위임: 클릭 / 변경 / 키다운 --------------------------------------------
  document.addEventListener('click', function (ev) {
    if (!ev.target || !ev.target.closest) {
      return;
    }
    if (ev.target.closest('[data-foms-cgate-close]')) {
      ev.preventDefault();
      closeSheet();
      return;
    }
    var sheet = ev.target.closest(SHEET_SEL);
    if (!sheet) {
      return;
    }
    if (ev.target.closest('[data-foms-cgate-sign-clear]')) {
      ev.preventDefault();
      clearCanvas(sheet);
      return;
    }
    if (ev.target.closest('[data-foms-cgate-sign-save]')) {
      ev.preventDefault();
      saveSignature(sheet);
      return;
    }
    if (ev.target.closest('[data-foms-cgate-complete]')) {
      ev.preventDefault();
      submitComplete(sheet);
    }
  });

  document.addEventListener('change', function (ev) {
    var input = ev.target && ev.target.closest ? ev.target.closest('[data-foms-cgate-input]') : null;
    if (!input) {
      return;
    }
    var sheet = input.closest(SHEET_SEL);
    if (!sheet) {
      return;
    }
    var kind = input.getAttribute('data-foms-cgate-input');
    var files = input.files ? Array.prototype.slice.call(input.files) : [];
    files.forEach(function (f) { handlePhotoUpload(sheet, kind, f); });
    input.value = '';
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape') {
      return;
    }
    var sheet = getSheet();
    if (sheet && !sheet.hidden) {
      closeSheet();
    }
  });
})();
