/*
 * 시공 대시보드 인라인 스크립트 외부화 (2026-08-11).
 * 예전엔 construction/partials/scripts.html 이 이 코드를 프래그먼트 HTML 안에
 * 통째로 실어 탭 전환마다 재전송했다(프래그먼트 raw 1.27MB 중 인라인 script 327KB).
 * erp-shell 의 activateScripts 는 src 스크립트도 노드 교체로 재실행하므로
 * (static/js/runtime/erp-shell.js), "swap 마다 재실행" 계약은 그대로 유지된다.
 * 서버 값(use_direct_upload)만 body 의 data-* 로 받는다.
 */
  // ═══════════════════════════════════════════════════════════════
  // Zone 1: 유틸리티 및 전역 설정
  // ═══════════════════════════════════════════════════════════════

  function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function esc(v) {
    if (v == null) return '';
    return String(escapeHtml(v)).replace(/`/g, '\\`').replace(/\$/g, '\\$');
  }

  function escAttr(s) {
    return String(s || '').replace(/'/g, "\\'");
  }

  function formatScheduleDateTimeDisplay(dateStr, timeStr) {
    const d = dateStr != null ? String(dateStr).trim() : '';
    const t = timeStr != null ? String(timeStr).trim() : '';
    if (!d || d === '-') return '-';
    return t ? d + ' ' + t : d;
  }

  function safeJsonParse(val, fb) {
    try {
      var s = String(val || '').trim();
      if (!s) return fb || {};
      var o = JSON.parse(s);
      return (o && typeof o === 'object' && !Array.isArray(o)) ? o : (fb || {});
    } catch (_) {
      return fb || {};
    }
  }

  var _cfg = document.getElementById('erp-dashboard-config');
  var CURRENT_USER_ID = _cfg ? (parseInt(_cfg.getAttribute('data-current-user-id'), 10) || null) : null;

  async function safeJsonFetch(url, fallback) {
    const r = await fetch(url);
    const ct = r.headers.get('content-type') || '';
    if (!r.ok || !ct.includes('application/json')) {
      if (!r.ok) console.warn('Order detail API non-OK:', url, r.status);
      return fallback;
    }
    try {
      return await r.json();
    } catch (e) {
      console.error('JSON parse error for', url, e);
      return fallback;
    }
  }

  var __orderDetailPayloadCache = {};

  /**
   * 상세 payload를 경량 JSON API에서 lazy fetch (첫 오픈 1회만 요청, 이후 메모리 캐시).
   * 서버 fragment에 50행분 payload를 선적재하던 것을 제거하고, 패널을 열 때만 가져온다.
   * 반환 shape는 기존 preload와 동일({success, structured_data, role_assignees}).
   */
  async function fetchOrderDetailPayload(orderId) {
    if (__orderDetailPayloadCache[orderId]) {
      return __orderDetailPayloadCache[orderId];
    }
    const payload = await safeJsonFetch(`/api/orders/${orderId}/detail-payload`, null);
    if (payload && payload.success) {
      __orderDetailPayloadCache[orderId] = payload;
    }
    return payload;
  }

  async function patchConstructionDetailAttachments(orderId, gen) {
    const container = document.getElementById(`order-detail-content-${orderId}`);
    if (!container || !container.isConnected) return;

    try {
      const attachments = await safeJsonFetch(`/api/orders/${orderId}/attachments`, { success: false, attachments: [] });
      if (__constructionDetailLoadGen[orderId] !== gen) return;
      if (!container.isConnected) return;

      const aList = parseAttachmentsPayload(attachments);
      __attachmentsCache[orderId] = aList;
      __attachmentsCacheAt[orderId] = Date.now();

      const countEl = document.getElementById(`order-detail-attachments-count-${orderId}`);
      const slotEl = document.getElementById(`order-detail-attachments-slot-${orderId}`);
      if (countEl && countEl.isConnected) countEl.textContent = `${aList.length}개`;
      if (slotEl && slotEl.isConnected) {
        slotEl.innerHTML = aList.length > 0 ? buildMainAttachThumbsHtml(orderId, aList) : '<div class="text-muted small mt-2">첨부 없음</div>';
      }

      container.dataset.loaded = '1';
      container.dataset.attachPhase = 'done';
      delete container.dataset.shellLoaded;
      delete container.dataset.attachError;
    } catch (e) {
      if (__constructionDetailLoadGen[orderId] !== gen) return;
      console.warn('construction 첨부 로드 실패:', orderId, e);
      const slotEl = document.getElementById(`order-detail-attachments-slot-${orderId}`);
      if (slotEl && slotEl.isConnected) {
        slotEl.innerHTML = '<div class="text-danger small">첨부를 불러오지 못했습니다. 다시 펼쳐 재시도할 수 있습니다.</div>';
      }
      container.dataset.attachPhase = 'error';
      container.dataset.attachError = '1';
    }
  }

  var __selectedOrderId = null;
  var __attachmentsCache = {};
  var __attachmentsCacheAt = {};
  var __constructionDetailLoadGen = {};
  var __currentAttachmentList = [];
  var __currentAttachmentIndex = 0;
  var __activeAttachmentCategory = 'measurement';
  var __attachmentsByCategory = {
    measurement: [],
    drawing: [],
    construction: [],
    as: []
  };

  function invalidateConstructionOrderDetailAttachments(orderId) {
    if (!orderId || typeof window.invalidateOrderDetailRuntimeState !== 'function') return;
    window.invalidateOrderDetailRuntimeState(orderId, {
      cache: __attachmentsCache,
      cacheAt: __attachmentsCacheAt,
      loadGen: __constructionDetailLoadGen,
      containerPrefix: 'order-detail-content-'
    });
  }
  window.invalidateConstructionOrderDetailAttachments = invalidateConstructionOrderDetailAttachments;

  // ═══════════════════════════════════════════════════════════════
  // Zone 2: 첨부파일 뷰어 및 줌
  // ═══════════════════════════════════════════════════════════════

  var ATTACHMENT_CATEGORY_META = {
    measurement: { label: '실측', icon: 'fa-ruler-combined' },
    drawing: { label: '도면', icon: 'fa-drafting-compass' },
    construction: { label: '시공', icon: 'fa-hammer' },
    as: { label: 'AS', icon: 'fa-wrench' },
    // 생산 도면 펜 기록(설계서 2026-11-28 §5) — 그림이 있을 때만 탭이 생긴다(없으면 탭 넷 그대로)
    production: { label: '생산', icon: 'fa-pen-nib' }
  };

  function normalizeAttachmentCategory(category) {
    const c = String(category || '').trim().toLowerCase();
    if (c === 'drawing' || c === 'construction' || c === 'as' || c === 'production') return c;
    return 'measurement';
  }

  function attachmentCanDelete(a) {
    return !!(a && a.can_delete === true);
  }

  function getAttachmentCategoryLabel(category) {
    const key = normalizeAttachmentCategory(category);
    return (ATTACHMENT_CATEGORY_META[key] || ATTACHMENT_CATEGORY_META.measurement).label;
  }

  function renderAttachmentCategoryTabs() {
    const tabsEl = document.getElementById('erp-attachments-category-tabs');
    if (!tabsEl) return;
    const keys = ['measurement', 'drawing', 'construction', 'as', 'production']
      .filter((key) => key !== 'production' || (__attachmentsByCategory.production || []).length);
    tabsEl.innerHTML = keys.map((key) => {
      const meta = ATTACHMENT_CATEGORY_META[key];
      const count = (__attachmentsByCategory[key] || []).length;
      const isActive = key === __activeAttachmentCategory;
      const activeCls = isActive ? 'btn-primary' : 'btn-outline-primary';
      return `
<button type="button" class="btn btn-sm ${activeCls}" onclick="selectAttachmentCategory('${key}')">
  <i class="fas ${meta.icon}"></i> ${meta.label}
  <span class="badge ${isActive ? 'bg-light text-dark' : 'bg-primary text-white'} ms-1">${count}</span>
</button>
`;
    }).join('');
  }

  function renderAttachmentCategoryGallery() {
    const galleryEl = document.getElementById('erp-attachments-category-gallery');
    if (!galleryEl) return;
    const list = __attachmentsByCategory[__activeAttachmentCategory] || [];
    if (!list.length) {
      galleryEl.innerHTML = `
<div class="col-12">
  <div class="text-muted small p-3 border rounded bg-light">
    ${getAttachmentCategoryLabel(__activeAttachmentCategory)} 카테고리에 첨부 파일이 없습니다.
  </div>
</div>
`;
      return;
    }

    galleryEl.innerHTML = list.map((a, index) => {
      const name = esc(a.filename || '');
      const type = a.file_type || 'file';
      // 카드 칸(높이 180 · col-md-4) = 640 중간 크기 그림(mid_url, SPEC 2026-11-20-mid-size-image). 누르면 view_url 원본.
      const thumb = esc(a.mid_url || a.thumbnail_view_url || a.view_url || '#');
      const viewUrl = esc(a.view_url || '#');
      const downloadUrl = esc(a.download_url || '#');

      const mediaHtml = (type === 'video')
        ? `<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
  <video src="${viewUrl}" controls preload="metadata" style="width:100%;height:100%;"></video>
</div>`
        : `<img src="${thumb}" alt="${name}" class="img-fluid rounded"
  style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;"
  onclick="openAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `)">`;

      return `
<div class="col-md-4 col-sm-6 col-12">
  <div class="card h-100">
    <div class="card-body p-2">
      ${mediaHtml}
      <div class="d-flex justify-content-between align-items-center mt-2">
        <div class="small text-truncate" title="${name}" style="max-width: 70%;">${name}</div>
        <div class="btn-group btn-group-sm">
          <button class="btn btn-outline-secondary" type="button" title="미리보기"
            onclick="openAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `)">
            <i class="fas fa-eye"></i>
          </button>
          <a class="btn btn-outline-primary" href="${downloadUrl}" title="다운로드" target="_blank" rel="noopener">
            <i class="fas fa-download"></i>
          </a>
          ${attachmentCanDelete(a) ? `
          <button class="btn btn-outline-danger" type="button" title="삭제"
            onclick="deleteAttachmentFromCategory('${__activeAttachmentCategory}', ` + index + `, '${a.id}')">
            <i class="fas fa-trash"></i>
          </button>` : ''}
        </div>
      </div>
    </div>
  </div>
</div>
`;
    }).join('');
  }

  function selectAttachmentCategory(category) {
    __activeAttachmentCategory = normalizeAttachmentCategory(category);
    renderAttachmentCategoryTabs();
    renderAttachmentCategoryGallery();
  }

  function openAttachmentFromCategory(category, index) {
    const key = normalizeAttachmentCategory(category);
    const list = __attachmentsByCategory[key] || [];
    if (!list.length) return;
    __activeAttachmentCategory = key;
    __currentAttachmentList = list;
    showAttachmentAtIndex(index);
  }

  async function deleteAttachmentFromCategory(category, index, attachmentId) {
    const orderId = __selectedOrderId;
    const key = normalizeAttachmentCategory(category);
    const list = __attachmentsByCategory[key] || [];
    const attachment = list[index] || {};
    const id = attachmentId || attachment.id;
    if (!orderId || !id) return;
    if (!attachmentCanDelete(attachment)) {
      alert('첨부파일 삭제 권한이 없습니다.');
      return;
    }
    if (!confirm('첨부 파일을 삭제하시겠습니까?')) return;
    try {
      const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(id), {
        method: 'DELETE'
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        alert((data && data.message) || '첨부 파일 삭제에 실패했습니다.');
        return;
      }
      invalidateConstructionOrderDetailAttachments(orderId);
      await openAttachmentsPreview(orderId, key);
    } catch (err) {
      console.error('Attachment delete error:', err);
      alert('첨부 파일 삭제 중 오류가 발생했습니다.');
    }
  }
  window.deleteAttachmentFromCategory = deleteAttachmentFromCategory;

  async function openAttachmentsPreview(orderId, initialCategory = 'measurement') {
    try {
      __selectedOrderId = orderId;
      let aList = null;
      if (__attachmentsCache[orderId]) {
        aList = __attachmentsCache[orderId];
        } else {
          const res = await fetch(`/api/orders/${orderId}/attachments`);
          const data = await res.json();
          aList = (data && data.attachments) || [];
          __attachmentsCache[orderId] = aList;
          __attachmentsCacheAt[orderId] = Date.now();
        }

      if (aList.length > 0) {
        __attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
        aList.forEach((a) => {
          const key = normalizeAttachmentCategory(a.category);
          const normalized = Object.assign({}, a, { category: key });
          if (!__attachmentsByCategory[key]) __attachmentsByCategory[key] = [];
          __attachmentsByCategory[key].push(normalized);
        });

        let targetCategory = normalizeAttachmentCategory(initialCategory);
        const targetList = __attachmentsByCategory[targetCategory] || [];
        if (!targetList.length) {
          if (__attachmentsByCategory.drawing.length) targetCategory = 'drawing';
          else if (__attachmentsByCategory.measurement.length) targetCategory = 'measurement';
          else if (__attachmentsByCategory.construction.length) targetCategory = 'construction';
        }
        __activeAttachmentCategory = targetCategory;

        renderAttachmentCategoryTabs();
        renderAttachmentCategoryGallery();
        const modalEl = document.getElementById('erpAttachmentsCategoryModal');
        if (modalEl) {
          const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
          modal.show();
        }
      } else {
        alert('첨부 파일이 없습니다.');
      }
    } catch (err) {
      console.error('첨부 파일 로드 실패:', err);
      alert('첨부 파일을 불러올 수 없습니다.');
    }
  }

  function showAttachmentAtIndex(index) {
    if (!__currentAttachmentList || index < 0 || index >= __currentAttachmentList.length) {
      return;
    }
    __currentAttachmentIndex = index;
    const a = __currentAttachmentList[index];
    if (typeof window.fomsOpenAttachmentPreviewFromRecord === 'function') {
      window.fomsOpenAttachmentPreviewFromRecord(a, __currentAttachmentList, index);
      return;
    }
    if (window.GlobalImageViewer) {
      window.GlobalImageViewer.open(__currentAttachmentList, index);
    } else {
      console.error('GlobalImageViewer not found');
      alert('이미지 뷰어를 불러올 수 없습니다.');
    }
  }

  // ═══════════════════════════════════════════════════════════════
  // Zone 3: 공통 업로드 엔진
  // ═══════════════════════════════════════════════════════════════

  async function executeBatchUpload(orderId, files, category, ui) {
    const { statusEl, progressWrap, progressBar } = ui;
    const totalFiles = files.length;
    if (statusEl) statusEl.textContent = `이미지 최적화 중... (0/${totalFiles})`;
    if (progressWrap) progressWrap.classList.remove('d-none');
    if (progressBar) { progressBar.style.width = '0%'; progressBar.textContent = '0%'; }

    // 서버 플래그는 설정 마운트의 data-* 로 받는다(외부 .js 는 Jinja 보간 불가).
    // 마운트는 scripts.html 이 이 스크립트 바로 앞에 렌더한다(swap 마다 갱신).
    const _cfgEl = document.getElementById('foms-construction-config');
    const isDirectUploadEnabled =
      !!_cfgEl && _cfgEl.getAttribute('data-foms-direct-upload') === 'true';
    const result = await window.fomsUploadOrderAttachmentsBatch({
      orderId: orderId,
      files: Array.from(files || []),
      folder: `orders/${orderId}/attachments`,
      category: category,
      useDirectUpload: isDirectUploadEnabled,
      onPrepareProgress: function (info) {
        if (statusEl) statusEl.textContent = `이미지 최적화 중... (${info.done}/${info.total})`;
      },
      onUploadProgress: function (info) {
        const pct = Math.round((info.done / totalFiles) * 100);
        if (progressBar) { progressBar.style.width = pct + '%'; progressBar.textContent = pct + '%'; }
        if (statusEl) statusEl.textContent = `업로드 중... (${Math.round(info.done)}/${info.total})`;
      }
    });

    return { ok: result.ok, total: result.total };
  }

  // ═══════════════════════════════════════════════════════════════
  // Zone 4: 시공 / AS 비즈니스 로직
  // ═══════════════════════════════════════════════════════════════

  /**
   * 업무 게이트 거부를 공용 관리자 강제 진행 컨트롤러에 넘긴다.
   * 컨트롤러가 없거나 관리자가 아니면 null 을 돌려주고, 호출부가 원래 오류를 그대로 띄운다.
   * 시공 완료 증빙 거부(400)는 서버가 code 를 주지 않으므로 호출부가 EVIDENCE_MISSING 을 직접 넘긴다.
   */
  async function askAdminOverride(url, body, data, fallbackCode) {
    const ctl = window.FomsAdminOverride;
    if (!ctl || typeof ctl.retry !== 'function') return null;
    return ctl.retry({
      url: url,
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body || {},
      code: (data && data.code) || fallbackCode || '',
      message: (data && (data.message || data.error)) || ''
    });
  }

  async function startConstruction(orderId) {
    if (!confirm('시공을 시작하시겠습니까? (로그가 기록됩니다)')) return;
    try {
      const res = await fetch(`/api/orders/${orderId}/construction/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      let data = await res.json();
      if (!data.success) {
        const again = await askAdminOverride(`/api/orders/${orderId}/construction/start`, {}, data);
        if (again && again.data) data = again.data;
      }
      if (data && data.success) {
        alert(data.message);
        window.location.reload();
      } else {
        alert('오류: ' + ((data && (data.message || data.error)) || '시공 시작에 실패했습니다.'));
      }
    } catch (err) {
      console.error('Construction start error:', err);
      alert('처리 중 오류가 발생했습니다.');
    }
  }

  // B5 완료 게이트(400)의 missing 코드 → 사람 말. 서버는 코드만 주고, 사람 말은 화면 몫이다.
  var CONSTRUCTION_GATE_MISSING_LABELS = {
    after: '완료 사진 2장',
    signature: '고객 서명'
  };

  function describeCompleteGateMissing(data) {
    const missing = (data && data.data && Array.isArray(data.data.missing)) ? data.data.missing : [];
    if (!missing.length) return '';
    const words = missing.map(function (key) {
      return CONSTRUCTION_GATE_MISSING_LABELS[key] || String(key);
    });
    return words.join(', ') + '이 필요합니다';
  }

  // 남은 시공 한 줄 — 서버가 줄 · 카드 뿌리에 실어 준 글(data-remaining-construction)을 그대로 읽는다.
  function remainingConstructionNote(orderId) {
    const src = document.querySelector('[data-remaining-construction][data-order-id="' + orderId + '"]');
    return src ? (src.getAttribute('data-remaining-construction') || '') : '';
  }

  function completeConstruction(orderId) {
    const orderIdInput = document.getElementById('erp-cons-complete-order-id');
    if (orderIdInput) orderIdInput.value = orderId;
    const remainingEl = document.getElementById('erp-cons-complete-remaining');
    if (remainingEl) {
      const remaining = remainingConstructionNote(orderId);
      remainingEl.textContent = remaining;
      remainingEl.classList.toggle('d-none', !remaining);
    }
    const fileInput = document.getElementById('erp-cons-complete-input');
    if (fileInput) fileInput.value = '';
    const statusEl = document.getElementById('erp-cons-complete-status');
    if (statusEl) statusEl.innerHTML = '';
    const progressWrap = document.getElementById('erp-cons-complete-progress');
    if (progressWrap) progressWrap.classList.add('d-none');
    const modalEl = document.getElementById('erpConstructionCompleteModal');
    mountCompleteVisitItems(modalEl, orderId);
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  // 나눠 시공(2단계): 완료 창에 "오늘 끝낸 제품" 체크 목록 · 단추 글 · 끔(foms-visit-items.js). 나눠 시공이 아니면 그대로.
  // 남은 제품이 남는 선택이면 머리 글 "(상태가 완료(AS대기)로 변경됩니다)" 를 "주문은 지금 단계에 그대로 남아요" 로 바꾼다.
  var COMPLETE_BTN_HTML = '<i class="fas fa-check"></i> 완료 처리';
  var COMPLETE_LEAD_KEEP = '오늘 끝낸 제품만 시공 끝으로 남기고, 주문은 지금 단계에 그대로 남아요.';
  function refreshCompleteBtnLabel(modalEl) {
    const btn = document.getElementById('erp-cons-complete-btn');
    const api = window.FomsVisitItems;
    if (!btn || !api) return;
    const label = api.buttonLabel(modalEl, '');
    if (label) btn.textContent = label;
    else btn.innerHTML = COMPLETE_BTN_HTML;
    // 보내는 중(data-busy)이면 켜지 않는다 — 늦게 온 목록 응답이 단추를 다시 켜 두 번 보내지 않게.
    btn.disabled = btn.hasAttribute('data-busy') || api.blocked(modalEl);
    const lead = modalEl ? modalEl.querySelector('[data-cons-complete-lead]') : null;
    if (lead) {
      if (!lead.hasAttribute('data-lead-text')) lead.setAttribute('data-lead-text', lead.textContent);
      lead.textContent = api.leavesRemaining(modalEl) ? COMPLETE_LEAD_KEEP : lead.getAttribute('data-lead-text');
    }
  }

  // 완료 요청이 끝나 다시 누를 수 있게 한다 — 목록이 막는 경우(읽는 중 · 못 읽음 · 0개)는 다시 끈다.
  function releaseCompleteBtn() {
    const btn = document.getElementById('erp-cons-complete-btn');
    if (!btn) return;
    btn.removeAttribute('data-busy');
    btn.disabled = false;
    refreshCompleteBtnLabel(document.getElementById('erpConstructionCompleteModal'));
  }

  function mountCompleteVisitItems(modalEl, orderId) {
    const api = window.FomsVisitItems;
    if (!api || !modalEl) return;
    api.remove(modalEl);
    refreshCompleteBtnLabel(modalEl);
    api.mount(modalEl, function () { return document.getElementById('erp-cons-complete-remaining'); }, orderId,
      function () {
        const idEl = document.getElementById('erp-cons-complete-order-id');
        return !!idEl && idEl.value === String(orderId);
      },
      function () { refreshCompleteBtnLabel(modalEl); });
  }

  // 시공 불가 사유 4종(서버 화이트리스트와 같은 코드·순서).
  var CONSTRUCTION_FAIL_REASONS = [
    { code: 'drawing_error', label: '도면 오류' },
    { code: 'measurement_error', label: '실측 오류' },
    { code: 'product_defect', label: '제품 불량' },
    { code: 'site_issue', label: '현장 문제' }
  ];

  // 시공 불가 — 모바일·v3 카드의 data-action="constructionFail" 위임이 window 에서
  // 이 이름을 찾으므로 최상위 함수 선언이어야 한다. 사유는 window.prompt 가 아니라
  // 공용 바텀시트(FomsReasonSheet)로 받는다(라디오 4종 + 상세).
  function constructionFail(orderId) {
    if (!orderId) return;
    if (!window.FomsReasonSheet) {
      alert('사유 입력 창을 불러오지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.');
      return;
    }
    window.FomsReasonSheet.open({
      title: '시공 불가 처리',
      actionLabel: '시공 불가',
      reasons: CONSTRUCTION_FAIL_REASONS,
      detailLabel: '상세 사유 (선택)',
      onSubmit: function (reason, detail) {
        submitConstructionFail(orderId, reason, detail);
      }
    });
  }

  async function submitConstructionFail(orderId, reason, detail) {
    try {
      const res = await fetch(`/api/orders/${orderId}/construction/fail`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: reason, detail: detail || '' })
      });
      let data;
      try {
        data = await res.json();
      } catch (_) {
        data = { success: false, message: '서버 응답 형식 오류' };
      }
      if (data && data.success) {
        alert(data.message || '시공 불가로 처리했습니다.');
        window.location.reload();
      } else {
        alert('오류: ' + ((data && (data.error || data.message)) || '시공 불가 처리 실패'));
      }
    } catch (err) {
      console.error('Construction fail error:', err);
      alert('시공 불가 처리 중 오류가 발생했습니다.');
    }
  }

  // 다시 올리기 창 — 고른 장수를 카메라 단추 옆 글에 보인다(파일 이름 칸이 없어졌으므로).
  function paintReuploadCount(input) {
    const el = document.getElementById('erp-cons-reupload-count');
    if (!el) return;
    const n = (input && input.files) ? input.files.length : 0;
    el.textContent = n ? (n + '장을 골랐습니다.') : '여러 장을 한 번에 고를 수 있습니다.';
  }

  function reuploadConstructionPhotos(orderId) {
    const orderIdInput = document.getElementById('erp-cons-reupload-order-id');
    if (orderIdInput) orderIdInput.value = orderId;
    const fileInput = document.getElementById('erp-cons-reupload-input');
    if (fileInput) {
      fileInput.value = '';
      // 완료 준비 창 [사진] 칸과 같게 안드로이드만 사진 밖 형식 하나를 섞는다 — 크롬이 기기 앱 고르기로 열어 삼성 갤러리 앨범까지 보인다.
      fileInput.setAttribute('accept', /Android/i.test(navigator.userAgent || '') ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*');
      fileInput.onchange = function () { paintReuploadCount(fileInput); };
      paintReuploadCount(fileInput);
    }
    const statusEl = document.getElementById('erp-cons-reupload-status');
    if (statusEl) statusEl.textContent = '';
    const progressWrap = document.getElementById('erp-cons-reupload-progress');
    if (progressWrap) progressWrap.classList.add('d-none');
    const modalEl = document.getElementById('erpConstructionReuploadModal');
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  // AS 사진 칸: 갤러리도 열리게(카메라 강제 없음). 안드로이드는 다시 올리기 칸처럼 사진 밖 형식을 섞어 기기 갤러리 앱을 연다.
  function prepAsPhotoInput(fileInput) {
    if (!fileInput) return;
    fileInput.value = '';
    fileInput.removeAttribute('capture');
    fileInput.setAttribute('accept', /Android/i.test(navigator.userAgent || '') ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*');
  }

  window.fomsPrepAsPhotoInput = prepAsPhotoInput; // 폰 AS 처리 완료 사진 칸(foms-as-done.js)도 같은 길로 갤러리를 연다.

  function openAsAcceptModal(orderId) {
    const orderIdInput = document.getElementById('erp-cons-as-order-id');
    if (orderIdInput) orderIdInput.value = orderId;
    const reuploadInput = document.getElementById('erp-cons-as-reupload-mode');
    if (reuploadInput) reuploadInput.value = '0';
    prepAsPhotoInput(document.getElementById('erp-cons-as-input'));
    const asContentEl = document.getElementById('erp-cons-as-content');
    if (asContentEl) asContentEl.value = '';
    const statusEl = document.getElementById('erp-cons-as-status');
    if (statusEl) statusEl.textContent = '';
    const progressWrap = document.getElementById('erp-cons-as-progress');
    if (progressWrap) progressWrap.classList.add('d-none');
    const modalEl = document.getElementById('erpConstructionAsAcceptModal');
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  function openAsReuploadModal(orderId) {
    const orderIdInput = document.getElementById('erp-cons-as-order-id');
    if (orderIdInput) orderIdInput.value = orderId;
    const reuploadInput = document.getElementById('erp-cons-as-reupload-mode');
    if (reuploadInput) reuploadInput.value = '1';
    prepAsPhotoInput(document.getElementById('erp-cons-as-input'));
    const asContentEl = document.getElementById('erp-cons-as-content');
    if (asContentEl) asContentEl.value = '';
    const statusEl = document.getElementById('erp-cons-as-status');
    if (statusEl) statusEl.textContent = '본인이 올린 AS 사진만 삭제 후 새 사진을 업로드합니다.';
    const progressWrap = document.getElementById('erp-cons-as-progress');
    if (progressWrap) progressWrap.classList.add('d-none');
    const modalEl = document.getElementById('erpConstructionAsAcceptModal');
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  // fragment 재실행-안전(가드 G4): document 위임은 싱글톤 가드로 1회만 배선(swap마다 누적 방지).
  // 핸들러는 요소·함수를 이벤트 시점에 조회(closest + window[action])하므로 stale 참조 없음.
  (function () {
    if (window.__FOMS_CONSTR_ACTION_CLICK_BOUND) return;
    window.__FOMS_CONSTR_ACTION_CLICK_BOUND = true;
    document.addEventListener('click', function (e) {
      var btn = e.target.closest('.erp-construction-action');
      if (!btn) return;
      var orderId = btn.getAttribute('data-order-id');
      var action = btn.getAttribute('data-action');
      if (!orderId || !action) return;
      if (btn.getAttribute('data-as-open') === '1' && (action === 'openAsAcceptModal' || action === 'openAsReuploadModal')) {
        // 열린 AS 에 또 접수하면 서버가 409 로 막는다 — 창을 열기 전에 먼저 알린다.
        window.alert('이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요.');
        return;
      }
      var fn = window[action];
      if (typeof fn === 'function') fn(orderId);
    });
  })();

  async function submitConstructionComplete() {
    const orderId = document.getElementById('erp-cons-complete-order-id').value;
    if (!orderId) return;
    const input = document.getElementById('erp-cons-complete-input');
    const statusEl = document.getElementById('erp-cons-complete-status');
    const progressWrap = document.getElementById('erp-cons-complete-progress');
    const progressBar = document.getElementById('erp-cons-complete-progress-bar');
    const completeBtn = document.getElementById('erp-cons-complete-btn');

    const files = (input && input.files) ? Array.from(input.files) : [];
    const hasFiles = files.length > 0;

    if (completeBtn) { completeBtn.disabled = true; completeBtn.setAttribute('data-busy', '1'); }

    if (hasFiles) {
      const result = await executeBatchUpload(orderId, files, 'construction', { statusEl, progressWrap, progressBar });
      if (result.ok < result.total) {
        if (statusEl) statusEl.innerHTML = '<span class="text-danger">일부 파일 업로드에 실패했습니다. 다시 시도해주세요.</span>';
        releaseCompleteBtn();
        return;
      }
      if (statusEl) statusEl.innerHTML = `<span class="text-success">${result.ok}개 사진 업로드 완료! 상태 변경 중...</span>`;
    } else {
      if (statusEl) statusEl.textContent = '사진 업로드 없이 상태 변경 중...';
    }

    const noteEl = document.getElementById('erp-cons-complete-note');
    const noteValue = (noteEl && noteEl.value) ? String(noteEl.value).trim() : '';
    const completeBody = { completion_note: noteValue };
    if (window.FomsVisitItems) {  // 나눠 시공: done_item_uids · visit_date
      window.FomsVisitItems.extendBody(document.getElementById('erpConstructionCompleteModal'), orderId, completeBody);
    }

    try {
      const res = await fetch(`/api/orders/${orderId}/construction/complete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(completeBody)
      });
      let data = await res.json();
      if (!data.success) {
        const again = await askAdminOverride(
          `/api/orders/${orderId}/construction/complete`,
          completeBody,
          data,
          describeCompleteGateMissing(data) ? 'EVIDENCE_MISSING' : ''
        );
        if (again && again.data) data = again.data;
      }
      if (data && data.success) {
        const modalEl = document.getElementById('erpConstructionCompleteModal');
        if (modalEl) {
          const modal = bootstrap.Modal.getInstance(modalEl);
          if (modal) modal.hide();
        }
        // 부분 방문(오늘 시공 끝)이면 짧은 알림 뒤에 같은 길로 다시 읽는다.
        if (window.FomsVisitItems && window.FomsVisitItems.notifyVisit(data.data)) {
          setTimeout(function () { window.location.href = '/erp/construction/dashboard'; }, window.FomsVisitItems.TOAST_WAIT_MS);
          return;
        }
        window.location.href = '/erp/construction/dashboard';
      } else {
        // 요건 미충족이면 "무엇이 없어서 막혔는지" 를 사람 말로 붙이고, 곧바로 채울 수 있는
        // 길(완료 준비 시트)을 준다 — 코드만 보여 주는 막다른 길을 만들지 않는다.
        const missingText = describeCompleteGateMissing(data);
        // 나눠 시공 거절(DONE_ITEMS_REQUIRED · PRODUCTION_NOT_DONE · ITEMS_CONSTRUCTION_OPEN)은 error 칸에 글이 올 수 있다.
        let html = '<span class="text-danger">오류: ' + esc((data && (data.message || data.error)) || '완료 처리에 실패했습니다.');
        if (missingText) html += ' — ' + esc(missingText);
        html += '</span>';
        if (missingText && typeof window.openCompleteGate === 'function') {
          html += ' <button type="button" class="btn btn-sm btn-link erp-construction-action"'
            + ' data-order-id="' + esc(String(orderId)) + '" data-action="openCompleteGate">완료 준비 열기</button>';
        } else if (missingText) {
          html += ' <span class="text-muted small">아래 사진 첨부 칸에 올린 뒤 다시 눌러 주세요.</span>';
        }
        if (statusEl) statusEl.innerHTML = html;
        releaseCompleteBtn();
        // 목록을 연 뒤 제품 · 기록이 바뀌었다(409 VISIT_ITEMS_STALE) — 목록을 다시 읽는다. 오류 글은 그대로 둔다.
        if (window.FomsVisitItems && window.FomsVisitItems.isStale(data)) {
          mountCompleteVisitItems(document.getElementById('erpConstructionCompleteModal'), orderId);
        }
      }
    } catch (err) {
      console.error('Construction complete error:', err);
      if (statusEl) statusEl.innerHTML = '<span class="text-danger">처리 중 오류가 발생했습니다.</span>';
      releaseCompleteBtn();
    }
  }

  async function submitConstructionReupload() {
    const orderId = document.getElementById('erp-cons-reupload-order-id').value;
    if (!orderId) return;
    const input = document.getElementById('erp-cons-reupload-input');
    const statusEl = document.getElementById('erp-cons-reupload-status');
    const progressWrap = document.getElementById('erp-cons-reupload-progress');
    const progressBar = document.getElementById('erp-cons-reupload-progress-bar');
    const reuploadBtn = document.getElementById('erp-cons-reupload-btn');
    const files = (input && input.files) ? Array.from(input.files) : [];
    if (files.length === 0) {
      if (statusEl) statusEl.innerHTML = '<span class="text-danger">새 사진을 선택해주세요.</span>';
      return;
    }
    if (reuploadBtn) reuploadBtn.disabled = true;
    if (statusEl) statusEl.textContent = '기존 시공 이미지 삭제 중...';

    try {
      const listRes = await fetch(`/api/orders/${orderId}/attachments?category=construction`);
      const listData = await listRes.json();
      if (listData.success && listData.attachments && listData.attachments.length > 0) {
        const toDelete = listData.attachments.filter(function (a) { return a && a.id && attachmentCanDelete(a); });
        const deleteResults = await Promise.all(toDelete.map(function (att) {
          return fetch('/api/orders/' + orderId + '/attachments/' + att.id, { method: 'DELETE' });
        }));
        const failed = deleteResults.filter(function (res) { return !res.ok; });
        if (failed.length > 0) {
          if (statusEl) statusEl.innerHTML = '<span class="text-danger">지울 수 없는 사진이 섞여 있어 재업로드를 멈췄습니다.</span>';
          if (reuploadBtn) reuploadBtn.disabled = false;
          return;
        }
      }

      const result = await executeBatchUpload(orderId, files, 'construction', { statusEl, progressWrap, progressBar });
      if (result.ok < result.total) {
        if (statusEl) statusEl.innerHTML = '<span class="text-danger">일부 파일 업로드에 실패했습니다. 다시 시도해주세요.</span>';
        if (reuploadBtn) reuploadBtn.disabled = false;
        return;
      }
      if (statusEl) statusEl.innerHTML = `<span class="text-success">예전 사진을 지우고 새 사진 ${result.ok}장을 올렸습니다.</span>`;
      const modalEl = document.getElementById('erpConstructionReuploadModal');
      if (modalEl) {
        const modal = bootstrap.Modal.getInstance(modalEl);
        if (modal) modal.hide();
      }
      window.location.reload();
    } catch (err) {
      console.error('Reupload error:', err);
      if (statusEl) statusEl.innerHTML = '<span class="text-danger">처리 중 오류가 발생했습니다.</span>';
      if (reuploadBtn) reuploadBtn.disabled = false;
    }
  }

  async function submitAsAccept() {
    const orderId = document.getElementById('erp-cons-as-order-id').value;
    if (!orderId) return;
    const reuploadInput = document.getElementById('erp-cons-as-reupload-mode');
    const isReupload = reuploadInput && reuploadInput.value === '1';
    const input = document.getElementById('erp-cons-as-input');
    const statusEl = document.getElementById('erp-cons-as-status');
    const progressWrap = document.getElementById('erp-cons-as-progress');
    const progressBar = document.getElementById('erp-cons-as-progress-bar');
    const asBtn = document.getElementById('erp-cons-as-btn');
    const files = (input && input.files) ? Array.from(input.files) : [];
    if (files.length === 0) {
      if (statusEl) statusEl.innerHTML = '<span class="text-danger">AS 사진을 선택해주세요.</span>';
      return;
    }
    if (asBtn) asBtn.disabled = true;

    if (isReupload && CURRENT_USER_ID != null) {
      if (statusEl) statusEl.textContent = '본인 AS 사진 삭제 중...';
      try {
        const listRes = await fetch(`/api/orders/${orderId}/attachments?category=as`);
        const listData = await listRes.json();
        if (listData.success && listData.attachments && listData.attachments.length > 0) {
          const toDelete = listData.attachments.filter(function (a) {
            return a && a.id && attachmentCanDelete(a);
          });
          const deleteResults = await Promise.all(toDelete.map(function (att) {
            return fetch('/api/orders/' + orderId + '/attachments/' + att.id, { method: 'DELETE' });
          }));
          const failed = deleteResults.filter(function (res) { return !res.ok; });
          if (failed.length > 0) {
            if (statusEl) statusEl.innerHTML = '<span class="text-danger">삭제 권한이 없는 AS 파일이 있어 재업로드를 중단했습니다.</span>';
            if (asBtn) asBtn.disabled = false;
            return;
          }
        }
        if (reuploadInput) reuploadInput.value = '0';
      } catch (e) {
        console.error('AS reupload delete own error:', e);
        if (statusEl) statusEl.innerHTML = '<span class="text-danger">기존 AS 사진 삭제 중 오류가 발생했습니다.</span>';
        if (asBtn) asBtn.disabled = false;
        return;
      }
    }

    try {
      const result = await executeBatchUpload(orderId, files, 'as', { statusEl, progressWrap, progressBar });
      if (result.ok < result.total) {
        if (statusEl) statusEl.innerHTML = '<span class="text-danger">일부 파일 업로드에 실패했습니다. 다시 시도해주세요.</span>';
        if (asBtn) asBtn.disabled = false;
        return;
      }

      if (statusEl) statusEl.textContent = 'AS 접수 등록 중...';
      const asContentEl = document.getElementById('erp-cons-as-content');
      const asContent = (asContentEl && asContentEl.value) ? asContentEl.value.trim() : '';
      const registerRes = await fetch(`/api/orders/${orderId}/as/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          as_content: asContent,
          source_screen: 'erp_construction_dashboard'
        })
      });
      const registerData = await registerRes.json();
      if (!registerData.success) {
        if (statusEl) statusEl.innerHTML = '<span class="text-danger">접수 등록 실패: ' + (registerData.message || '알 수 없음') + '</span>';
        if (asBtn) asBtn.disabled = false;
        return;
      }
      if (statusEl) statusEl.innerHTML = '<span class="text-success">AS 접수 등록 완료. (접수일·상태 반영)</span>';
      // 시공팀 접수는 서버가 AS방에도 바로 보낸다 — 실패만 알린다(접수는 남는다)
      if (registerData.channel_push && !registerData.channel_push.sent) window.alert(registerData.channel_push.message);
      const modalEl = document.getElementById('erpConstructionAsAcceptModal');
      if (modalEl) {
        const modal = bootstrap.Modal.getInstance(modalEl);
        if (modal) modal.hide();
      }
      window.location.reload();
    } catch (err) {
      console.error('AS accept upload error:', err);
      if (statusEl) statusEl.innerHTML = '<span class="text-danger">처리 중 오류가 발생했습니다.</span>';
      if (asBtn) asBtn.disabled = false;
    }
  }

  // ═══════════════════════════════════════════════════════════════
  // Zone 5: 제품/퀘스트/UI 렌더링
  // ═══════════════════════════════════════════════════════════════

  function renderBadges(alerts) {
    const a = alerts || {};
    const out = [];
    if (a.urgent) out.push('<span class="badge bg-danger me-1">긴급</span>');
    if (a.drawing_overdue) out.push('<span class="badge bg-danger me-1">도면48h</span>');
    if (a.measurement_d4) out.push('<span class="badge bg-warning text-dark me-1">실측D-4</span>');
    if (a.construction_d3) out.push('<span class="badge bg-warning text-dark me-1">시공D-3</span>');
    if (a.production_d2) out.push('<span class="badge bg-warning text-dark me-1">생산D-2</span>');
    return out.join('') || '<span class="text-muted small">경보 없음</span>';
  }

  async function loadOrderDetail(orderId) {
    const container = document.getElementById(`order-detail-content-${orderId}`);
    if (!container) return;
    if (container.dataset.loaded === '1') return;
    if (container.dataset.shellLoaded === '1' && container.dataset.attachPhase === 'loading') return;
    if (container.dataset.shellLoaded === '1' && container.dataset.attachPhase === 'error') {
      const retryGen = (__constructionDetailLoadGen[orderId] || 0) + 1;
      __constructionDetailLoadGen[orderId] = retryGen;
      container.dataset.attachPhase = 'loading';
      delete container.dataset.attachError;
      await patchConstructionDetailAttachments(orderId, retryGen);
      return;
    }

    const gen = (__constructionDetailLoadGen[orderId] || 0) + 1;
    __constructionDetailLoadGen[orderId] = gen;

    try {
      if (!__orderDetailPayloadCache[orderId]) {
        container.innerHTML = '<div class="text-muted small">로딩 중...</div>';
      }
      const preloaded = await fetchOrderDetailPayload(orderId);
      let structured = preloaded;
      let attachmentsPending = true;
      let preloadedAttachmentsPayload = null;

      if (preloaded && preloaded.success && preloaded.attachments !== undefined) {
        attachmentsPending = false;
        preloadedAttachmentsPayload = preloaded.attachments;
      }

      if (!structured || !structured.success) {
        container.innerHTML = '<div class="text-danger small">상세 정보를 불러올 수 없습니다. 새로고침 후 다시 시도하세요.</div>';
        return;
      }

      const sd = (structured && structured.structured_data) || {};
      const customer = (((sd.parties || {}).customer || {}).name) || '-';
      const orderer = (((sd.parties || {}).orderer || {}).name) || '-';
      const phone = (((sd.parties || {}).customer || {}).phone) || '-';
      const site = sd.site || {};
      const addressFull = site.address_full || '';
      const addressMain = site.address_main || '';
      const addressDetail = site.address_detail || '';
      const address = addressFull || (addressMain && addressDetail ? `${addressMain} ${addressDetail}`.trim() : addressMain) || addressDetail || '-';
      const notes = sd.notes || {};
      const addressNote = (notes.address_note || '').trim();
      const phoneNote = (notes.phone_note || '').trim();
      const measureNote = (notes.measurement_note || '').trim();
      const measure = formatScheduleDateTimeDisplay(
        (((sd.schedule || {}).measurement || {}).date) || '',
        (((sd.schedule || {}).measurement || {}).time) || ''
      );
      const construct = formatScheduleDateTimeDisplay(
        (((sd.schedule || {}).construction || {}).date) || '',
        (((sd.schedule || {}).construction || {}).time) || ''
      );
      // MULTI-MGR-01: 담당자 여러 명(대표가 맨 앞) — 서버 order_manager_names 와 같은 규칙.
      const managerNames = (function (m) { m = m && typeof m === 'object' ? m : { name: m }; const p = String(m.name || '').split(/[,/\n]/).map(function (s) { return s.trim(); }).filter(Boolean); if (p.length === 1 && Array.isArray(m.names) && m.names.indexOf(p[0]) !== -1) { return [p[0]].concat(m.names.filter(function (n) { return n !== p[0]; })); } return p; })((sd.parties || {}).manager);
      const manager = managerNames.join(', ') || '-';
      const stage = (((sd.workflow || {}).stage)) || '-';
      const hist = (sd.workflow || {}).history || [];
      const is_started = hist.some(h => String(h.note || '').trim() === '시공 시작');
      let displayStage = '';
      if (stage === 'CONSTRUCTION' || stage === '시공') {
        displayStage = is_started ? '시공중' : '시공대기';
      } else if (stage === 'CS' || stage === 'COMPLETED' || stage === '완료' || stage === 'AS_WAIT') {
        displayStage = '시공완료';
      } else if (stage === 'CONSTRUCTING') {
        displayStage = '시공중';
      } else {
        displayStage = stage;
      }
      const urgent = ((sd.flags || {}).urgent) || false;

      const STAGE_TO_TEAM = {
        'RECEIVED': 'CS',
        'MEASURE': 'SALES',
        'DRAWING': 'DRAWING',
        'CONFIRM': 'SALES',
        'PRODUCTION': 'PRODUCTION',
        'CONSTRUCTION': 'CONSTRUCTION',
        'CS': 'CS',
        'COMPLETED': 'CS',
        'AS': 'CS'
      };
      let ownerTeam = STAGE_TO_TEAM[stage] || '-';
      if (stage === 'MEASURE' || stage === 'CONFIRM') {
        const ordererName = (((sd.parties || {}).orderer || {}).name || '').trim();
        if (ordererName && ordererName.includes('라홈')) {
          ownerTeam = 'CS';
        }
      }

      const items = (sd.items || []) || [];
      let itemsHtml = '';
      if (items.length > 0) {
        // 2건 이상이면 erporder 와 같은 목록+상세(공용 static/js/foms/order-items-md.js). 도우미가 없으면 예전 2열 카드.
        const itemsMd = window.FomsOrderItemsMD;
        const multiItems = items.length > 1 && !!itemsMd;
        const cards = [];
        items.forEach((item, idx) => {
          let specW = item.spec_width || '';
          let specD = item.spec_depth || '';
          let specH = item.spec_height || '';
          if (!specW && !specD && !specH && item.spec) {
            const specStr = String(item.spec || '').trim();
            const parts = specStr.split(/[xX*×]/).map(s => s.trim());
            if (parts.length >= 3) { specW = parts[0]; specD = parts[1]; specH = parts[2]; }
            else if (parts.length === 2) { specW = parts[0]; specD = parts[1]; }
            else if (parts.length === 1) { specW = parts[0]; }
          }
          const specParts = [];
          if (specW && specW !== '-') specParts.push(`W:${specW}`);
          if (specD && specD !== '-') specParts.push(`D:${specD}`);
          if (specH && specH !== '-') specParts.push(`H:${specH}`);
          const specCombined = specParts.length > 0 ? specParts.join(' × ') : '-';
          const priceText = item.price ? item.price.toLocaleString('ko-KR') + '원' : '-';

          const safeValue = (val) => {
            if (val === null || val === undefined || val === '') return '-';
            return String(val).trim() || '-';
          };

          cards.push(`<div class="erp-product-items-card">${multiItems ? `<div class="od-md-cardhead"><div class="od-md-cardhead__name">${esc(safeValue(item.product_name || item.name))}</div>${itemsMd.nav(idx, items.length)}</div>` : ''}
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">제품명:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.product_name || item.name))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">규격:</span>
          <span class="erp-product-items-value">${esc(specCombined)}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">내부:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.internal))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">색상:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.color))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">옵션:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.option_detail || item.options))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">손잡이:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.handle))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">기타:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.misc))}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">추가 입력:</span>
          <span class="erp-product-items-value">${esc(safeValue(item.extra_input)).replace(/\n/g, '<br>')}</span>
        </div>
        <div class="erp-product-items-row">
          <span class="erp-product-items-label">금액:</span>
          <span class="erp-product-items-value">${esc(priceText)}</span>
        </div>
      </div>`);
        });
        itemsHtml = multiItems
          ? itemsMd.render(items, cards)
          : '<div class="erp-product-items-grid mt-3">' + cards.join('') + '</div>';
      } else {
        itemsHtml = '<div class="text-muted mt-3" style="font-size: 1rem;">제품 항목 없음</div>';
      }

      let aList = [];
      if (!attachmentsPending && preloadedAttachmentsPayload !== null) {
        aList = parseAttachmentsPayload(
          Array.isArray(preloadedAttachmentsPayload)
            ? { success: true, attachments: preloadedAttachmentsPayload }
            : preloadedAttachmentsPayload
        );
      }
      __attachmentsCache[orderId] = attachmentsPending ? [] : aList;
      if (!attachmentsPending) __attachmentsCacheAt[orderId] = Date.now();

      let attachmentsHtml = '';
      if (attachmentsPending) {
        attachmentsHtml = '<div class="order-detail-attach-loading gap-2 text-muted small py-2"><span class="spinner-border spinner-border-sm" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div>';
      } else if (aList.length > 0) {
        attachmentsHtml = buildMainAttachThumbsHtml(orderId, aList);
      } else {
        attachmentsHtml = '<div class="text-muted small mt-2">첨부 없음</div>';
      }

      const isMobile = window.innerWidth <= 992;
      const basicInfoHtml = isMobile ? '' : `
      <div class="col-md-6">
        <div class="card">
          <div class="card-body">
            <h5 class="card-title fw-bold"><i class="fas fa-info-circle text-primary"></i> 기본 정보</h5>
            <div class="erp-detail-text">
              <div class="mb-3"><strong class="erp-detail-label">고객명:</strong> <span class="erp-detail-value">${esc(customer)}</span></div>
              <div class="mb-3"><strong class="erp-detail-label">발주사:</strong> <span class="erp-detail-value">${esc(orderer)}</span></div>
              <div class="mb-3"><strong class="erp-detail-label">연락처:</strong> <span class="erp-detail-value">${esc(phone)}</span></div>
              <div class="mb-3"><strong class="erp-detail-label">주소:</strong> <span class="erp-detail-value">${esc(address)}</span></div>
              <div class="mb-3"><strong class="erp-detail-label">담당자:</strong> <span class="erp-detail-value">${esc(manager)}</span></div>
            </div>
          </div>
        </div>
      </div>`;

      const notesHtml = [
        `<div class="mb-3"><strong class="erp-detail-label">연락특이:</strong> <span class="erp-detail-value">${esc(phoneNote) || '-'}</span></div>`,
        `<div class="mb-3"><strong class="erp-detail-label">주소특이:</strong> <span class="erp-detail-value">${esc(addressNote) || '-'}</span></div>`,
        `<div class="mb-3"><strong class="erp-detail-label">실측특이:</strong> <span class="erp-detail-value">${esc(measureNote) || '-'}</span></div>`
      ].join('');

      const scheduleHtml = `
      <div class="${isMobile ? 'col-12' : 'col-md-6'}">
        <div class="card">
          <div class="card-body">
            <h5 class="card-title fw-bold"><i class="fas fa-calendar text-primary"></i> 일정 및 특이사항</h5>
            <div class="erp-detail-text">
              ${isMobile ? '' : `<div class="mb-3"><strong class="erp-detail-label">실측일:</strong> <span class="erp-detail-value">${esc(measure)}</span></div>
              <div class="mb-3"><strong class="erp-detail-label">시공일:</strong> <span class="erp-detail-value">${esc(construct)}</span></div>`}
              ${notesHtml}
            </div>
          </div>
        </div>
      </div>`;

      container.innerHTML = `
      <div class="row g-3 erp-order-detail">
        ${basicInfoHtml}
        ${scheduleHtml}
        <div class="col-12">
          <div class="card">
            <div class="card-body">
              <h5 class="card-title fw-bold mb-3"><i class="fas fa-box text-primary"></i> 제품 항목</h5>
              ${itemsHtml}
            </div>
          </div>
        </div>
        <div class="col-12">
          <div class="card">
            <div class="card-body">
              <h5 class="card-title fw-bold mb-3"><i class="fas fa-paperclip text-primary"></i> 첨부 파일 <span class="badge bg-secondary" style="font-size: 1rem;" id="order-detail-attachments-count-${orderId}">${attachmentsPending ? '…' : `${aList.length}개`}</span></h5>
              <div id="order-detail-attachments-slot-${orderId}">${attachmentsHtml}</div>
            </div>
          </div>
        </div>
      </div>
    `;
      if (attachmentsPending) {
        container.dataset.shellLoaded = '1';
        container.dataset.attachPhase = 'loading';
        await patchConstructionDetailAttachments(orderId, gen);
      } else {
        container.dataset.loaded = '1';
        container.dataset.attachPhase = 'done';
        delete container.dataset.shellLoaded;
        delete container.dataset.attachError;
      }

    } catch (err) {
      console.error('주문 상세 로드 실패:', err);
      container.innerHTML = '<div class="text-danger small">로드 실패: ' + escapeHtml(err.message) + '</div>';
    }
  }

  // ═══════════════════════════════════════════════════════════════
  // Zone 6: 이벤트 리스너 (fragment 재실행-안전 배선, 가드 G4)
  // ═══════════════════════════════════════════════════════════════
  // erp-shell 이 메인 콘텐츠 루트 를 swap 하면 이 인라인 스크립트가 재실행된다. 그 시점엔
  // DOMContentLoaded 가 이미 발화 완료라 콜백으로 감싸면 fragment 진입 시 콜백이 영원히
  // 실행되지 않는다(→ 필터/상세/승인/알림 배선 전부 사망). 즉시 실행 IIFE 로 전환하되,
  // (1) 메인 콘텐츠 루트 내부 요소(매 swap 새 노드)는 per-swap 으로 재바인딩하고,
  // (2) document/body/window 위임·폴링은 __FOMS_CONSTR_SCRIPTS_BOUND 싱글톤으로 1회만 배선한다.
  //     scripts.html 는 dashboard_body 최하단(모든 대상 요소 뒤)에 include 되므로 즉시 실행
  //     시점에 per-swap 대상 요소가 이미 존재한다(readyState 가드 불필요).

  (() => {
    // ── per-swap 구역: 매 재실행 안전(요소가 swap 마다 교체되므로 재바인딩이 정답) ──
    // 브리핑 보드 등에서 focus_order 파라미터로 진입 시 해당 주문 행으로 스크롤 및 하이라이트
    (() => {
      const urlParams = new URLSearchParams(window.location.search);
      const focusOrder = urlParams.get('focus_order');
      if (focusOrder) {
        setTimeout(() => {
          const row = document.querySelector('.erp-main-row[data-order-id="' + focusOrder + '"]');
          if (row) {
            row.scrollIntoView({ behavior: 'smooth', block: 'center' });
            row.classList.add('table-info');
            setTimeout(() => row.classList.remove('table-info'), 2500);
          }
        }, 500);
      }
    })();

    const form = document.getElementById('erp-filters-form');
    if (form) {
      form.addEventListener('submit', function (e) {
        const qInput = this.querySelector('input[name="q"]');
        if (qInput && qInput.value.trim() !== '') {
          const stageSelect = this.querySelector('select[name="stage"]');
          if (stageSelect) stageSelect.value = '';
          const teamSelect = this.querySelector('select[name="team"]');
          if (teamSelect) teamSelect.value = '';
        }

        const url = new URL(window.location.href);
        const currentAlertType = url.searchParams.get('alert_type');
        if (currentAlertType) {
          let alertTypeInput = this.querySelector('input[name="alert_type"]');
          if (!alertTypeInput) {
            alertTypeInput = document.createElement('input');
            alertTypeInput.type = 'hidden';
            alertTypeInput.name = 'alert_type';
            this.appendChild(alertTypeInput);
          }
          alertTypeInput.value = currentAlertType;
        }
      });
    }

    document.querySelectorAll('.collapse[id^="order-detail-collapse-"]').forEach(collapseEl => {
      collapseEl.addEventListener('shown.bs.collapse', async function () {
        const orderId = this.id.replace('order-detail-collapse-', '');

        const alignDetailUnderNavbar = () => {
          const nav = document.querySelector('nav.navbar');
          const navHeight = nav ? nav.offsetHeight : 56;
          const titleEl = this.querySelector('.erp-order-detail-title') || this;
          const targetTop = window.scrollY + titleEl.getBoundingClientRect().top - navHeight - 8;
          window.scrollTo({ top: Math.max(0, targetTop), behavior: 'auto' });
        };

        alignDetailUnderNavbar();
        await loadOrderDetail(parseInt(orderId, 10));
        requestAnimationFrame(alignDetailUnderNavbar);
        setTimeout(alignDetailUnderNavbar, 120);
      });
    });

    const applyFilter = (name, value) => {
      if (!form) return;

      const singleFilterNames = ['stage', 'alert_type', 'urgent', 'has_alert', 'team', 'q'];
      singleFilterNames.forEach(fieldName => {
        if (fieldName !== name) {
          let existingInput = form.querySelector(`[name="${fieldName}"]`);
          if (existingInput) {
            if (existingInput.type === 'checkbox') existingInput.checked = false;
            else existingInput.value = '';
          }
        }
      });

      let input = form.querySelector(`[name="${name}"]`);
      if (!input) {
        input = document.createElement('input');
        input.type = 'hidden';
        input.name = name;
        form.appendChild(input);
      }

      const current = input.value || '';
      const next = value || '';
      input.value = (current === next) ? '' : next;
      form.submit();
    };

    document.querySelectorAll('.erp-pro-pipeline__stage[data-stage]').forEach(el => {
      const handler = () => applyFilter('stage', el.dataset.stage || '');
      el.addEventListener('click', handler);
      el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handler();
        }
      });
    });

    document.querySelectorAll('.erp-pro-alert[data-alert-type]').forEach(el => {
      const handler = () => applyFilter('alert_type', el.dataset.alertType || '');
      el.addEventListener('click', handler);
      el.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handler();
        }
      });
    });

    // ── once-only 구역: document/body/window 위임·폴링은 싱글톤 가드로 1회만 배선 ──
    // 요소 참조를 이벤트 시점에 조회(e.target.closest / 핸들러 내부 lookup)하므로 swap 후에도
    // stale 되지 않는다. per-swap 배선(위쪽)은 이 return 이전에 매 실행 완료된다.
    if (window.__FOMS_CONSTR_SCRIPTS_BOUND) return;
    window.__FOMS_CONSTR_SCRIPTS_BOUND = true;

    document.body.addEventListener('click', function (e) {
      // 시공 페이지에서만 — 셸로 주문 대시보드에 가도 이 위임은 남아 같은 클릭에 두 창이 경쟁했다.
      const attBtn = e.target.closest('.erp-btn-attachments-preview');
      if (attBtn && document.querySelector('.erp-construction-dashboard')) {
        const orderId = attBtn.dataset.orderId;
        if (typeof openAttachmentsPreview === 'function') {
          openAttachmentsPreview(Number(orderId));
        }
      }
    });

    if (window.FOMSNotificationBadge && typeof window.FOMSNotificationBadge.subscribe === 'function') {
      window.FOMSNotificationBadge.subscribe('erp-construction-page-badge', renderNotificationBadge);
      window.FOMSNotificationBadge.startPolling();
    }
  })();

  // ═══════════════════════════════════════════════════════════════
  // Zone 7: 알림(Notification) 시스템
  // ═══════════════════════════════════════════════════════════════

  var notificationPanelOpen = false;

  function renderNotificationBadge(count) {
    const badge = document.getElementById('notification-badge');
    if (!badge) return;
    if (count > 0) {
      badge.textContent = count > 99 ? '99+' : count;
      badge.style.display = 'block';
    } else {
      badge.style.display = 'none';
    }
  }

  async function loadNotificationBadge(force) {
    if (window.FOMSNotificationBadge && typeof window.FOMSNotificationBadge.refresh === 'function') {
      return window.FOMSNotificationBadge.refresh({ force: !!force, reason: 'erp-construction' });
    }
  }

  async function loadNotifications() {
    const list = document.getElementById('notification-list');
    try {
      const res = await fetch('/erp/api/notifications?limit=20');
      if (!res.ok) {
        if (res.status === 429 && list) {
          list.innerHTML = '<div class="notification-empty">요청이 많아 잠시 후 다시 시도해 주세요.</div>';
        }
        return;
      }
      const contentType = res.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        if (list) list.innerHTML = '<div class="notification-empty">알림을 불러올 수 없습니다.</div>';
        return;
      }
      const data = await res.json();

      if (!data.success || !data.notifications || data.notifications.length === 0) {
        list.innerHTML = '<div class="notification-empty">알림이 없습니다.</div>';
        return;
      }

      list.innerHTML = data.notifications.map(n => {
        const safe = (v) => String(v == null ? '' : v).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        return '<div class="notification-item ' + (n.is_read ? '' : 'notification-item--unread') + '" data-notification-id="' + n.id + '" data-order-id="' + (n.order_id || '') + '" data-notification-type="' + safe(n.notification_type) + '" data-deep-tab="' + safe(n.deep_tab) + '" data-deep-event-id="' + safe(n.deep_event_id) + '" data-deep-target-no="' + safe(n.deep_target_no) + '" role="button" tabindex="0">' +
          '<div class="notification-item__header">' +
          '<span class="notification-item__title">' + escapeHtml(n.title) + '</span>' +
          '<span class="notification-item__time">' + formatNotificationTime(n.created_at) + '</span>' +
          '</div>' +
          '<div class="notification-item__message">' + escapeHtml(n.message) + '</div>' +
          '<div class="notification-item__target">' +
          (n.target_manager_name ? '담당: ' + escapeHtml(n.target_manager_name) : (n.target_team ? '팀: ' + escapeHtml(n.target_team) : '')) +
          '</div></div>';
      }).join('');
    } catch (e) {
      console.error('Load notifications error:', e);
    }
  }

  (function () {
    // fragment 재실행-안전(가드 G4): body 위임은 1회만 배선. 알림 item 은 이벤트 시점
    // closest 조회, handleNotificationClick 은 호출 시점 전역 해석이라 stale 참조 없음.
    if (window.__FOMS_CONSTR_NOTIF_LIST_CLICK_BOUND) return;
    window.__FOMS_CONSTR_NOTIF_LIST_CLICK_BOUND = true;
    document.body.addEventListener('click', function (ev) {
      var item = ev.target.closest('#notification-list .notification-item[data-notification-id]');
      if (!item) return;
      ev.preventDefault();
      var id = parseInt(item.getAttribute('data-notification-id'), 10);
      var orderId = parseInt(item.getAttribute('data-order-id'), 10) || null;
      handleNotificationClick(id, orderId, item.getAttribute('data-notification-type') || '', item.getAttribute('data-deep-tab') || '', item.getAttribute('data-deep-event-id') || '', item.getAttribute('data-deep-target-no') || '');
    });
  })();

  function toggleNotificationPanel() {
    const panel = document.getElementById('notification-panel');
    notificationPanelOpen = !notificationPanelOpen;
    panel.style.display = notificationPanelOpen ? 'block' : 'none';
    if (notificationPanelOpen) {
      loadNotifications();
    }
  }

  async function handleNotificationClick(notificationId, orderId, notificationType, deepTab, deepEventId, deepTargetNo) {
    try {
      await window.FOMSNotificationWrite.fetch(`/erp/api/notifications/${notificationId}/read`, { method: 'POST' });
      loadNotificationBadge(true);

      if (orderId) {
        if (notificationType === 'DRAWING_FACTORY_REQUEST_REJECTED') {
          window.location.href = '/erp/production/home?tab=changes'; // 공장 요청 반려 = 생산 '바뀐 것'(폰 알림과 같은 곳)
        } else if (notificationType === 'DRAWING_TRANSFERRED' || notificationType === 'DRAWING_REVISION' || notificationType === 'DRAWING_FACTORY_REQUEST') {
          const tab = deepTab || (notificationType === 'DRAWING_TRANSFERRED' ? 'timeline' : 'requests');
          let url = `/erp/drawing-workbench/${orderId}?tab=${encodeURIComponent(tab)}`;
          if (deepEventId) url += `&event_id=${encodeURIComponent(deepEventId)}`;
          if (deepTargetNo) url += `&target_no=${encodeURIComponent(deepTargetNo)}`;
          window.location.href = url;
        } else {
          window.location.href = `/edit/${orderId}`;
        }
      }
    } catch (e) {
      console.error('Notification click error:', e);
    }
  }

  async function markAllNotificationsRead() {
    try {
      const res = await window.FOMSNotificationWrite.fetch('/erp/api/notifications/read-all', { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        loadNotificationBadge(true);
        loadNotifications();
      }
    } catch (e) {
      console.error('Mark all read error:', e);
    }
  }

  function formatNotificationTime(dateStr) {
    if (!dateStr) return '';
    const date = new Date(dateStr.replace(' ', 'T'));
    const now = new Date();
    const diff = (now - date) / 1000;

    if (diff < 60) return '방금';
    if (diff < 3600) return Math.floor(diff / 60) + '분 전';
    if (diff < 86400) return Math.floor(diff / 3600) + '시간 전';
    if (diff < 604800) return Math.floor(diff / 86400) + '일 전';

    return dateStr.split(' ')[0];
  }

  // fragment 재실행-안전(가드 G4): document 위임은 1회만 배선. panel/btn 은 이벤트 시점에
  // 조회하며, 영속 리스너는 다른 탭 swap 후에도 살아있으므로 요소 부재(null) 방어가 필수다.
  (function () {
    if (window.__FOMS_CONSTR_NOTIF_OUTSIDE_CLICK_BOUND) return;
    window.__FOMS_CONSTR_NOTIF_OUTSIDE_CLICK_BOUND = true;
    document.addEventListener('click', function (e) {
      const panel = document.getElementById('notification-panel');
      const btn = document.getElementById('notification-btn');
      if (!panel || !btn) return;
      if (notificationPanelOpen && !panel.contains(e.target) && !btn.contains(e.target)) {
        toggleNotificationPanel();
      }
    });
  })();
