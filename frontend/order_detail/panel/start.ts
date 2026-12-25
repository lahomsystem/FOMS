/** 대시보드의 단추에 할 일을 건다. */
import { offer } from '../../shell/hub';
import { approveQuestAssignee, approveQuestTeam } from './quest';
import { openAttachmentsPreview } from './attachment-list';
import { selectDrawingTargetByCard } from './drawing-targets';
import { loadOrderDetail, safeJsonFetch } from './detail';

function initErpDashboardBoundaryResize() {
  const table = document.querySelector('#erp-grid.erp-dashboard-grid-resizable');
  if (!table) return;
  if (!window.ERPGridBoundaryResize || typeof window.ERPGridBoundaryResize.init !== 'function') return;

  window.ERPGridBoundaryResize.init({
    tableSelector: table,
    resetButtonSelector: '#erp-grid-reset-column-widths',
    storageKey: 'foms:erp-dashboard:boundary-widths:v2'
  });
}

function fomsErpDashboardInitMain() {
  if (typeof window.fomsSyncErpDashboardUserGlobals === 'function') {
    window.fomsSyncErpDashboardUserGlobals();
  }
  initErpDashboardBoundaryResize();
  // URL 파라미터로 특정 주문 하이라이트 및 퀘스트 확장 (도면 수령확정 후 이동 등)
  (() => {
    const urlParams = new URLSearchParams(window.location.search);
    const focusOrder = urlParams.get('focus_order');
    const openQuest = urlParams.get('open_quest') === 'true';

    if (focusOrder) {
      setTimeout(() => {
        const row = document.querySelector(`.erp-main-row[data-order-id="${focusOrder}"]`);
        if (row) {
          row.scrollIntoView({
            behavior: 'smooth',
            block: 'center'
          });
          row.classList.add('table-info'); // Bootstrap highlight
          setTimeout(() => row.classList.remove('table-info'), 2500);

          if (openQuest) {
            const questCollapse = document.getElementById(`quest-collapse-${focusOrder}`);
            if (questCollapse) {
              const bsCollapse = new bootstrap.Collapse(questCollapse, {
                toggle: false
              });
              bsCollapse.show();
            }
          }
        }
      }, 500); // 렌더링 지연 고려
    }
  })();

  // 필터 폼 제출 시 텍스트 검색(q)이 있으면 stage, team 초기화 (항상 전체 검색)
  // 및 alert_type 파라미터 유지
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

  // 주문 상세 collapse: 애니메이션 시작과 동시에 DOM 빌드 → 로딩 지연 제거
  document.querySelectorAll('.collapse[id^="order-detail-collapse-"]').forEach(collapseEl => {
    // show 시점(애니메이션 시작)에 바로 DOM 빌드 — 첫 오픈은 lazy fetch(1회), 이후 메모리 캐시로 즉각
    collapseEl.addEventListener('show.bs.collapse', function () {
      const orderId = this.id.replace('order-detail-collapse-', '');
      window.loadOrderDetail(parseInt(orderId, 10));
    });

    // shown 시점(애니메이션 완료)에 스크롤 정렬
    collapseEl.addEventListener('shown.bs.collapse', function () {
      const alignDetailUnderNavbar = () => {
        const nav = document.querySelector('nav.navbar');
        const navHeight = nav ? nav.offsetHeight : 56;
        const titleEl = this.querySelector('.erp-order-detail-title') || this;
        const targetTop = window.scrollY + titleEl.getBoundingClientRect().top - navHeight - 8;
        window.scrollTo({ top: Math.max(0, targetTop), behavior: 'auto' });
      };
      alignDetailUnderNavbar();
      setTimeout(alignDetailUnderNavbar, 120);
    });
  });

  // 딥링크 포커스: 도면 창구는 별도 작업실로 단일 진입
  (() => {
    try {
      const url = new URL(window.location.href);
      const focus = (url.searchParams.get('focus') || '').toLowerCase();
      const orderId = String(url.searchParams.get('order_id') || '').trim();
      const tabRaw = (url.searchParams.get('tab') || 'timeline').toLowerCase();
      const tabKey = (tabRaw === 'request' || tabRaw === 'requests')
        ? 'requests'
        : (tabRaw === 'file' || tabRaw === 'files' || tabRaw === 'compare' ? 'compare' : 'timeline');
      if (focus !== 'drawing-gateway' || !orderId) return;
      const targetUrl = `/erp/drawing-workbench/${orderId}?tab=${encodeURIComponent(tabKey)}`;
      window.location.href = targetUrl;
    } catch (_) { }
  })();

  // 프로세스 맵 & 알림 타일 클릭 → "해당 필터만" URL 파라미터 적용 후 리로드
  const applyFilter = (name, value) => {
    const singleFilterNames = ['stage', 'alert_type', 'urgent', 'has_alert', 'team', 'q'];
    const url = new URL(window.location.href);
    const params = url.searchParams;

    // 기존 단일 필터 전부 제거
    singleFilterNames.forEach((fieldName) => params.delete(fieldName));

    // 클릭한 필터만 설정
    if (value) {
      params.set(name, value);
    }

    // URL 이동 (GET)
    window.location.href = `${url.pathname}?${params.toString()}`;
  };

  // 프로세스 맵 (Pipeline Stages)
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

  // 알림 타일 (Alert Tiles)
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

  // 이벤트 위임: 퀘스트 승인, 첨부 미리보기 등 (document.body에 1회만)
  if (!window.__fomsErpDashboardBodyClickBound) {
    window.__fomsErpDashboardBodyClickBound = true;
    document.body.addEventListener('click', function (e) {
    const targetCard = e.target.closest('.drawing-target-card');
    if (targetCard) {
      const role = String(targetCard.getAttribute('data-role') || '');
      const rawKey = String(targetCard.getAttribute('data-key') || '');
      const key = rawKey ? decodeURIComponent(rawKey) : '';
      selectDrawingTargetByCard(role, key);
      return;
    }

    // 승인 버튼
    const approveBtn = e.target.closest('.erp-btn-approve-team');
    if (approveBtn) {
      const orderId = approveBtn.dataset.orderId;
      const team = approveBtn.dataset.team;
      if (typeof approveQuestTeam === 'function') {
        approveQuestTeam(Number(orderId), team, approveBtn);
      } else {
        console.warn('approveQuestTeam is not defined');
      }
    }

    const approveAssigneeBtn = e.target.closest('.erp-btn-approve-assignee');
    if (approveAssigneeBtn) {
      const orderId = Number(approveAssigneeBtn.dataset.orderId);
      if (typeof approveQuestAssignee === 'function') {
        approveQuestAssignee(orderId, approveAssigneeBtn);
      }
    }

    // 첨부파일 미리보기 버튼 — 생산·시공 페이지는 자기 처리기가 있어 비킨다(한 클릭에 한 번만).
    const attBtn = e.target.closest('.erp-btn-attachments-preview');
    if (attBtn && !document.querySelector('.erp-dashboard-production, .erp-construction-dashboard')) {
      const orderId = attBtn.dataset.orderId;
      if (typeof openAttachmentsPreview === 'function') {
        openAttachmentsPreview(Number(orderId));
      }
    }
  });
  }

  // 작업 큐: 다중 선택 후 상태 일괄 변경
  (function () {
    const bulkBar = document.getElementById('erp-grid-bulk-bar');
    const countEl = document.getElementById('erp-grid-selected-count');
    const selectEl = document.getElementById('erp-grid-bulk-status');
    const applyBtn = document.getElementById('erp-grid-bulk-apply');
    const copyBtn = document.getElementById('erp-grid-copy-selected');
    const selectAll = document.getElementById('erp-grid-select-all');
    const grid = document.getElementById('erp-grid');
    if (!grid || !bulkBar || !countEl || !selectEl || !applyBtn) return;

    function selectedOrderIds() {
      return selectedItems().map(function (it) { return it.orderId; });
    }

    function selectedItems() {
      return Array.from(grid.querySelectorAll('.erp-grid-order-check:checked'))
        .map(function (cb) {
          const tr = cb.closest('tr');
          return {
            orderId: cb.getAttribute('data-order-id') || (tr && tr.getAttribute('data-order-id')) || '',
            fromStage: cb.getAttribute('data-stage') || (tr && tr.getAttribute('data-stage')) || ''
          };
        })
        .filter(function (it) { return it.orderId; });
    }

    function updateSelectedCount() {
      const checks = grid.querySelectorAll('.erp-grid-order-check:checked');
      const n = checks.length;
      countEl.textContent = n;
      if (n > 0) {
        bulkBar.classList.remove('d-none');
        bulkBar.classList.add('d-flex');
      } else {
        bulkBar.classList.add('d-none');
        bulkBar.classList.remove('d-flex');
      }
      if (selectAll) selectAll.checked = n > 0 && grid.querySelectorAll('.erp-grid-order-check').length === n;
    }

    if (selectAll) {
      selectAll.addEventListener('change', function () {
        grid.querySelectorAll('.erp-grid-order-check').forEach(cb => { cb.checked = selectAll.checked; });
        updateSelectedCount();
      });
    }
    grid.addEventListener('change', function (e) {
      if (e.target.classList.contains('erp-grid-order-check')) updateSelectedCount();
    });

    grid.addEventListener('click', function (e) {
      if (e.target.closest('.erp-grid-order-check')) return;
      if (e.target.closest('a, button, select, textarea, label')) return;
      const cell = e.target.closest('td[data-label="경보"]');
      if (!cell || !grid.contains(cell)) return;
      const cb = cell.querySelector('.erp-grid-order-check');
      if (!cb) return;
      cb.checked = !cb.checked;
      updateSelectedCount();
    });

    if (applyBtn.getAttribute('data-bound') !== '1') {
      applyBtn.setAttribute('data-bound', '1');
      applyBtn.addEventListener('click', function () {
      const status = (selectEl.value || '').trim();
      if (!status) {
        alert('변경할 상태를 선택하세요.');
        return;
      }
      const items = selectedItems();
      if (items.length === 0) {
        alert('주문을 선택하세요.');
        return;
      }
      function postBulkStatus(ids) {
        return fetch('/api/bulk_update_order_status', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
          body: JSON.stringify({ order_ids: ids, status: status })
        })
          .then(r => r.json().then(data => ({ ok: r.ok, status: r.status, data })))
          .then(({ data }) => {
            if (data.success) {
              if (data.blocked_override_required && data.blocked_override_required.length) {
                alert((data.message || '') + '\n차단 ID: ' + data.blocked_override_required.join(', '));
              }
              // 도면→고객컨펌·고객컨펌→생산은 전용 버튼만(2a-2 Q1) — 일부만 막혀도 막힌 ID 를 알린다.
              if (data.blocked_command_required && data.blocked_command_required.length) {
                alert('전용 버튼(고객컨펌 완료 / 생산으로 넘기기)으로만 넘길 수 있어 바꾸지 않은 주문 '
                  + data.blocked_command_required.length + '건: #' + data.blocked_command_required.join(', #'));
              }
              // 생산 → 시공(= 제작 완료)은 검수까지(공정 4칸) 끝나야 한다(11-21, [제작 완료] 단추와 같은 규칙) — 막힌 ID 를 알린다.
              if (data.blocked_steps_incomplete && data.blocked_steps_incomplete.length) {
                alert('검수까지 끝나지 않아 바꾸지 않은 주문 ' + data.blocked_steps_incomplete.length + '건: #'
                  + data.blocked_steps_incomplete.join(', #') + '\n공정(재단 · 조립 · 검수)을 먼저 체크해 주세요.');
              }
              // AS 접수/완료 주문은 일괄 변경에서 제외된다 — 조용히 넘기면
              // "바꿨는데 왜 그대로냐"가 되므로 제외 ID를 반드시 알린다.
              if (data.blocked_as_orders && data.blocked_as_orders.length) {
                alert('AS 상태라 제외한 주문 ' + data.blocked_as_orders.length + '건: '
                  + data.blocked_as_orders.map(function (it) { return '#' + it.order_id; }).join(', ')
                  + '\nAS 대시보드에서 사라지지 않도록 제외했습니다. 필요하면 주문별로 변경하세요.');
              }
              window.location.reload();
            } else {
              alert(data.message || '상태 변경에 실패했습니다.');
            }
          })
          .catch(() => alert('요청 중 오류가 발생했습니다.'));
      }
      applyBtn.disabled = true;
      const ov = window.FOMS_STAGE_OVERRIDE;
      if (ov && typeof ov.interceptBulkStatusChange === 'function') {
        const taken = ov.interceptBulkStatusChange(items, status, {
          applyNormal: function (normalIds) {
            postBulkStatus(normalIds).finally(() => { applyBtn.disabled = false; });
          },
          onDone: function () { applyBtn.disabled = false; }
        });
        if (taken) return;
      }
      postBulkStatus(items.map(function (it) { return it.orderId; }))
        .finally(() => { applyBtn.disabled = false; });
    });
    }

    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        const orderIds = selectedOrderIds();
        if (orderIds.length === 0) {
          alert('복사할 주문을 선택하세요.');
          return;
        }
        if (!confirm('선택한 ' + orderIds.length + '건을 새 주문번호로 복사하시겠습니까?')) {
          return;
        }
        copyBtn.disabled = true;
        fetch('/api/orders/copy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
          body: JSON.stringify({ order_ids: orderIds })
        })
          .then(r => r.json().then(data => ({ ok: r.ok, data })))
          .then(result => {
            const data = result.data || {};
            if (!result.ok || !data.success) {
              alert(data.message || '주문 복사에 실패했습니다.');
              return;
            }
            const copied = Array.isArray(data.orders) ? data.orders : [];
            if (copied.length === 1 && copied[0].new_order_id) {
              window.location.href = '/edit/' + encodeURIComponent(copied[0].new_order_id) + '?open=erp-order';
              return;
            }
            const newIds = copied.map(item => '#' + item.new_order_id).join(', ');
            alert('주문 복사 완료: ' + newIds);
            window.location.reload();
          })
          .catch(() => alert('요청 중 오류가 발생했습니다.'))
          .finally(() => { copyBtn.disabled = false; });
      });
    }
  })();

  // 실측일/시공일 인라인 편집: 변경 시 확인 후 API 저장 (오입력 방지)
  const fieldLabelByField = { 'measurement_date': '실측일', 'scheduled_date': '시공일' };
  document.querySelectorAll('.erp-dashboard-date-input').forEach(function (input) {
    input.addEventListener('change', function () {
      const orderId = this.getAttribute('data-order-id');
      const field = this.getAttribute('data-field');
      const value = (this.value || '').trim();
      if (!orderId || !field) return;
      const prevValue = this.getAttribute('data-prev-value') || '';
      const label = fieldLabelByField[field] || field;
      const msg = value
        ? label + '을(를) ' + value + '(으)로 변경하시겠습니까?'
        : label + '을(를) 비우시겠습니까?';
      if (!window.confirm(msg)) {
        this.value = prevValue || '';
        return;
      }
      fetch('/api/update_order_field', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify({ order_id: parseInt(orderId, 10), field: field, value: value })
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data.success) {
            input.setAttribute('data-prev-value', value);
          } else {
            alert(data.message || '저장에 실패했습니다.');
            input.value = prevValue || '';
          }
        })
        .catch(function () {
          alert('요청 중 오류가 발생했습니다.');
          input.value = prevValue || '';
        });
    });
    input.setAttribute('data-prev-value', input.value || '');
  });
}

function fomsErpDashboardScheduleMainInit() {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', fomsErpDashboardInitMain);
  } else {
    fomsErpDashboardInitMain();
  }
}

export function startDashboardDetail(): void {
  offer('loadOrderDetail', loadOrderDetail, { forOldScripts: true });
  offer('safeJsonFetch', safeJsonFetch, { forOldScripts: true });
  fomsErpDashboardScheduleMainInit();

          document.addEventListener('foms:erp-shell-fragment-swapped', function () {
            if (document.querySelector('#main-content .erp-dashboard')) {
              fomsErpDashboardInitMain();
            }
          });
}
