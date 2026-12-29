/**
 * ERP 단계 강제 변경 (역행·건너뛰기) — Spec 2026-07-15
 * defer + fragment 재실행 idempotent (window.__FOMS_STAGE_OVERRIDE_BOUND)
 */
(function () {
  'use strict';

  var RANK = {
    RECEIVED: 0,
    MEASURE: 1,
    DRAWING: 2,
    CONFIRM: 3,
    PRODUCTION: 4,
    CONSTRUCTION: 5,
    CS: 6,
    COMPLETED: 7
  };

  var LABELS = {
    RECEIVED: '주문접수',
    MEASURE: '실측',
    DRAWING: '도면',
    CONFIRM: '고객컨펌',
    PRODUCTION: '생산',
    CONSTRUCTION: '시공',
    CS: 'CS',
    COMPLETED: '완료'
  };

  // 관리자 전용 목표(AS 3종·삭제). 본공정 RANK 밖이라 서버에 admin_override 를 함께 싣는다.
  var ADMIN_ONLY_TARGETS = {
    AS_RECEIVED: 'AS',
    AS: 'AS',
    AS_COMPLETED: 'AS',
    DELETED: 'DELETED'
  };

  // 서버가 내는 거부 코드를 사람 말로 옮긴 표. 여기 있는 것들은 사유를 더 적어도
  // 뚫리지 않는다(모델에 길이 없거나, 권한 자체가 없거나, 정합 축이다).
  var ERROR_MESSAGES = {
    AS_NO_PATH: '진행 중인 AS 는 접수로 되돌릴 수 없습니다. AS 를 완료한 뒤 다시 접수하세요.',
    ADMIN_ONLY: '관리자만 검사를 건너뛸 수 있습니다.',
    REASON_REQUIRED: '검사를 건너뛰려면 사유가 필요합니다.',
    IF_MATCH_UNSUPPORTED_TARGET:
      '이 목표는 다른 탭 감지(If-Match)를 아직 지원하지 않습니다. 새로고침 후 다시 시도하세요.'
  };

  // 남은 제품 문지기(제품마다 '시공 끝' 2단계 N4). 관리자 뚫기로는 못 넘고, 확인을 받아
  // close_remaining_items 로 남은 제품을 시공 끝으로 찍어 한 번 더 보낸다(사유는 위 칸 그대로).
  var ITEMS_OPEN_CODE = 'ITEMS_CONSTRUCTION_OPEN';
  var CLOSE_ITEMS_CONFIRM = '남은 제품도 시공 끝으로 찍고 넘길까요?';

  // 확인 창 글 — 일괄은 막힌 주문마다 한 줄("#12 11/17 부엌가구"), 단건은 서버 글 그대로.
  function closeItemsText(payload) {
    var blocked = (payload && payload.data && Array.isArray(payload.data.blocked)) ? payload.data.blocked : [];
    if (blocked.length) {
      return '남은 제품 시공이 있는 주문 ' + blocked.length + '건\n' + blocked.map(function (it) {
        return '#' + it.order_id + ' ' + (it.remaining_summary || '남은 제품');
      }).join('\n');
    }
    return (payload && (payload.message || payload.error)) || '';
  }

  function adminTargetKind(code) {
    return ADMIN_ONLY_TARGETS[String(code || '').trim()] || '';
  }

  // 열린 AS(접수 · 처리 중) 주문은 단계만 옮기고 주문 상태의 AS 표시는 그대로 둔다(서버 as_overlay_kept).
  // 단건은 data.as_overlay_kept, 일괄은 data.results[].as_overlay_kept 로 온다.
  var AS_OVERLAY_KEPT_MSG = 'AS 표시는 그대로 남습니다. 잘못 접수한 AS 는 [AS 접수 취소]로 지워 주세요.';

  function asOverlayKeptText(data) {
    if (!data) return '';
    var count = data.as_overlay_kept ? 1 : 0;
    (Array.isArray(data.results) ? data.results : []).forEach(function (it) {
      if (it && it.as_overlay_kept) count += 1;
    });
    if (!count) return '';
    return (count > 1 ? 'AS 접수 중인 주문 ' + count + '건: ' : '') + AS_OVERLAY_KEPT_MSG;
  }

  // 정합 축(다른 탭 감지·멱등 키) 거부 코드. 사유를 적어도 뚫리지 않으므로 문구가 다르다.
  var REV_CONFLICT_CODES = [
    'REVISION_CONFLICT',
    'REVISION_ERROR',
    'PRECONDITION_REQUIRED',
    'IDEMPOTENCY_KEY_EXPIRED',
    'IDEMPOTENCY_KEY_CONFLICT'
  ];
  var REV_CONFLICT_MSG =
    '다른 탭/사용자가 이미 상태를 변경했습니다. 새로고침 후 다시 시도하세요.';

  // 코드가 아예 없는 옛 응답도 정합 축으로 본다(기존 문구 보존).
  function isRevConflictCode(code) {
    return !code || REV_CONFLICT_CODES.indexOf(code) !== -1;
  }

  // admin_override 는 ADMIN 전용이다 — canOverride() 는 MANAGER 까지 포함하므로 쓰지 않는다.
  function isAdminRole() {
    var ctl = window.FomsAdminOverride;
    if (ctl && typeof ctl.canOverride === 'function') {
      return !!ctl.canOverride();
    }
    return String(window.MY_ROLE || '').toUpperCase() === 'ADMIN';
  }

  // Q5(2차 묶음 2a-2): 생산 이후로 강제 변경할 때 도면이 수령 확정(CONFIRMED)이 아니면 경고 한 줄.
  // 문구는 서버 stage_override_drawing_warning(foms/services/orders/confirm_drawing_gate.py)과
  // 같은 글자다. 서버는 넘긴 순간의 도면 상태를 STAGE_OVERRIDE 기록에 남긴다(막지는 않는다).
  var DRAWING_STATUS_WORDS = { RETURNED: '수정 중', TRANSFERRED: '수령 전' };
  var PRODUCTION_AND_AFTER = { PRODUCTION: true, CONSTRUCTION: true, CS: true, COMPLETED: true };
  var DRAWING_UNKNOWN_WARNING =
    '도면이 확정되지 않은 주문이면 옛 도면으로 생산될 수 있어요. 고객컨펌 완료 여부를 먼저 확인하세요.';

  function drawingWarningText(status, to) {
    if (!PRODUCTION_AND_AFTER[String(to || '').trim()]) return '';
    if (status === null || status === undefined || status === '') return DRAWING_UNKNOWN_WARNING;
    var s = String(status).trim().toUpperCase();
    if (s === 'CONFIRMED') return '';
    var word = DRAWING_STATUS_WORDS[s] || '기록 없음';
    return '도면이 아직 확정되지 않았어요(지금 상태: ' + word + '). 옛 도면으로 생산될 수 있어요.';
  }

  // 한 건이면 그 주문의 여는 버튼(data-drawing-status, 서버 판정 정본 필터)에서 읽는다. 모르면 null.
  function resolveDrawingStatus(opts, orderIds) {
    if (opts && opts.drawingStatus !== undefined && opts.drawingStatus !== null) {
      return String(opts.drawingStatus);
    }
    if (!orderIds || orderIds.length !== 1) return null;
    var btns = document.querySelectorAll('[data-erp-stage-override-open][data-drawing-status]');
    for (var i = 0; i < btns.length; i += 1) {
      if (Number(btns[i].getAttribute('data-order-id')) === orderIds[0]) {
        return btns[i].getAttribute('data-drawing-status');
      }
    }
    return null;
  }

  function syncDrawingWarning(to) {
    var modalEl = document.getElementById('erpStageOverrideModal');
    var box = document.getElementById('erp-stage-override-drawing-warning');
    if (!modalEl || !box) return;
    var known = modalEl.getAttribute('data-drawing-known') === '1';
    var msg = drawingWarningText(known ? modalEl.getAttribute('data-drawing-status') : null, to);
    box.textContent = msg;
    box.classList.toggle('d-none', !msg);
  }

  var BLOCK_MSG =
    '단계 역행/건너뛰기는 「단계 강제 변경」에서 사유·확인 후 진행하세요.';

  var _guardLastOk = '';
  // 서버에 **저장된** 본공정 단계. override API 는 DB 값과 비교하므로, 폼 select 의
  // 미저장 미리보기(발주사·실측일 동기화가 앞당겨 표시)를 base 로 쓰면 서버가
  // "현재와 동일한 단계" 로 판정해 400 이 난다. 저장/재조회 때만 갱신한다.
  var _serverStage = '';

  function noteCurrentStage(code) {
    var next = String(code || '').trim();
    if (next) _guardLastOk = next;
  }

  /**
   * 서버에 저장된 단계를 기록한다(GET /structured · 저장 성공 · override 성공).
   * @param {string} code 저장된 단계 코드. 빈 값이면 무시(신규 draft 등).
   */
  function noteServerStage(code) {
    var next = String(code || '').trim();
    if (!next) return;
    _serverStage = next;
    _guardLastOk = next;
  }

  function forceMoveNotice(from, to) {
    var fromLabel = LABELS[from] || from || '현재 단계';
    var toLabel = LABELS[to] || to || '목표 단계';
    return (
      '「' + fromLabel + '」에서 「' + toLabel + '」(으)로는 바로 이동할 수 없습니다.\n' +
      '단계 강제 변경이 필요합니다.'
    );
  }

  function confirmForceMove(from, to) {
    return window.confirm(forceMoveNotice(from, to) + '\n계속할까요?');
  }

  function confirmForceMoveBulk(count, to) {
    var toLabel = LABELS[to] || to || '목표 단계';
    return window.confirm(
      '선택한 ' + count + '건은 「' + toLabel + '」(으)로 바로 이동할 수 없습니다.\n' +
      '단계 강제 변경이 필요합니다.\n계속할까요?'
    );
  }

  function formatFromStages(fromStages) {
    var seen = {};
    var labels = [];
    (fromStages || []).forEach(function (code) {
      var c = String(code || '').trim();
      if (!c || seen[c]) return;
      seen[c] = 1;
      labels.push((LABELS[c] || c) + ' (' + c + ')');
    });
    if (!labels.length) return '—';
    if (labels.length === 1) return labels[0];
    return '여러 단계: ' + labels.join(', ');
  }

  function rankOf(code) {
    var c = String(code || '').trim();
    return Object.prototype.hasOwnProperty.call(RANK, c) ? RANK[c] : -1;
  }

  function classifyMove(from, to) {
    var fr = rankOf(from);
    var tr = rankOf(to);
    if (!from || !to || String(from) === String(to)) return 'same';
    if (fr < 0 || tr < 0) return 'jump';
    if (tr < fr) return 'regress';
    if (tr === fr + 1) return 'advance';
    if (tr > fr + 1) return 'skip';
    return 'same';
  }

  var LOGISTICS_CODES = {
    MEASURED: 1,
    REGIONAL_MEASURED: 1,
    SCHEDULED: 1,
    SHIPPED_PENDING: 1,
    COMPLETED: 1,
    AS_RECEIVED: 1,
    AS_COMPLETED: 1,
    AS: 1,
    ON_HOLD: 1,
    DELETED: 1
  };

  function isLogisticsCode(code) {
    return !!LOGISTICS_CODES[String(code || '').trim()];
  }

  function needsOverride(from, to) {
    // 물류↔물류만 보드 confirm 경로. 메인→COMPLETED 등 ERP 폼 스킵은 계속 override.
    if (isLogisticsCode(from) && isLogisticsCode(to)) return false;
    var mode = classifyMove(from, to);
    return mode === 'regress' || mode === 'skip' || mode === 'jump';
  }

  function modeHint(mode) {
    if (mode === 'regress') return '역행 — 사유·확인 필수';
    if (mode === 'skip') return '단계 건너뛰기 — 사유·확인 필수';
    if (mode === 'advance') return '인접 전진 (일반 경로도 가능)';
    if (mode === 'jump') return '특수 이동 — 사유·확인 필수';
    return '';
  }

  function resolveOrderId(explicit) {
    if (explicit) return Number(explicit);
    var cfg = document.getElementById('erp-order-config');
    if (cfg && cfg.dataset.orderId) return Number(cfg.dataset.orderId);
    var card = document.querySelector('[data-erp-order-id]');
    if (card && card.getAttribute('data-erp-order-id')) {
      return Number(card.getAttribute('data-erp-order-id'));
    }
    return 0;
  }

  function canOverride() {
    var modal = document.getElementById('erpStageOverrideModal');
    if (modal && modal.getAttribute('data-can-stage-override') === '1') return true;
    var role = String(window.MY_ROLE || '').toUpperCase();
    return role === 'ADMIN' || role === 'MANAGER';
  }

  function currentStageFromUi() {
    var el = document.getElementById('erp-workflow-stage');
    if (el && el.value) return String(el.value).trim();
    return '';
  }

  // STATE-FORM-01 stale tab 방어: override 는 서버 mutation_version 을 If-Match 로 실어
  // 오래된 탭이 상태를 덮어쓰지 못하게 한다. 폼 GET/저장이 노출한 최신 버전을 재사용하고,
  // 알 수 없으면 헤더를 생략한다(서버는 precondition 없이 진행 — 하위호환).
  function currentMutationVersion() {
    var v = window.__erpLastMutationVersion;
    return typeof v === 'number' && isFinite(v) ? v : null;
  }

  function showError(msg) {
    var box = document.getElementById('erp-stage-override-error');
    if (!box) return;
    box.textContent = msg || '';
    box.classList.toggle('d-none', !msg);
  }

  // 열린 AS(접수 · 처리 중)가 이번 변경에 걸리는가 — 일괄은 'AS 주문도 함께' 체크, 주문 화면은 AS 배지(data-erp-as-status).
  function openAsInScope() {
    var includeAsRow = document.getElementById('erp-stage-override-include-as-row');
    if (includeAsRow && !includeAsRow.classList.contains('d-none')) {
      var includeAsEl = document.getElementById('erp-stage-override-include-as');
      return !!(includeAsEl && includeAsEl.checked);
    }
    return !!document.querySelector('[data-erp-as-status="AS_RECEIVED"], [data-erp-as-status="AS"]');
  }

  function syncModeHint() {
    var fromEl = document.getElementById('erp-stage-override-from');
    var toEl = document.getElementById('erp-stage-override-to');
    var hint = document.getElementById('erp-stage-override-mode-hint');
    if (!fromEl || !toEl || !hint) return;
    var from = fromEl.getAttribute('data-stage-code') || '';
    var to = toEl.value;
    var mode = classifyMove(from, to);
    var kind = adminTargetKind(to);
    hint.textContent = kind ? '' : modeHint(mode);
    syncDrawingWarning(kind ? '' : to);
    // AS·삭제를 고르면 무슨 일이 일어나는지 한 줄로 띄운다.
    var warn = document.getElementById('erp-stage-override-target-warning');
    if (warn) {
      var msg = '';
      if (kind === 'AS') msg = warn.getAttribute('data-warning-as') || '';
      else if (kind === 'DELETED') msg = warn.getAttribute('data-warning-deleted') || '';
      // 본공정 목표인데 열린 AS 가 걸려 있으면 단계만 옮기고 AS 표시는 남는다고 미리 알린다.
      else if (openAsInScope()) msg = warn.getAttribute('data-warning-as-kept') || '';
      warn.textContent = msg;
      warn.classList.toggle('d-none', !msg);
    }
  }

  var _pending = null;
  var _modalHideWired = false;

  function settlePendingCancel() {
    var pending = _pending;
    if (!pending) return;
    _pending = null;
    if (pending.opts && typeof pending.opts.onCancel === 'function') {
      try {
        pending.opts.onCancel();
      } catch (e) { /* ignore */ }
    }
    if (typeof pending.reject === 'function') {
      pending.reject(new Error('cancelled'));
    }
  }

  function openModal(opts) {
    opts = opts || {};
    if (!canOverride()) {
      window.alert(BLOCK_MSG);
      return Promise.reject(new Error('forbidden'));
    }
    var orderIds = [];
    if (opts.orderIds && opts.orderIds.length) {
      opts.orderIds.forEach(function (raw) {
        var n = Number(raw);
        if (n > 0) orderIds.push(n);
      });
    } else {
      var one = resolveOrderId(opts.orderId);
      if (one) orderIds = [one];
    }
    if (!orderIds.length) {
      window.alert('저장 후 주문번호가 생긴 뒤 단계 강제 변경을 사용할 수 있습니다.');
      return Promise.reject(new Error('no-order'));
    }
    var fromStages = (opts.fromStages && opts.fromStages.length)
      ? opts.fromStages
      : [String(opts.fromStage || currentStageFromUi() || '').trim()];
    var from = String(fromStages[0] || '').trim();
    var to = String(opts.toStage || '').trim();

    var fromEl = document.getElementById('erp-stage-override-from');
    var toEl = document.getElementById('erp-stage-override-to');
    var reasonEl = document.getElementById('erp-stage-override-reason');
    var confirmEl = document.getElementById('erp-stage-override-confirm');
    var bulkHint = document.getElementById('erp-stage-override-bulk-hint');
    var modalEl = document.getElementById('erpStageOverrideModal');
    if (!modalEl || !fromEl || !toEl) {
      window.alert('단계 강제 변경 UI를 찾을 수 없습니다.');
      return Promise.reject(new Error('no-ui'));
    }

    fromEl.textContent = formatFromStages(fromStages);
    fromEl.setAttribute('data-stage-code', from);
    if (to && Object.prototype.hasOwnProperty.call(RANK, to)) {
      toEl.value = to;
    }
    if (reasonEl) reasonEl.value = '';
    if (confirmEl) confirmEl.checked = false;
    if (bulkHint) {
      if (orderIds.length > 1) {
        bulkHint.textContent = '선택한 ' + orderIds.length + '건을 같은 사유로 일괄 변경합니다.';
        bulkHint.classList.remove('d-none');
      } else {
        bulkHint.textContent = '';
        bulkHint.classList.add('d-none');
      }
    }
    // AS 주문 포함 여부는 일괄 변경에서만 고른다.
    var includeAsRow = document.getElementById('erp-stage-override-include-as-row');
    var includeAsEl = document.getElementById('erp-stage-override-include-as');
    var isBulkOpen = !!opts.bulk || orderIds.length > 1;
    if (includeAsEl) includeAsEl.checked = false;
    if (includeAsRow) includeAsRow.classList.toggle('d-none', !isBulkOpen);
    var drawingStatus = isBulkOpen ? null : resolveDrawingStatus(opts, orderIds);
    modalEl.setAttribute('data-drawing-known', drawingStatus === null ? '0' : '1');
    modalEl.setAttribute('data-drawing-status', drawingStatus === null ? '' : drawingStatus);
    showError('');
    syncModeHint();

    return new Promise(function (resolve, reject) {
      // 이전 미완료 pending 있으면 취소로 정리(드롭다운 revert)
      settlePendingCancel();
      _pending = {
        orderId: orderIds[0],
        orderIds: orderIds,
        bulk: !!opts.bulk || orderIds.length > 1,
        resolve: resolve,
        reject: reject,
        opts: opts,
        fromStage: from,
        toStage: to
      };
      if (window.bootstrap && window.bootstrap.Modal) {
        window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
      } else {
        modalEl.classList.add('show');
        modalEl.style.display = 'block';
      }
    });
  }

  function closeModal() {
    var modalEl = document.getElementById('erpStageOverrideModal');
    if (!modalEl) return;
    if (window.bootstrap && window.bootstrap.Modal) {
      var inst = window.bootstrap.Modal.getInstance(modalEl);
      if (inst) inst.hide();
    } else {
      modalEl.classList.remove('show');
      modalEl.style.display = 'none';
      // bootstrap 없으면 hide 이벤트 없음 → 수동 정리 불필요(성공 시 _pending 이미 null)
    }
  }

  function submitOverride() {
    if (!_pending) return;
    var toEl = document.getElementById('erp-stage-override-to');
    var reasonEl = document.getElementById('erp-stage-override-reason');
    var confirmEl = document.getElementById('erp-stage-override-confirm');
    var to = toEl ? toEl.value : '';
    var reason = reasonEl ? String(reasonEl.value || '').trim() : '';
    var confirm = confirmEl ? confirmEl.checked : false;
    if (!to) {
      showError('목표 단계를 선택하세요.');
      return;
    }
    if (!reason) {
      showError('사유를 입력하세요.');
      return;
    }
    if (!confirm) {
      showError('확인 체크가 필요합니다.');
      return;
    }
    var orderIds = (_pending.orderIds && _pending.orderIds.length)
      ? _pending.orderIds
      : [_pending.orderId];
    var isBulk = !!_pending.bulk;
    var btn = document.getElementById('erp-stage-override-submit');
    if (btn) btn.disabled = true;
    showError('');

    var headers = {
      'Content-Type': 'application/json',
      'X-Requested-With': 'XMLHttpRequest'
    };
    if (!isBulk) {
      var ifMatch = currentMutationVersion();
      if (ifMatch !== null) headers['If-Match'] = String(ifMatch);
    }

    var url = isBulk
      ? '/api/orders/workflow/stage-override/bulk'
      : '/api/orders/' + orderIds[0] + '/workflow/stage-override';
    var body = isBulk
      ? { order_ids: orderIds, to_stage: to, reason: reason, confirm: true }
      : { to_stage: to, reason: reason, confirm: true };
    if (isBulk) {
      var includeAsBox = document.getElementById('erp-stage-override-include-as');
      body.include_as = !!(includeAsBox && includeAsBox.checked);
    }
    // AS·삭제 목표는 관리자 권한 축을 명시적으로 켠 요청만 받는다.
    // 완료 목표도 CS 게이트를 지나므로 **관리자일 때만** 같은 축을 켠다 —
    // 매니저 요청은 현행 그대로 409 로 막힌다.
    // 사유는 위 사유 칸을 그대로 쓴다(두 번 적게 하지 않는다).
    if (adminTargetKind(to) || (to === 'COMPLETED' && isAdminRole())) {
      body.admin_override = true;
      body.override_reason = reason;
    }

    // 거부 응답을 사람 말로 띄운다. 409 는 코드로 가른다 — REV 충돌 계열만 '다른 탭'
    // 문구이고, 게이트 코드(INVALID_STAGE 등)는 서버 문구를 그대로 보여야
    // 화면 잣대가 서버 잣대와 같아진다.
    function showFailure(res) {
      if (res.data && res.data.left_as_is) {  // 보류 창을 그냥 닫았다
        showError('');
        return;
      }
      var failCode = String((res.data && res.data.code) || '').trim();
      if (ERROR_MESSAGES[failCode]) {
        showError(ERROR_MESSAGES[failCode]);
        return;
      }
      if (res.status === 409 && isRevConflictCode(failCode)) {
        showError(REV_CONFLICT_MSG);
        return;
      }
      showError((res.data && (res.data.error || res.data.message)) || '변경 실패');
    }

    function applySuccess(payload) {
      // 최신 mutation_version 을 갱신해 다음 override/저장이 stale 되지 않게 한다.
      if (payload.data && typeof payload.data.mutation_version === 'number') {
        window.__erpLastMutationVersion = payload.data.mutation_version;
      }
      // AS·삭제 목표는 본공정 단계를 옮기지 않는다 — 폼 select 를 덮으면 화면이 거짓말한다.
      if (!adminTargetKind(to)) {
        var stageEl = document.getElementById('erp-workflow-stage');
        if (stageEl) stageEl.value = to;
        noteServerStage(to);
        if (window.__erpLastStructuredData && typeof window.__erpLastStructuredData === 'object') {
          window.__erpLastStructuredData.workflow =
            window.__erpLastStructuredData.workflow || {};
          window.__erpLastStructuredData.workflow.stage = to;
        }
      }
      // AS 접수/완료 주문은 일괄 강제 변경에서 제외된다(AS 대시보드 증발 방지).
      var skippedAs = (payload.data && payload.data.skipped_as) || [];
      if (skippedAs.length) {
        alert('AS 상태라 제외한 주문 ' + skippedAs.length + '건: '
          + skippedAs.map(function (it) { return '#' + it.order_id; }).join(', ')
          + '\n' + (payload.data.warning || ''));
      }
      // 단계는 옮겼지만 AS 표시는 남았다 — 지워진 줄 알고 넘어가지 않게 알린다.
      var keptText = asOverlayKeptText(payload.data);
      if (keptText) alert(keptText);
      var pending = _pending;
      _pending = null; // hide.bs.modal 이 cancel로 취급하지 않도록 선제 클리어
      closeModal();
      if (pending && pending.resolve) pending.resolve(payload);
      if (pending && pending.opts && typeof pending.opts.onSuccess === 'function') {
        pending.opts.onSuccess(payload);
      } else if (!pending || !pending.opts || !pending.opts.skipReload) {
        window.location.reload();
      }
    }

    function postOnce() {
      return fetch(url, {
        method: 'POST',
        headers: headers,
        body: JSON.stringify(body)
      }).then(function (r) {
        return r.json().then(function (data) {
          return { ok: r.ok, status: r.status, data: data };
        });
      });
    }

    // 남은 제품이 있어 막혔다 — 막힌 주문 목록(일괄)이나 서버 글(단건)을 보여 주고, 확인을 받으면
    // 남은 제품을 찍고 다시 보낸다. 동의한 사람이 어느 주문의 무엇을 찍는지 다 보게 한다(검수 E2-2).
    function resendClosingItems(res) {
      var msg = closeItemsText(res.data);
      if (!window.confirm((msg ? msg + '\n\n' : '') + CLOSE_ITEMS_CONFIRM)) {
        showFailure(res);
        return null;
      }
      body.close_remaining_items = true;
      return postOnce().then(function (again) {
        if (again.data && again.data.success) {
          applySuccess(again.data);
          return;
        }
        showFailure(again);
      });
    }

    postOnce()
      .then(function (res) {
        if (res.data && res.data.success) {
          applySuccess(res.data);
          return null;
        }
        var failCode = String((res.data && res.data.code) || '').trim();
        if (res.status === 409 && failCode === ITEMS_OPEN_CODE && !body.close_remaining_items) {
          return resendClosingItems(res);
        }
        // 게이트에 막힌 관리자는 공통 컨트롤러가 사유를 받아 딱 한 번 다시 보낸다.
        var ctl = window.FomsAdminOverride;
        if (!ctl || typeof ctl.retry !== 'function') {
          // 컨트롤러가 없는 화면은 원래 오류를 그대로 띄운다(무음 실패 금지).
          showFailure(res);
          return null;
        }
        return ctl.retry({
          url: url,
          method: 'POST',
          headers: headers,
          body: body,
          code: String((res.data && res.data.code) || '').trim(),
          message: (res.data && (res.data.message || res.data.error)) || ''
        }).then(function (out) {
          if (!out || !out.retried) {
            showFailure(res);
            return;
          }
          if (out.ok) {
            applySuccess(out.data);
            return;
          }
          showFailure({ status: out.status, data: out.data });
        });
      })
      .catch(function () {
        showError('서버 통신 오류');
      })
      .finally(function () {
        if (btn) btn.disabled = false;
      });
  }

  function wireUi() {
    var openBtns = document.querySelectorAll('[data-erp-stage-override-open]');
    openBtns.forEach(function (btn) {
      if (btn.getAttribute('data-bound') === '1') return;
      btn.setAttribute('data-bound', '1');
      if (!canOverride()) {
        btn.classList.add('d-none');
        return;
      }
      btn.classList.remove('d-none');
      btn.addEventListener('click', function () {
        openModal({
          orderId: btn.getAttribute('data-order-id') || null,
          drawingStatus: btn.getAttribute('data-drawing-status')
        });
      });
    });

    var toEl = document.getElementById('erp-stage-override-to');
    if (toEl && toEl.getAttribute('data-bound') !== '1') {
      toEl.setAttribute('data-bound', '1');
      toEl.addEventListener('change', syncModeHint);
    }
    var includeAsBox = document.getElementById('erp-stage-override-include-as');
    if (includeAsBox && includeAsBox.getAttribute('data-bound') !== '1') {
      includeAsBox.setAttribute('data-bound', '1');
      includeAsBox.addEventListener('change', syncModeHint);
    }
    var submit = document.getElementById('erp-stage-override-submit');
    if (submit && submit.getAttribute('data-bound') !== '1') {
      submit.setAttribute('data-bound', '1');
      submit.addEventListener('click', submitOverride);
    }

    var modalEl = document.getElementById('erpStageOverrideModal');
    if (modalEl && !_modalHideWired) {
      _modalHideWired = true;
      // 취소/ESC/배경 클릭 → pending 정리 + 드롭다운 원복(onCancel/onDone false)
      modalEl.addEventListener('hide.bs.modal', function () {
        if (_pending) settlePendingCancel();
      });
    }

    var stageEl = document.getElementById('erp-workflow-stage');
    if (stageEl && stageEl.getAttribute('data-override-guard') !== '1') {
      stageEl.setAttribute('data-override-guard', '1');
      _guardLastOk = stageEl.value;
      stageEl.addEventListener('focus', function () {
        _guardLastOk = stageEl.value;
      });
      stageEl.addEventListener('change', function () {
        var saved = String(_serverStage || '').trim();
        var from = saved || _guardLastOk || stageEl.value;
        var next = stageEl.value;
        // AS 경로는 기존 asReceiveModal 이 담당
        if (next === 'AS_RECEIVED' || next === 'AS_COMPLETED' || next === 'AS') {
          _guardLastOk = next;
          return;
        }
        // 저장된 단계로 되돌리는 선택은 서버 상태 변경이 아니다(미저장 미리보기 취소).
        // 여기서 override API 를 부르면 서버가 same 으로 400 을 던진다.
        if (saved && next === saved) {
          _guardLastOk = next;
          return;
        }
        if (needsOverride(from, next)) {
          stageEl.value = from;
          if (!canOverride()) {
            window.alert(forceMoveNotice(from, next) + '\n관리자만 강제 변경할 수 있습니다.');
            return;
          }
          if (!confirmForceMove(from, next)) {
            return;
          }
          openModal({ fromStage: from, toStage: next, skipReload: false });
          return;
        }
        _guardLastOk = next;
      });
    }
  }

  /**
   * 대시보드 status-dropdown 용: 역행/스킵이면 override 모달, 아니면 false.
   * @returns {boolean} true면 호출측이 일반 update_order_status 를 건너뛴다.
   */
  function interceptStatusChange(orderId, fromStatus, toStatus, onDone) {
    if (!needsOverride(fromStatus, toStatus)) return false;
    if (!canOverride()) {
      window.alert(forceMoveNotice(fromStatus, toStatus) + '\n관리자만 강제 변경할 수 있습니다.');
      if (typeof onDone === 'function') onDone(false);
      return true;
    }
    if (!confirmForceMove(fromStatus, toStatus)) {
      if (typeof onDone === 'function') onDone(false);
      return true;
    }
    openModal({
      orderId: orderId,
      fromStage: fromStatus,
      toStage: toStatus,
      skipReload: true,
      onSuccess: function () {
        if (typeof onDone === 'function') onDone(true);
        else window.location.reload();
      },
      onCancel: function () {
        if (typeof onDone === 'function') onDone(false);
      }
    }).catch(function (err) {
      // hide.bs.modal 취소는 onCancel 으로 이미 처리. 그 외 early reject 만.
      if (err && String(err.message || '') === 'cancelled') return;
      if (typeof onDone === 'function') onDone(false);
    });
    return true;
  }

  /**
   * 그리드 일괄 적용: 역행/스킵 대상은 강제 변경 모달, 인접 전진은 호출측 bulk_update.
   * @returns {boolean} true면 호출측이 일반 bulk_update 를 건너뛴다.
   */
  function interceptBulkStatusChange(items, toStatus, handlers) {
    handlers = handlers || {};
    var to = String(toStatus || '').trim();
    if (!to || !Object.prototype.hasOwnProperty.call(RANK, to)) return false;
    var list = Array.isArray(items) ? items : [];
    var overrideItems = [];
    var normalIds = [];
    list.forEach(function (it) {
      var id = it && it.orderId != null ? String(it.orderId) : '';
      if (!id) return;
      var from = String((it && it.fromStage) || '').trim();
      if (!from || needsOverride(from, to)) overrideItems.push(it);
      else normalIds.push(id);
    });
    if (!overrideItems.length) return false;

    function done(ok) {
      if (typeof handlers.onDone === 'function') handlers.onDone(ok);
    }

    if (!canOverride()) {
      window.alert(forceMoveNotice(overrideItems[0].fromStage, to) + '\n관리자만 강제 변경할 수 있습니다.');
      done(false);
      return true;
    }
    if (!confirmForceMoveBulk(overrideItems.length, to)) {
      done(false);
      return true;
    }
    var overrideIds = overrideItems.map(function (it) { return it.orderId; });
    var fromStages = overrideItems.map(function (it) { return it.fromStage; });
    openModal({
      orderIds: overrideIds,
      fromStages: fromStages,
      toStage: to,
      bulk: true,
      skipReload: true,
      onSuccess: function () {
        if (normalIds.length && typeof handlers.applyNormal === 'function') {
          handlers.applyNormal(normalIds);
        } else {
          done(true);
          window.location.reload();
        }
      },
      onCancel: function () {
        done(false);
      }
    }).catch(function (err) {
      if (err && String(err.message || '') === 'cancelled') return;
      done(false);
    });
    return true;
  }

  window.FOMS_STAGE_OVERRIDE = {
    RANK: RANK,
    LABELS: LABELS,
    BLOCK_MSG: BLOCK_MSG,
    classifyMove: classifyMove,
    needsOverride: needsOverride,
    canOverride: canOverride,
    openModal: openModal,
    interceptStatusChange: interceptStatusChange,
    interceptBulkStatusChange: interceptBulkStatusChange,
    noteCurrentStage: noteCurrentStage,
    noteServerStage: noteServerStage,
    confirmForceMove: confirmForceMove,
    drawingWarningText: drawingWarningText,
    asOverlayKeptText: asOverlayKeptText,
    closeItemsText: closeItemsText,
    wireUi: wireUi
  };

  function boot() {
    wireUi();
  }

  if (!window.__FOMS_STAGE_OVERRIDE_BOUND) {
    window.__FOMS_STAGE_OVERRIDE_BOUND = true;
    document.addEventListener('DOMContentLoaded', boot);
    document.addEventListener('foms:main-content-swapped', boot);
    document.addEventListener('foms:erp-shell-fragment-swapped', boot);
  }
  boot();
})();
