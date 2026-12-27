// AS 대시보드 페이지 모듈 (Batch 5: as_dashboard_body.html inline → static 이동, verbatim).
// erp-shell activateScripts가 fragment swap마다 이 src를 재실행한다(기존 inline과 동일 동작). idempotent(AbortController) 유지.
// Jinja 주입값(compact_search_q/as_tab)은 #as-dashboard-config의 data-* 속성으로 전달받는다.
  (function () {
    function initAsDashboard() {
    // 브리핑 보드 등에서 focus_order 파라미터로 진입 시 해당 주문 행/카드로 스크롤 및 하이라이트
    (function () {
      const urlParams = new URLSearchParams(window.location.search);
      const focusOrder = urlParams.get('focus_order');
      if (!focusOrder) return;
      setTimeout(function () {
        const row = document.querySelector('tr[data-order-id="' + focusOrder + '"]');
        const card = document.querySelector('.erp-pro-order-card[data-order-id="' + focusOrder + '"]');
        const el = row || card;
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
          el.classList.add('table-info');
          setTimeout(function () { el.classList.remove('table-info'); }, 2500);
        }
      }, 400);
    })();

    // T15 과도기 힌트 배너 — "AS 내용"이 타임라인으로 바뀐 것을 닫을 때까지 알린다.
    // 싱글톤 가드를 쓰지 않는 이유: 배너는 fragment swap 마다 새 엘리먼트로 다시 렌더되므로
    // 리스너도 그 엘리먼트에 새로 붙어야 한다(전역 리스너가 아니라 누수도 없다).
    // 닫음 정본은 쿠키다 — 서버가 쿠키를 읽어 아예 안 그리므로 첫 그림 뒤 배너가 끼어들어
    // 아래 단추를 미는 일이 없다(2026-11-16 폰 실측: d-none → 1.1초 뒤 노출로 단추 19개가 68px 밀림).
    // 여기 왔는데 이미 닫은 기록이 있으면 = 쿠키 생기기 전 localStorage 로 닫은 사람(1회 옮김)이거나
    // 쿠키 전의 옛 조각을 다시 그린 경우라 쿠키를 쓰고 지운다.
    // localStorage 접근은 사생활 모드/서드파티 쿠키 차단에서 SecurityError 를 던진다. 여기가
    // initAsDashboard 최상단이라 예외가 새면 대시보드 JS 전체(토스트·날짜 저장·quick-add·
    // 프리셋)가 죽는다. 아래 catch 는 에러 숨기기가 아니라 **예상된 브라우저 상태의 폴백**이다:
    //   읽기 실패 → "아직 안 닫음"으로 본다(안내 누락보다 재노출이 낫다)
    //   쓰기 실패 → 저장만 포기하고 세션 내 제거는 유지한다(다음 방문에 다시 뜬다)
    (function () {
      const banner = document.getElementById('as-timeline-hint');
      if (!banner) return;
      const HINT_KEY = 'foms_as_timeline_hint_dismissed';
      function rememberDismissed() {
        try {
          document.cookie = HINT_KEY + '=1; path=/; max-age=31536000; SameSite=Lax';
        } catch (storageErr) {
          console.warn('[as-dashboard] 힌트 확인 저장 실패 — 다음 방문에 다시 표시됨', storageErr);
        }
      }
      const cookieDismissed = document.cookie.split('; ').indexOf(HINT_KEY + '=1') !== -1;
      let legacyDismissed = false;
      try {
        legacyDismissed = localStorage.getItem(HINT_KEY) === '1';
      } catch (storageErr) {
        legacyDismissed = false; // 저장소 차단 — 쿠키 값만으로 판정한다
      }
      if (cookieDismissed || legacyDismissed) { rememberDismissed(); banner.remove(); return; }
      const dismiss = banner.querySelector('.as-timeline-hint__dismiss');
      if (dismiss) dismiss.addEventListener('click', function () {
        rememberDismissed();
        banner.remove(); // 저장 성공 여부와 무관하게 이번 세션에서는 사라진다
      });
    })();

    const toastEl = document.getElementById('saveToast');
    const toast = new bootstrap.Toast(toastEl, { delay: 2000 });
    const toastMsg = document.getElementById('toastMessage');
    const _asCfgEl = document.getElementById('as-dashboard-config');
    const currentAsTab = (_asCfgEl && _asCfgEl.dataset.currentAsTab) || 'incomplete';

    /**
     * 현재 화면의 검색어(공백제거·소문자)를 config 엘리먼트에서 매번 읽는다.
     *
     * 싱글톤 가드(window.__FOMS_AS_*_BOUND)로 1회만 등록되는 위임 핸들러는 최초 init의
     * 클로저를 계속 쓴다 — 값을 상수로 잡아두면 fragment 스왑으로 검색어가 바뀐 뒤에도
     * 옛 검색어를 칠하게 된다. config 엘리먼트는 스왑마다 새로 렌더되므로 읽기 시점에 조회한다.
     */
    function getSearchQueryCompact() {
      const cfg = document.getElementById('as-dashboard-config');
      return (cfg && cfg.dataset.searchQueryCompact) || '';
    }
    const dateFieldSaveState = new Map();
    const previousAsDashboardController = window.__fomsAsDashboardAbortController;
    if (previousAsDashboardController && typeof previousAsDashboardController.abort === 'function') {
      previousAsDashboardController.abort();
    }
    const asDashboardAbortController = typeof AbortController !== 'undefined'
      ? new AbortController()
      : null;
    window.__fomsAsDashboardAbortController = asDashboardAbortController;

    function addAsDashboardListener(target, type, handler, options) {
      if (!target || !target.addEventListener) return;
      /** Normalize addEventListener 4th arg: boolean useCapture must stay capture when merging AbortSignal. */
      let listenerOptions;
      if (options === true || options === false) {
        listenerOptions = { capture: options };
      } else if (options && typeof options === 'object') {
        listenerOptions = Object.assign({}, options);
      } else {
        listenerOptions = options;
      }
      if (asDashboardAbortController) {
        if (listenerOptions && typeof listenerOptions === 'object') {
          listenerOptions.signal = listenerOptions.signal || asDashboardAbortController.signal;
        } else {
          target.addEventListener(type, handler, { signal: asDashboardAbortController.signal });
          return;
        }
      }
      target.addEventListener(type, handler, listenerOptions);
    }

    // 주문 식별자는 **행 컨테이너에만** 싣는다(데스크톱 `tr`, 모바일 카드). 예전엔 행 안의
    // 버튼·입력·셀마다 data-order-id 를 복제해 AS fragment 한 장에 1,271개가 실렸다
    // (2026-08-13 실측, 행당 22개). 자손은 컨테이너에서 역참조한다.
    //
    // 같은 주문이 데스크톱 표와 모바일 카드 두 표면에 동시에 렌더되므로, 한 주문의 스코프는
    // 항상 복수일 수 있다. 상태 동기화(미결 토글·도면 체크·날짜 저장)는 두 표면을 모두
    // 갱신해야 하므로 querySelectorAll 결과를 전부 훑는다 — 예전 `.cls[data-order-id="x"]`
    // 전역 선택자와 같은 집합이다.
    function getOrderScopes(orderId) {
      if (!orderId) return [];
      return Array.from(document.querySelectorAll(`[data-order-id="${orderId}"]`));
    }

    function findInOrderScopes(orderId, selector) {
      const found = [];
      getOrderScopes(orderId).forEach((scope) => {
        if (scope.matches(selector) && found.indexOf(scope) === -1) found.push(scope);
        scope.querySelectorAll(selector).forEach((el) => {
          if (found.indexOf(el) === -1) found.push(el);
        });
      });
      return found;
    }

    function findOneInOrderScopes(orderId, selector) {
      const all = findInOrderScopes(orderId, selector);
      return all.length ? all[0] : null;
    }

    // 자손 엘리먼트 → 소속 주문 id. 자기 자신이 아직 속성을 들고 있으면 그대로 쓰고
    // (타임라인 fragment 루트·설정 노드처럼 행 밖에 있는 소비자와 호환), 없으면 컨테이너를 탄다.
    function orderIdOf(el) {
      if (!el) return '';
      if (el.dataset && el.dataset.orderId) return el.dataset.orderId;
      const host = el.closest ? el.closest('[data-order-id]') : null;
      return host && host.dataset ? (host.dataset.orderId || '') : '';
    }

    function getDateInputsForOrder(orderId, field) {
      if (!orderId || !field) return [];
      return findInOrderScopes(orderId, `.editable-date-as[data-field="${field}"]`);
    }

    let asConstructionWorkerOptions = [];
    let asConstructionWorkerOptionsLoaded = false;
    let activeAsConstructionWorkerMenu = null;

    function normalizeAsConstructionWorkers(value) {
      const rawValues = Array.isArray(value)
        ? value
        : String(value || '').replace(/\n/g, ',').split(',');
      const workers = [];
      rawValues.forEach((item) => {
        const rawName = item && typeof item === 'object'
          ? (item.name || item.text || item.value || '')
          : item;
        const name = String(rawName || '').trim();
        if (name && !workers.includes(name)) workers.push(name);
      });
      return workers;
    }

    function formatAsConstructionWorkers(value) {
      return normalizeAsConstructionWorkers(value).join(', ');
    }

    function constructionWorkersEqual(left, right) {
      const a = normalizeAsConstructionWorkers(left);
      const b = normalizeAsConstructionWorkers(right);
      return a.length === b.length && a.every((value, index) => value === b[index]);
    }

    function escapeAsConstructionWorkerHtml(value) {
      return String(value || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function getConstructionWorkerList(node) {
      return node ? node.closest('.as-construction-worker-list') : null;
    }

    function getConstructionWorkerListsForOrder(orderId) {
      if (!orderId) return [];
      return findInOrderScopes(orderId, '.as-construction-worker-list');
    }

    function getConstructionWorkerRows(list) {
      return list ? Array.from(list.querySelectorAll('.as-construction-worker-row')) : [];
    }

    function syncConstructionWorkerRowState(row) {
      if (!row) return '';
      const input = row.querySelector('.as-construction-worker-input');
      const view = row.querySelector('.as-construction-worker-view');
      const value = formatAsConstructionWorkers(input ? input.value : '');
      if (view) view.textContent = value;
      if (input) input.value = value;
      row.classList.toggle('has-value', !!value);
      row.classList.toggle('editing', !value);
      return value;
    }

    function getConstructionWorkerValuesFromList(list) {
      return normalizeAsConstructionWorkers(
        getConstructionWorkerRows(list).map((row) => {
          const input = row.querySelector('.as-construction-worker-input');
          const view = row.querySelector('.as-construction-worker-view');
          return input ? input.value : (view ? view.textContent : '');
        })
      );
    }

    function buildAsConstructionWorkerRow(list, value, editing = false) {
      const orderId = orderIdOf(list);
      const datalistId = list && list.dataset ? (list.dataset.datalistId || '') : '';
      const placeholder = list && list.dataset ? (list.dataset.placeholder || '시공자') : '시공자';
      const normalizedValue = formatAsConstructionWorkers(value);
      const escapedValue = escapeAsConstructionWorkerHtml(normalizedValue);
      const li = document.createElement('li');
      li.className = 'as-construction-worker-row' + (normalizedValue && !editing ? ' has-value' : ' editing');
      li.innerHTML =
        '<span class="as-construction-worker-view">' + escapedValue + '</span>' +
        '<div class="as-construction-worker-edit">' +
        '<input type="text" class="form-control form-control-sm as-construction-worker-input"' +
        ' data-order-id="' + escapeAsConstructionWorkerHtml(orderId) + '"' +
        ' data-field="construction_workers"' +
        ' value="' + escapedValue + '"' +
        ' placeholder="' + escapeAsConstructionWorkerHtml(placeholder) + '"' +
        (datalistId ? ' list="' + escapeAsConstructionWorkerHtml(datalistId) + '"' : '') +
        ' lang="ko">' +
        '<div class="as-construction-worker-action-stack">' +
        '<button type="button" class="btn btn-sm btn-outline-secondary as-btn-load-saved-worker" title="저장된 값 불러오기"><i class="fas fa-list"></i></button>' +
        '<button type="button" class="btn btn-sm btn-outline-danger as-btn-remove-construction-worker" title="삭제">&times;</button>' +
        '</div></div>';
      return li;
    }

    function setConstructionWorkerLists(orderId, workers) {
      const normalizedWorkers = normalizeAsConstructionWorkers(workers);
      const savedText = formatAsConstructionWorkers(normalizedWorkers);
      getConstructionWorkerListsForOrder(orderId).forEach((list) => {
        getConstructionWorkerRows(list).forEach((row) => row.remove());
        const actionsRow = list.querySelector('.as-construction-worker-actions-row');
        normalizedWorkers.forEach((worker) => {
          list.insertBefore(buildAsConstructionWorkerRow(list, worker, false), actionsRow || null);
        });
        list.dataset.savedValue = savedText;
        list.classList.remove('show-add-actions');
      });
    }

    function updateConstructionWorkerDatalist() {
      const datalist = document.getElementById('datalist-construction-workers');
      if (!datalist) return;
      datalist.innerHTML = '';
      asConstructionWorkerOptions.forEach((name) => {
        const option = document.createElement('option');
        option.value = name;
        datalist.appendChild(option);
      });
    }

    async function loadConstructionWorkerOptions() {
      if (asConstructionWorkerOptionsLoaded) return asConstructionWorkerOptions;
      const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
      const data = await res.json();
      if (!data.success) {
        throw new Error(data.message || '저장된 시공자 목록을 불러오지 못했습니다.');
      }
      // 고르기 목록 = 시공자 + AS 기사(출고 설정에 따로 둔 이름, 2026-11-23) — AS 는 둘 다 갈 수 있다.
      asConstructionWorkerOptions = normalizeAsConstructionWorkers(
        ((data.settings && data.settings.construction_workers) || [])
          .concat((data.settings && data.settings.as_technicians) || [])
      );
      asConstructionWorkerOptionsLoaded = true;
      updateConstructionWorkerDatalist();
      return asConstructionWorkerOptions;
    }

    async function saveConstructionWorkersList(list) {
      const orderId = orderIdOf(list);
      if (!list || !orderId) return { success: false, skipped: true };
      const previousWorkers = normalizeAsConstructionWorkers(list.dataset.savedValue || '');
      const nextWorkers = getConstructionWorkerValuesFromList(list);
      if (constructionWorkersEqual(previousWorkers, nextWorkers)) {
        setConstructionWorkerLists(orderId, previousWorkers);
        return { success: true, skipped: true };
      }
      if (previousWorkers.length) {
        const nextLabel = nextWorkers.length ? nextWorkers.join(', ') : '공란';
        const confirmed = window.confirm(
          '현재 출고 대시보드 시공자: ' +
          previousWorkers.join(', ') +
          '. ' +
          nextLabel +
          '(으)로 변경하시겠습니까?'
        );
        if (!confirmed) {
          setConstructionWorkerLists(orderId, previousWorkers);
          return { success: false, cancelled: true };
        }
      }

      const relatedLists = getConstructionWorkerListsForOrder(orderId);
      relatedLists.forEach((targetList) => {
        targetList.querySelectorAll('input, button').forEach((el) => { el.disabled = true; });
      });
      try {
        const data = await saveOrderFieldDirect(orderId, 'construction_workers', nextWorkers);
        const savedWorkers = normalizeAsConstructionWorkers(
          Object.prototype.hasOwnProperty.call(data, 'construction_workers')
            ? data.construction_workers
            : (Object.prototype.hasOwnProperty.call(data, 'normalized_value') ? data.normalized_value : nextWorkers)
        );
        setConstructionWorkerLists(orderId, savedWorkers);
        showFeedback('시공자가 저장되었습니다.');
        return data;
      } catch (err) {
        setConstructionWorkerLists(orderId, previousWorkers);
        showFeedback('저장 실패: ' + String(err?.message || err || ''), true);
        throw err;
      } finally {
        relatedLists.forEach((targetList) => {
          targetList.querySelectorAll('input, button').forEach((el) => { el.disabled = false; });
        });
      }
    }

    function closeAsConstructionWorkerMenu() {
      if (activeAsConstructionWorkerMenu) {
        activeAsConstructionWorkerMenu.remove();
        activeAsConstructionWorkerMenu = null;
      }
    }

    async function openAsConstructionWorkerMenu(button, input) {
      closeAsConstructionWorkerMenu();
      try {
        const options = await loadConstructionWorkerOptions();
        if (!options.length) {
          showFeedback('저장된 시공자가 없습니다.', true);
          return;
        }
        const menu = document.createElement('div');
        menu.className = 'as-construction-worker-menu';
        options.forEach((name) => {
          const item = document.createElement('button');
          item.type = 'button';
          item.className = 'as-construction-worker-menu__item';
          item.textContent = name;
          item.addEventListener('click', function () {
            input.value = name;
            closeAsConstructionWorkerMenu();
            const row = input.closest('.as-construction-worker-row');
            const list = getConstructionWorkerList(input);
            if (row) syncConstructionWorkerRowState(row);
            if (list) saveConstructionWorkersList(list).catch(() => {});
          });
          menu.appendChild(item);
        });
        const wrap = button.closest('.as-construction-worker-edit') || button.parentElement;
        if (!wrap) return;
        wrap.appendChild(menu);
        activeAsConstructionWorkerMenu = menu;
      } catch (err) {
        showFeedback('저장된 값 불러오기 실패: ' + String(err?.message || err || ''), true);
      }
    }

    function closeAsConstructionWorkerAddActions(exceptNode) {
      document.querySelectorAll('.as-construction-worker-list.show-add-actions').forEach((list) => {
        if (exceptNode && list.contains(exceptNode)) return;
        list.classList.remove('show-add-actions');
      });
    }

    function focusAsConstructionWorkerInput(row) {
      const input = row && row.querySelector('.as-construction-worker-input');
      if (!input) return;
      input.focus();
      try {
        input.select();
      } catch (err) {
        // Selection can fail in older browsers while focus still succeeds.
      }
    }

    function getTableRowForOrder(orderId) {
      return orderId ? document.querySelector(`tr[data-order-id="${orderId}"]`) : null;
    }

    function getCardForOrder(orderId) {
      return orderId ? document.querySelector(`.erp-pro-order-card[data-order-id="${orderId}"]`) : null;
    }

    function buildAsDashboardUrl(overrides = {}) {
      const currentParams = new URLSearchParams(window.location.search);
      const params = new URLSearchParams();
      ['tab', 'focus_order', 'sort_dir', 'mine', 'status', 'billing', 'q', 'date'].forEach((key) => {
        const value = currentParams.get(key);
        if (value) {
          params.set(key, value);
        }
      });
      Object.entries(overrides).forEach(([key, value]) => {
        if (value == null || value === '') {
          params.delete(key);
        } else {
          params.set(key, String(value));
        }
      });
      params.delete('page');
      const queryString = params.toString();
      return queryString ? `/erp/as?${queryString}` : '/erp/as';
    }

    function collectHighlightTextNodes(root) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      const nodes = [];
      let absoluteStart = 0;
      let currentNode = walker.nextNode();
      while (currentNode) {
        const text = currentNode.nodeValue || '';
        const length = text.length;
        nodes.push({
          node: currentNode,
          text: text,
          start: absoluteStart,
          end: absoluteStart + length,
        });
        absoluteStart += length;
        currentNode = walker.nextNode();
      }
      return nodes;
    }

    function findCompactMatchesInWholeText(text, compactNeedle) {
      const source = String(text || '');
      if (!source || !compactNeedle) return [];
      const compactChars = [];
      const indexMap = [];
      for (let i = 0; i < source.length; i += 1) {
        const ch = source[i];
        if (/\s/.test(ch)) continue;
        compactChars.push(ch.toLowerCase());
        indexMap.push(i);
      }
      const compactSource = compactChars.join('');
      if (!compactSource) return [];
      const matches = [];
      let startAt = 0;
      while (startAt < compactSource.length) {
        const hit = compactSource.indexOf(compactNeedle, startAt);
        if (hit === -1) break;
        const start = indexMap[hit];
        const end = indexMap[hit + compactNeedle.length - 1] + 1;
        matches.push([start, end]);
        startAt = hit + compactNeedle.length;
      }
      return matches;
    }

    function mergeHighlightRanges(ranges) {
      if (!ranges.length) return [];
      const sorted = ranges
        .map(([start, end]) => [start, end])
        .sort((a, b) => a[0] - b[0]);
      const merged = [sorted[0]];
      for (let i = 1; i < sorted.length; i += 1) {
        const current = sorted[i];
        const prev = merged[merged.length - 1];
        if (current[0] <= prev[1]) {
          prev[1] = Math.max(prev[1], current[1]);
        } else {
          merged.push(current);
        }
      }
      return merged;
    }

    function replaceNodeWithHighlightRanges(textNode, text, ranges) {
      if (!textNode || !ranges.length) return false;
      const mergedRanges = mergeHighlightRanges(ranges);
      const frag = document.createDocumentFragment();
      let cursor = 0;
      mergedRanges.forEach(([start, end]) => {
        if (start > cursor) {
          frag.appendChild(document.createTextNode(text.slice(cursor, start)));
        }
        const mark = document.createElement('mark');
        mark.className = 'as-search-highlight';
        mark.textContent = text.slice(start, end);
        frag.appendChild(mark);
        cursor = end;
      });
      if (cursor < text.length) {
        frag.appendChild(document.createTextNode(text.slice(cursor)));
      }
      textNode.parentNode.replaceChild(frag, textNode);
      return true;
    }

    /**
     * 정적 텍스트 요소(타임라인 본문·셀 요약) 안의 검색어를 <mark>로 감싼다.
     *
     * 구 리치에디터 전용 하이라이트에서 편집 가능 전제만 뺀 축약판이다. 정적 DOM은
     * 편집으로 바뀌지 않으므로 "지우고 다시 칠하기"가 필요 없고, 재적용은 dataset 가드로 막는다
     * (중첩 <mark> 방지). 표시 여부(offsetParent) 검사도 뺐다 — PC 표/모바일 카드가 코호트에
     * 따라 CSS로 숨겨질 뿐이라, 숨은 채 칠해 두는 편이 resize 재계산보다 싸다.
     */
    function applyStaticHighlight(el) {
      if (!el || el.dataset.highlightApplied === '1') return;
      const needle = getSearchQueryCompact();
      if (!needle) return;
      const matchRanges = findCompactMatchesInWholeText(el.textContent || '', needle);
      if (!matchRanges.length) return;
      let applied = false;
      collectHighlightTextNodes(el).forEach((item) => {
        if (!item.text) return;
        const localRanges = [];
        matchRanges.forEach(([start, end]) => {
          const overlapStart = Math.max(start, item.start);
          const overlapEnd = Math.min(end, item.end);
          if (overlapStart < overlapEnd) {
            localRanges.push([overlapStart - item.start, overlapEnd - item.start]);
          }
        });
        if (replaceNodeWithHighlightRanges(item.node, item.text, localRanges)) {
          applied = true;
        }
      });
      el.dataset.highlightApplied = applied ? '1' : '0';
    }

    /** 타임라인 정적 텍스트에 검색어 하이라이트 적용(fragment/optimistic 주입 후 재호출). */
    function highlightTimelineStatic(root) {
      if (!getSearchQueryCompact()) return;
      (root || document)
        .querySelectorAll('.as-tl-item__body, .as-tl-cell__anchor, .as-tl-cell__recent')
        .forEach(applyStaticHighlight);
    }

    async function saveOrderFieldDirect(orderId, fieldName, newValue) {
      const res = await fetch('/api/update_order_field', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order_id: orderId,
          field_name: fieldName,
          new_value: newValue
        })
      });
      const data = await res.json();
      if (!data.success) {
        throw new Error(data.message || '주문 정보 저장 실패');
      }
      return data;
    }

    // ── 방문 가능시간 팝오버 (칩 클릭 편집) ─────────────────────────────
    // 서버 SSOT: foms/services/orders/as_availability.py (라벨·허용값 동기 필수)
    (function initAsAvailabilityPopover() {
      if (window.__asAvailPopoverWired) return; // fragment 재실행 가드
      window.__asAvailPopoverWired = true;
      const DAY_OPTS = [['any', '무관'], ['weekday', '평일'], ['weekend', '주말']];
      const TIME_OPTS = [['any', '무관'], ['am', '오전'], ['pm', '오후'], ['evening', '저녁']];
      const DAY_LABELS = { any: '요일무관', weekday: '평일', weekend: '주말' };
      const TIME_LABELS = { any: '시간무관', am: '오전', pm: '오후', evening: '저녁' };
      let pop = null;

      function availLabel(v) {
        if (!v) return '';
        const parts = [DAY_LABELS[v.days] || '', TIME_LABELS[v.time] || ''].filter(Boolean);
        let label = parts.join('·');
        if (v.note) label = label ? `${label} (${v.note})` : `(${v.note})`;
        return label;
      }

      function closePop() {
        if (pop) { pop.remove(); pop = null; }
      }

      function segmentHtml(name, opts, current) {
        return opts.map(([val, label]) =>
          `<button type="button" class="erp-as-avail-pop__opt${val === current ? ' is-active' : ''}"
             data-seg="${name}" data-val="${val}">${label}</button>`).join('');
      }

      function applyChipState(orderId, value) {
        findInOrderScopes(orderId, '.erp-as-avail-chip').forEach((chip) => {
          chip.dataset.availDays = value ? value.days : '';
          chip.dataset.availTime = value ? value.time : '';
          chip.dataset.availNote = value && value.note ? value.note : '';
          chip.classList.toggle('erp-as-avail-chip--set', !!value);
          const labelEl = chip.querySelector('.erp-as-avail-chip__label');
          // 모바일 v2 카드 칩만 문구가 길다('방문 가능 · 평일·오후' / '방문 가능 시간 입력') —
          // 칩이 data-avail-label-* 로 들고 온다. 없으면 PC·회차 차트 기존 문구 그대로.
          const prefix = chip.dataset.availLabelPrefix || '';
          const emptyText = chip.dataset.availLabelEmpty || '가능시간';
          if (labelEl) labelEl.textContent = value ? `${prefix}${availLabel(value)}` : emptyText;
        });
      }

      async function saveAvailability(orderId, value) {
        const res = await fetch('/api/update_order_field', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ order_id: orderId, field: 'as_visit_availability', value })
        });
        const data = await res.json();
        if (!data.success) throw new Error(data.message || '가능시간 저장 실패');
        return data;
      }

      function openPop(chip) {
        closePop();
        const orderId = orderIdOf(chip);
        const state = {
          days: chip.dataset.availDays || 'any',
          time: chip.dataset.availTime || 'any',
          note: chip.dataset.availNote || ''
        };
        pop = document.createElement('div');
        pop.className = 'erp-as-avail-pop';
        pop.innerHTML =
          `<div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">요일</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('days', DAY_OPTS, state.days)}</div></div>
           <div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">시간</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('time', TIME_OPTS, state.time)}</div></div>
           <input type="text" class="erp-pro-input erp-as-avail-pop__note" maxlength="80"
             placeholder="메모 (예: 3시 이후, 경비실 경유)">
           <div class="erp-as-avail-pop__actions">
             <button type="button" class="erp-pro-btn erp-pro-btn--ghost" data-act="clear">초기화</button>
             <button type="button" class="erp-pro-btn erp-pro-btn--primary" data-act="save">저장</button>
           </div>`;
        pop.querySelector('.erp-as-avail-pop__note').value = state.note;
        document.body.appendChild(pop);
        const rect = chip.getBoundingClientRect();
        // 화면 크기(--foms-ui-zoom)가 붙으면 rect · scroll · innerWidth 는 보이는 px, style 은 배율 전 px 다.
        const uiZoom = (window.fomsUiZoom ? window.fomsUiZoom() : 1);
        const popW = (pop.offsetWidth || 240) * uiZoom;
        const left = Math.max(8, Math.min(window.scrollX + rect.left, window.scrollX + window.innerWidth - popW - 8));
        pop.style.top = `${(window.scrollY + rect.bottom + 4) / uiZoom}px`;
        pop.style.left = `${left / uiZoom}px`;

        pop.addEventListener('click', async (e) => {
          const seg = e.target.closest('[data-seg]');
          if (seg) {
            state[seg.dataset.seg] = seg.dataset.val;
            seg.parentElement.querySelectorAll('.erp-as-avail-pop__opt').forEach((b) =>
              b.classList.toggle('is-active', b === seg));
            return;
          }
          const act = e.target.closest('[data-act]');
          if (!act) return;
          const isClear = act.dataset.act === 'clear';
          const value = isClear ? null : {
            days: state.days,
            time: state.time,
            note: pop.querySelector('.erp-as-avail-pop__note').value.trim()
          };
          try {
            const data = await saveAvailability(orderId, value);
            // 서버 에코 키는 normalized_value (초기화면 "")
            const saved = (data.normalized_value && typeof data.normalized_value === 'object')
              ? data.normalized_value : null;
            applyChipState(orderId, saved);
            // 회차 차트가 열려 있으면 상태 카드 현재값·이력(system 로그)도 함께 갱신.
            if (typeof window.__fomsRefreshRoundChart === 'function') {
              window.__fomsRefreshRoundChart(orderId);
            }
            showFeedback(isClear ? '가능시간을 초기화했습니다.' : '가능시간을 저장했습니다.');
          } catch (err) {
            showFeedback(err.message || '가능시간 저장 실패', true);
          }
          closePop();
        });
      }

      document.addEventListener('click', (e) => {
        const chip = e.target.closest('.erp-as-avail-chip');
        if (chip) {
          e.preventDefault();
          e.stopPropagation();
          const chipOrderId = orderIdOf(chip);
          if (pop && pop.dataset.forOrder === chipOrderId) { closePop(); return; }
          openPop(chip);
          if (pop) pop.dataset.forOrder = chipOrderId;
          return;
        }
        if (pop && !pop.contains(e.target)) closePop();
      });
      document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closePop(); });
    })();

    function getDateFieldSaveState(input) {
      const key = `${orderIdOf(input)}:${input.dataset.field}`;
      let state = dateFieldSaveState.get(key);
      if (!state) {
        state = {
          savedValue: input.value || '',
          pendingValue: null,
          pendingSavePromise: null,
        };
        dateFieldSaveState.set(key, state);
      }
      return state;
    }

    function hasPendingDateFieldChange(input) {
      if (!input) return false;
      const state = getDateFieldSaveState(input);
      return (input.value || '') !== state.savedValue;
    }

    function setSalesDeliveryButtons(orderId, isActive) {
      findInOrderScopes(orderId, '.as-sales-delivery-btn').forEach((btn) => {
        btn.dataset.salesDeliveryActive = isActive ? '1' : '0';
        btn.textContent = `${isActive ? '☑' : '☐'} 영업/전달`;
        btn.classList.toggle('btn-warning', !!isActive);
        btn.classList.toggle('btn-outline-warning', !isActive);
      });
    }

    function setAsBlueprintCheckboxes(orderId, isChecked) {
      findInOrderScopes(orderId, '.as-blueprint-checkbox').forEach((input) => {
        input.checked = !!isChecked;
      });
    }

    function setAsPendingButtonState(orderId, asPending) {
      findInOrderScopes(orderId, '.as-pending-btn').forEach((btn) => {
        btn.dataset.asPending = asPending ? '1' : '0';
        // v2 하단 칩은 아이콘 + <span> 글자다 — textContent 로 덮으면 아이콘이 지워진다.
        const label = btn.querySelector('span');
        if (label) label.textContent = asPending ? '미결 해제' : '미결';
        else btn.textContent = asPending ? '미결 해제' : '미결';
        btn.title = asPending ? '미결 표시 해제' : '미결 표시';
        btn.classList.toggle('erp-as-pending-btn--active', !!asPending);
      });
    }

    /**
     * 모바일 v2 카드의 미결 버튼은 하단 빠른 작업 줄(footer) 칩이다(서버 렌더 조건 = 방문일 있음).
     * 방문 타일은 투명 date 입력이 통째로 덮으므로 거기에 레거시 절대배치 버튼을 붙이면
     * 눌리지 않는다 — 방문일이 생기고 없어질 때 footer 칩을 넣고 뺀다(템플릿과 같은 마크업).
     */
    function syncV2FooterPendingButton(card, orderId, hasVisitDate) {
      const actions = card.querySelector('.erp-as-mobile-card__actions');
      if (!actions) return;
      const existingBtn = actions.querySelector('.as-pending-btn');
      if (hasVisitDate && !existingBtn) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'erp-as-mobile-card__action erp-as-mobile-card__action--pending erp-as-pending-btn as-pending-btn';
        btn.dataset.asPending = '0';
        btn.title = '미결 표시';
        const icon = document.createElement('i');
        icon.className = 'fas fa-circle-exclamation';
        icon.setAttribute('aria-hidden', 'true');
        const label = document.createElement('span');
        label.textContent = '미결';
        btn.appendChild(icon);
        btn.appendChild(label);
        // 템플릿 순서(사진 → 미결 → 전화 → 편집)를 지킨다.
        const photosBtn = actions.querySelector('.as-photos-btn');
        actions.insertBefore(btn, photosBtn ? photosBtn.nextSibling : actions.firstChild);
      }
      if (!hasVisitDate && existingBtn) {
        existingBtn.remove();
      }
    }

    function syncVisitPendingButtons(orderId, hasVisitDate) {
      [getTableRowForOrder(orderId), getCardForOrder(orderId)].forEach((container) => {
        if (!container) return;
        if (container.classList.contains('erp-as-mobile-card--v2')) {
          syncV2FooterPendingButton(container, orderId, hasVisitDate);
          return;
        }
        const visitContainer = container.querySelector('.erp-as-visit-cell');
        if (!visitContainer) return;
        const existingBtn = visitContainer.querySelector('.as-pending-btn');
        if (hasVisitDate && !existingBtn) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'erp-as-pending-btn as-pending-btn';
          btn.dataset.orderId = orderId;
          btn.dataset.asPending = '0';
          btn.title = '미결 표시';
          btn.textContent = '미결';
          visitContainer.appendChild(btn);
        }
        if (!hasVisitDate && existingBtn) {
          existingBtn.remove();
        }
      });
    }

    // ── 모바일 v2 날짜 타일(A안 2단 날짜) 표기 ─────────────────────────────
    // 표기 규칙 SSOT = foms/services/as_dashboard_display.py build_as_mobile_date_view
    // (첫 렌더). 여기는 저장 직후 같은 규칙으로 다시 그린다 — 한쪽만 바꾸면 새로고침 전후
    // 글자가 달라진다. 'YYYY-MM-DD' 는 손으로 쪼갠다: new Date(iso) 는 UTC 자정으로 읽혀
    // 기기 시간대에 따라 하루 밀린다. '오늘'은 브라우저 시계가 아니라 서버 KST 값
    // (#as-dashboard-config[data-as-today])이다.
    const AS_TILE_WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
    const AS_TILE_DAY_MS = 86400000;

    function parseAsIsoDate(value) {
      const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || '').trim());
      if (!m) return null;
      const y = Number(m[1]);
      const mo = Number(m[2]);
      const d = Number(m[3]);
      const utc = Date.UTC(y, mo - 1, d);
      const check = new Date(utc);
      if (check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== d) return null;
      return { y, m: mo, d, utc };
    }

    function getAsTodayParsed() {
      const cfg = document.getElementById('as-dashboard-config');
      return parseAsIsoDate(cfg ? cfg.dataset.asToday : '');
    }

    function formatAsTileDate(parsed) {
      return `${parsed.m}월 ${parsed.d}일 (${AS_TILE_WEEKDAYS[new Date(parsed.utc).getUTCDay()]})`;
    }

    // 타일 머리 오른쪽 칸: 'N일 지남' 배지가 연도 꼬리표보다 우선(좁은 칸에 둘 다 못 넣는다).
    function renderAsTileMeta(tile, input, overdueDays, yearTag) {
      const meta = tile.querySelector('.erp-as-date-tile__meta');
      if (!meta) return;
      meta.textContent = '';
      if (overdueDays > 0) {
        const badge = document.createElement('span');
        badge.className = 'erp-as-date-tile__overdue';
        badge.id = `as-visit-overdue-${orderIdOf(input)}`;
        badge.textContent = `${overdueDays}일 지남`;
        meta.appendChild(badge);
        input.setAttribute('aria-describedby', badge.id);
        return;
      }
      input.removeAttribute('aria-describedby');
      if (yearTag) {
        const tag = document.createElement('span');
        tag.className = 'erp-as-date-tile__year';
        tag.textContent = yearTag;
        meta.appendChild(tag);
      }
    }

    /**
     * 카드 한 장의 방문·완료 타일을 다시 그린다. 완료일이 바뀌면 방문 타일의 '지남' 배지도
     * 바뀌므로 두 타일을 함께 본다. overrideField/overrideValue = 방금 바뀐 필드의 값
     * (응답 동기화 경로는 입력값보다 서버값이 정답이다).
     */
    function refreshAsCardDateTiles(card, overrideField, overrideValue) {
      if (!card) return;
      const today = getAsTodayParsed();
      const inputs = {};
      card.querySelectorAll('.erp-as-date-tile .editable-date-as').forEach((input) => {
        inputs[input.dataset.field] = input;
      });
      const valueOf = (field) => {
        if (field === overrideField) return overrideValue || '';
        return inputs[field] ? (inputs[field].value || '') : '';
      };
      const hasCompleted = !!valueOf('as_completed_date');
      ['as_visit_date', 'as_completed_date'].forEach((field) => {
        const input = inputs[field];
        const tile = input ? input.closest('.erp-as-date-tile') : null;
        if (!tile) return;
        const value = valueOf(field);
        const parsed = parseAsIsoDate(value);
        tile.classList.toggle('is-set', !!value);
        tile.classList.toggle('is-empty', !value);
        const textEl = tile.querySelector('.erp-as-date-tile__text');
        if (textEl) textEl.textContent = value ? (parsed ? formatAsTileDate(parsed) : value) : '날짜 선택';
        let overdueDays = 0;
        if (field === 'as_visit_date' && parsed && today && !hasCompleted && parsed.utc < today.utc) {
          overdueDays = Math.round((today.utc - parsed.utc) / AS_TILE_DAY_MS);
        }
        const yearTag = parsed && today && parsed.y !== today.y ? `${parsed.y}년` : '';
        renderAsTileMeta(tile, input, overdueDays, yearTag);
      });
    }

    function syncDateFieldVisuals(orderId, field, value) {
      const hasValue = !!value;
      const tileCards = [];
      getDateInputsForOrder(orderId, field).forEach((input) => {
        // 모바일 v2 타일은 행 클래스(.erp-pro-order-card__row)가 없다 — 타일 경로로 따로 그린다.
        const tile = input.closest('.erp-as-date-tile');
        if (tile) {
          const card = tile.closest('.erp-as-mobile-card');
          if (card && tileCards.indexOf(card) === -1) tileCards.push(card);
          return;
        }
        const cell = input.closest('td');
        const cardRow = input.closest('.erp-pro-order-card__row');
        if (field === 'as_visit_date') {
          if (cell) cell.classList.toggle('erp-as-visit-cell--set', hasValue);
          if (cardRow) cardRow.classList.toggle('erp-as-visit-row--set', hasValue);
        }
        if (field === 'as_completed_date') {
          if (cell) {
            cell.classList.toggle('erp-as-complete-cell--set', hasValue);
            // "○○ 처리" 글은 그 완료일일 때만 맞다 — 비우거나 날짜를 바꾸면 지운다.
            const doneBy = cell.querySelector('.erp-as-done-by');
            if (doneBy && (!hasValue || doneBy.dataset.doneDate !== String(value))) doneBy.remove();
          }
          if (cardRow) cardRow.classList.toggle('erp-as-complete-row--set', hasValue);
        }
      });
      tileCards.forEach((card) => refreshAsCardDateTiles(card, field, value));
      if (field === 'as_visit_date') {
        syncVisitPendingButtons(orderId, hasValue);
      }
    }

    function syncDateFieldInputs(orderId, field, value) {
      const normalizedValue = value || '';
      getDateInputsForOrder(orderId, field).forEach((input) => {
        input.value = normalizedValue;
        const state = getDateFieldSaveState(input);
        state.savedValue = normalizedValue;
        if (state.pendingValue === normalizedValue) {
          state.pendingValue = null;
        }
      });
      syncDateFieldVisuals(orderId, field, normalizedValue);
    }

    function applyOrderUiFromResponse(orderId, data = {}, options = {}) {
      const updatedField = options.updatedField || '';
      const row = getTableRowForOrder(orderId);
      const card = getCardForOrder(orderId);
      const asPending = data.as_pending === true;
      const status = data.status || 'AS_RECEIVED';
      const statusLabel = data.status_label || (status === 'AS_COMPLETED' ? 'AS 완료' : 'AS 접수');
      const badgeClass = asPending
        ? 'erp-pro-badge erp-pro-badge--pending'
        : (status === 'AS_COMPLETED' ? 'erp-pro-badge erp-pro-badge--success' : 'erp-pro-badge erp-pro-badge--info');
      const badgeText = asPending ? '미결' : statusLabel;

      const rowBadge = row ? row.querySelector('.erp-as-status-cell .erp-pro-badge') : null;
      const cardBadge = card ? card.querySelector('.erp-as-status-badge') : null;
      const cardStageBadge = card ? card.querySelector('.foms-stage-badge[data-order-id]') : null;
      if (rowBadge) {
        rowBadge.textContent = badgeText;
        rowBadge.className = badgeClass;
      }
      if (cardBadge) {
        if (cardBadge.classList.contains('foms-stage-badge')) {
          cardBadge.textContent = badgeText;
          // 서버 규칙(as_stage_badge_modifier)과 한 벌: 완료면 --completed, 그 밖(접수·미결)은 --cs.
          // 예전엔 미결일 때만 --cs 를 켜서 방문일 저장 직후 'AS접수' 배지가 색을 잃고 사라졌다.
          cardBadge.classList.toggle('foms-stage-badge--cs', status !== 'AS_COMPLETED');
          cardBadge.classList.toggle('foms-stage-badge--completed', status === 'AS_COMPLETED');
        } else {
          cardBadge.textContent = badgeText;
          cardBadge.className = `erp-pro-badge erp-as-status-badge ${badgeClass.replace('erp-pro-badge ', '')}`;
        }
      }
      if (cardStageBadge && cardStageBadge !== cardBadge) {
        cardStageBadge.textContent = badgeText;
      }

      if (row) {
        const customerTd = row.querySelector('td:nth-child(7)');
        if (customerTd) customerTd.classList.toggle('erp-as-customer-cell--pending', asPending);
      }
      if (card) {
        card.classList.toggle('is-pending', asPending);
        const customerRow = card.querySelector('.erp-pro-order-card__body .erp-pro-order-card__row')
          || card.querySelector('.erp-as-mobile-card__head');
        if (customerRow) customerRow.classList.toggle('erp-as-customer-row--pending', asPending);
      }

      // 미결(as_pending)만 바꿀 때는 응답에 포함된 as_visit_date로 동기화하면 안 된다.
      // 서버 flat 컬럼이 비어 있는데 화면 입력에는 방문일이 있는 경우 syncVisitPendingButtons가 미결 버튼을 DOM에서 제거한다.
      if (updatedField !== 'as_pending' && Object.prototype.hasOwnProperty.call(data, 'as_visit_date')) {
        syncDateFieldVisuals(orderId, 'as_visit_date', data.as_visit_date || '');
      }
      if (Object.prototype.hasOwnProperty.call(data, 'as_completed_date')) {
        syncDateFieldVisuals(orderId, 'as_completed_date', data.as_completed_date || '');
      }
      if (Object.prototype.hasOwnProperty.call(data, 'sales_delivery')) {
        setSalesDeliveryButtons(orderId, data.sales_delivery === true);
      }
      if (Object.prototype.hasOwnProperty.call(data, 'as_blueprint')) {
        setAsBlueprintCheckboxes(orderId, data.as_blueprint === true);
      }

      setAsPendingButtonState(orderId, asPending);
    }

    /**
     * 미결 토글 낙관적 UI용 페이로드. 미결 해제 시 배지 문구는 완료일 입력 존재 여부로 추정한다.
     */
    function buildOptimisticAsPendingPayload(orderId, nextPending) {
      if (nextPending) {
        return { as_pending: true };
      }
      var completedInput = getDateInputsForOrder(orderId, 'as_completed_date')[0];
      var hasCompleted = !!(completedInput && completedInput.value);
      if (hasCompleted) {
        return { as_pending: false, status: 'AS_COMPLETED', status_label: 'AS 완료' };
      }
      return { as_pending: false, status: 'AS_RECEIVED', status_label: 'AS 접수' };
    }

    /** 낙관적 적용 후 요청 실패 시 원래 표시로 되돌린다. */
    function revertAsPendingAfterFailedRequest(orderId, originallyPending) {
      if (originallyPending) {
        return { as_pending: true };
      }
      return buildOptimisticAsPendingPayload(orderId, false);
    }

    async function saveDateField(input, options = {}) {
      const silent = options.silent === true;
      const redirectAfterComplete = options.redirectAfterComplete === true;
      const orderId = orderIdOf(input);
      const fieldName = input.dataset.field;
      const state = getDateFieldSaveState(input);
      const value = input.value || '';
      if (value === state.savedValue) {
        return { success: true, skipped: true };
      }
      if (state.pendingSavePromise && state.pendingValue === value) {
        return state.pendingSavePromise;
      }
      input.style.backgroundColor = '#fff3cd';
      syncDateFieldVisuals(orderId, fieldName, value);
      const requestPromise = fetch('/api/update_order_field', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order_id: orderId,
          field_name: fieldName,
          new_value: value
        })
      })
        .then(res => res.json())
        .then(data => {
          if (!data.success) {
            throw new Error(data.message || '날짜 저장 실패');
          }
          syncDateFieldInputs(orderId, fieldName, value);
          applyOrderUiFromResponse(orderId, data, { updatedField: fieldName });
          if (!silent) {
            showFeedback(fieldName === 'as_completed_date' ? '완료일이 저장되었습니다.' : '방문일이 저장되었습니다.');
          }
          if (redirectAfterComplete && fieldName === 'as_completed_date') {
            if (value && currentAsTab === 'sales_delivery') {
              window.location.href = buildAsDashboardUrl({
                tab: 'completed',
                status: 'AS_COMPLETED',
                focus_order: orderId,
              });
            } else if (!value && currentAsTab === 'completed') {
              window.location.href = buildAsDashboardUrl({
                tab: 'incomplete',
                status: 'AS_RECEIVED',
                focus_order: orderId,
              });
            }
          }
          return data;
        })
        .catch(err => {
          if (!silent) {
            const msg = err && err.message ? err.message : '네트워크 오류가 발생했습니다.';
            showFeedback('저장 실패: ' + msg, true);
          }
          syncDateFieldInputs(orderId, fieldName, state.savedValue || '');
          throw err;
        })
        .finally(() => {
          input.style.backgroundColor = '';
          if (state.pendingSavePromise === requestPromise) {
            state.pendingSavePromise = null;
            state.pendingValue = null;
          }
        });
      state.pendingValue = value;
      state.pendingSavePromise = requestPromise;
      return requestPromise;
    }

    async function flushDateFieldIfNeeded(input, options = {}) {
      if (!input || !hasPendingDateFieldChange(input)) {
        return null;
      }
      return saveDateField(input, options);
    }

    // 최초 렌더/프래그먼트 스왑 직후 타임라인 요약 셀에 검색어 하이라이트 적용.
    highlightTimelineStatic(document);

    // ───────── 카드 상세 lazy 렌더 (D1c) ─────────
    // 닫힌 <details> 안 상세(시공자·AS 타임라인)를 서버에서 eager 렌더하지 않고
    // (100행 × 상세 = fragment 비만의 잔여 최대 덩어리), 열릴 때
    // GET /erp/as/card-detail/<id>로 fetch해 placeholder에 주입한다. 멱등: placeholder.dataset.loaded.
    // 주입 후 재배선은 window.__fomsAsRebindLazyCard로 위임한다. 이 함수는 매 init마다
    // 최신 클로저(= 살아있는 AbortController)로 덮어써지므로, 프래그먼트 스왑 뒤 열리는 카드도
    // 죽은(aborted) signal이 아닌 현재 컨트롤러에 바인딩된다(직접 바인딩이 abort-scoped이므로 핵심).
    window.__fomsAsRebindLazyCard = function (scope) {
      if (!scope) return;
      bindAsDateAndWorkerInputs(scope);
      highlightTimelineStatic(scope);
    };

    // ───────── 폰 PC 표 늦게 받기 ─────────
    // 서버는 폰(터치 + 992 미만 창)에 PC 표 대신 [data-as-pc-table-deferred] 자리표만 그린다(as_dashboard_body.html).
    // 표는 d-md-block 이라 창이 768 이상(폰 가로)일 때만 보인다 — 그때 같은 화면을 as_pc_table=1 로 다시 받아 표만 끼운다.
    // 판정은 매번 지금 DOM 을 본다: 창 바뀜 리스너는 문서당 1번(G4), 교체 뒤 새 자리표도 같은 함수가 맡는다.
    window.__fomsAsLoadDeferredPcTable = function () {
      const slot = document.querySelector('[data-as-pc-table-deferred]');
      const src = slot ? slot.dataset.asPcTableSrc : '';
      if (!slot || !src || slot.dataset.loading === '1') return;
      if (!window.matchMedia || !window.matchMedia('(min-width: 768px)').matches) return;
      slot.dataset.loading = '1';
      fetch(src, { credentials: 'same-origin', headers: { 'X-FOMS-ERP-SHELL': '1', Accept: 'text/html' } })
        .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
        .then((html) => {
          if (!slot.isConnected) return; // 그사이 화면이 바뀌었다 — 새 화면의 자리표는 새 init 이 맡는다
          const tpl = document.createElement('template');
          tpl.innerHTML = html;
          const wrap = tpl.content.querySelector('.erp-as-table-wrapper');
          if (!wrap || !wrap.querySelector('#as-dashboard-table')) throw new Error('응답에 PC 표가 없다');
          slot.replaceWith(wrap);
          if (typeof window.__fomsAsRebindLazyCard === 'function') window.__fomsAsRebindLazyCard(wrap);
          document.dispatchEvent(new CustomEvent('foms:as-pc-table-loaded'));
        })
        .catch((err) => {
          if (!slot.isConnected) return;
          slot.dataset.loading = '';
          slot.textContent = '표를 불러오지 못했습니다. 화면을 새로고침해 주세요.';
          console.warn('[as-dashboard] PC 표 받기 실패', err);
        });
    };
    window.__fomsAsLoadDeferredPcTable();
    if (window.matchMedia && !window.__FOMS_AS_PC_TABLE_MQ_BOUND) {
      window.__FOMS_AS_PC_TABLE_MQ_BOUND = true;
      const pcTableMq = window.matchMedia('(min-width: 768px)');
      const onPcTableMq = () => { window.__fomsAsLoadDeferredPcTable(); };
      if (pcTableMq.addEventListener) pcTableMq.addEventListener('change', onPcTableMq);
      else if (pcTableMq.addListener) pcTableMq.addListener(onPcTableMq);
    }

    function loadAsCardDetail(placeholder) {
      if (!placeholder || placeholder.dataset.loading === '1') return;
      const orderId = orderIdOf(placeholder);
      if (!orderId) return;
      placeholder.dataset.loading = '1';
      placeholder.innerHTML = '<div class="erp-as-card-lazy__status text-muted small py-2">불러오는 중...</div>';
      fetch('/erp/as/card-detail/' + encodeURIComponent(orderId), {
        headers: { Accept: 'text/html' },
        credentials: 'same-origin',
      })
        .then((res) => {
          if (!res.ok) throw new Error('HTTP ' + res.status);
          return res.text();
        })
        .then((html) => {
          placeholder.innerHTML = html;
          placeholder.dataset.loaded = '1';
          placeholder.dataset.loading = '';
          // ver7 차트 세그먼트 '마지막 유형 기억'. typeof 가드: 함수는 타임라인 위임
          // 가드 블록 안에 선언돼 있어(중복 등록 방지) 스코프 정책에 따라 안 보일 수 있다.
          if (typeof applyChartTypeMemory === 'function') {
            applyChartTypeMemory(placeholder.querySelector('.as-rchart'));
          }
          if (typeof window.__fomsAsRebindLazyCard === 'function') {
            window.__fomsAsRebindLazyCard(placeholder);
          }
        })
        .catch(() => {
          // 조용한 실패 금지: 에러 표시 + 재시도 버튼.
          placeholder.dataset.loading = '';
          placeholder.innerHTML =
            '<div class="erp-as-card-lazy__status text-danger small py-2">' +
            '내용을 불러오지 못했습니다. ' +
            '<button type="button" class="btn btn-sm btn-link p-0 align-baseline as-card-lazy-retry">재시도</button>' +
            '</div>';
        });
    }

    // document 1회 위임(window 가드). <details> toggle은 버블하지 않으므로 capture 단계로 수신.
    if (!window.__FOMS_AS_CARD_LAZY_BOUND) {
      window.__FOMS_AS_CARD_LAZY_BOUND = true;
      document.addEventListener('toggle', function (e) {
        const details = e.target;
        if (!details || !details.matches || !details.matches('details.erp-as-mobile-card__detail')) return;
        if (!details.open) return;
        const placeholder = details.querySelector('[data-as-card-lazy]');
        if (!placeholder || placeholder.dataset.loaded === '1') return;
        loadAsCardDetail(placeholder);
      }, true);
      document.addEventListener('click', function (e) {
        const retry = e.target && e.target.closest ? e.target.closest('.as-card-lazy-retry') : null;
        if (!retry) return;
        const placeholder = retry.closest('[data-as-card-lazy]');
        if (!placeholder) return;
        placeholder.dataset.loaded = '';
        loadAsCardDetail(placeholder);
      });
    }

    // ───────── AS 타임라인 상호작용(확장 행·quick-add·더보기) ─────────
    // fragment swap마다 이 파일이 재실행되므로 document 위임은 window 가드로 1회만 등록한다(perf G4).
    // 핸들러는 필요한 값(order_id·검색어)을 매번 DOM에서 읽으므로 최초 클로저 재사용이 안전하다.
    // 사용자 피드백에 showFeedback(=최초 init의 toast 인스턴스)을 쓰지 않는 이유도 같다 —
    // 스왑 뒤엔 그 toast 엘리먼트가 DOM에서 사라져 조용히 무동작이 된다.
    if (!window.__FOMS_AS_TIMELINE_BOUND) {
      window.__FOMS_AS_TIMELINE_BOUND = true;

      // 상태 셀 비용 배지 클릭 → 그 비용 상태로 목록 필터. "비용 필터가 있는 줄 몰랐다"는
      // 실사용 피드백의 발견성 보강이다(필터 select 자체는 이미 동작 — 스테이징 실측 확인).
      // 문서 위임인 이유: 같은 배지를 판정 변경 API 응답(updateAsBillingBadge)도 꽂아 넣는데,
      // 그 마크업엔 현재 탭·검색어 컨텍스트가 없다. 여기서 현재 URL로 조립하면 두 경로가 같아진다.
      function applyBillingFilterFromBadge(badge) {
        const kind = badge.dataset.billingFilter;
        if (!kind) return;
        // 같은 값 재클릭 = 해제(토글). buildAsDashboardUrl은 빈 값이면 파라미터를 지운다.
        const current = new URLSearchParams(window.location.search).get('billing') || '';
        window.location.href = buildAsDashboardUrl({ billing: current === kind ? '' : kind });
      }

      document.addEventListener('click', function (e) {
        const badge = e.target.closest && e.target.closest('.erp-as-billing-badge[data-billing-filter]');
        if (badge) applyBillingFilterFromBadge(badge);
      });

      // role="button"은 Enter/Space 동작을 공짜로 주지 않는다(네이티브 button이 아니므로).
      document.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        const badge = e.target.closest && e.target.closest('.erp-as-billing-badge[data-billing-filter]');
        if (!badge) return;
        e.preventDefault();
        applyBillingFilterFromBadge(badge);
      });

      // PC 내용 셀 클릭 → 아래에 full-width 행을 만들어 타임라인 fragment를 lazy fetch(재클릭=닫기).
      // 히트 영역은 버튼이 아니라 **셀 전체**(.as-tl-cell)다 — 앵커 줄·최근 줄 텍스트를 눌러도
      // 열린다(스펙 §5.2 "셀 클릭 시 확장"). 기록 0건 셀도 같은 경로로 열려야 quick-add로
      // 첫 기록을 남길 수 있는데, .as-tl-cell__empty 가 그 셀 안에 있으므로 자동으로 포함된다.
      // closest 가드: 셀 안의 다른 인터랙티브 요소(링크·입력·향후 추가될 버튼)는 가로채지 않는다.
      document.addEventListener('click', function (e) {
        if (!e.target.closest) return;
        const cell = e.target.closest('.as-tl-cell');
        if (!cell) return;
        if (e.target.closest('a, input, select, textarea')) return;
        const otherBtn = e.target.closest('button');
        if (otherBtn && !otherBtn.matches('.as-tl-cell__expand, .as-tl-cell__empty')) return;
        const orderId = orderIdOf(cell);
        const row = cell.closest('tr[data-order-id]');
        if (!row || !orderId) return;
        const next = row.nextElementSibling;
        if (next && next.classList.contains('as-tl-expand-row')) { next.remove(); return; } // 토글
        const tr = document.createElement('tr');
        tr.className = 'as-tl-expand-row';
        tr.dataset.orderId = orderId;
        tr.innerHTML = '<td colspan="12"><div class="as-tl-expand-body" data-loading="1">'
          + '<div class="text-muted small py-2">불러오는 중...</div></div></td>';
        row.after(tr);
        // 가용폭 SSOT = 가로 스크롤 컨테이너(wrapper)의 실측 가시폭. CSS 100vw 기반 상한은
        // 셸 레이아웃·사이드 패널·줌·OS 배율에서 실제 가용폭보다 넓게 계산돼 확장 박스
        // 우측이 잘렸다(T15f 실보고 3회). sticky right:0 기준도 이 wrapper 스크롤포트라
        // clientWidth 가 유일하게 정확한 값이다. 인라인 지정은 동적 기하 계산이라 CSS 로
        // 표현 불가한 예외(resize 는 재열기로 회복 — 상시 리스너는 과설계).
        const wrap = row.closest('.erp-pro-table-wrapper');
        if (wrap && wrap.clientWidth) {
          tr.querySelector('.as-tl-expand-body').style.maxWidth =
            Math.min(720, wrap.clientWidth - 24) + 'px';
        }
        fetch('/erp/as/timeline/' + encodeURIComponent(orderId), {
          headers: { Accept: 'text/html' }, credentials: 'same-origin',
        }).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
          .then((html) => {
            const body = tr.querySelector('.as-tl-expand-body');
            body.innerHTML = html;
            body.dataset.loading = '';
            applyChartTypeMemory(body.querySelector('.as-rchart')); // ver7 마지막 유형 기억
            highlightTimelineStatic(body);
          })
          .catch(() => { tr.querySelector('.as-tl-expand-body').innerHTML =
            '<div class="text-danger small py-2">타임라인을 불러오지 못했습니다.</div>'; });
      });

      /**
       * 쓰기 API 응답을 JSON으로 읽는다.
       *
       * res.ok로 먼저 끊지 않는 이유: 400/403도 body에 사용자에게 보여줄 message를 싣는다.
       * 대신 비-JSON 본문(로그인 리다이렉트 HTML·프록시 502 등)이 오면 파싱 예외를
       * "Unexpected token '<'" 그대로 노출하지 않고 사람이 읽을 문구로 바꾼다.
       */
      async function readTimelineJson(res) {
        try {
          return await res.json();
        } catch (parseErr) {
          throw new Error(res.status === 401 || res.status === 403
            ? '권한이 없거나 세션이 만료되었습니다. 새로고침 후 다시 시도해주세요.'
            : '세션이 만료되었거나 서버 오류가 발생했습니다(HTTP ' + res.status + '). 새로고침 후 다시 시도해주세요.');
        }
      }

      /**
       * 접힘 셀 요약(.as-tl-cell)을 쓰기 응답 html로 로컬 갱신한다(재조회 없음).
       *
       * 확장 행/모바일 상세에서 기록을 추가·수정해도 같은 행의 요약 셀은 서버 렌더값
       * 그대로라, 접는 순간 옛 최근줄과 실제보다 작은 배지 숫자만 남는다(T10 U1).
       * 서버 요약(as_dashboard_display._timeline_cell_text)은 블록 태그를 개행으로 바꾼 뒤
       * 공백으로 접는다. 여기서도 같은 순서로 흉내낸다 — textContent만 읽으면
       * `<div>앞</div><div>뒤</div>`가 "앞뒤"로 붙어 접기 전후로 요약이 갈린다.
       * (같은 코드가 아니라 미러다. 서버 파서와 완전 동치는 아니고, 두 표면이 눈에 띄게
       *  갈리는 블록 경계 케이스를 맞춘다.)
       *
       * @param {string} orderId 대상 주문 id
       * @param {string} html 쓰기 API 응답 항목 html(목록과 같은 서버 매크로 렌더)
       * @param {{line: string, countDelta: number}} opts line='recent'|'anchor', 배지 증감
       */
      function updateAsCellSummary(orderId, html, opts) {
        const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
        if (!cell) return; // 모바일 카드·상세 표면에는 요약 셀이 없다
        const parsed = document.createElement('div');
        parsed.innerHTML = html;
        const bodyEl = parsed.querySelector('.as-tl-item__body');
        // 블록 경계를 공백으로 살린 뒤 접는다(서버 as_content_html_to_text와 같은 순서).
        if (bodyEl) bodyEl.querySelectorAll('div, p, li, br').forEach((el) => el.after(' '));
        const text = bodyEl ? bodyEl.textContent.replace(/\s+/g, ' ').trim() : '';
        const isAnchor = opts.line === 'anchor';
        const klass = isAnchor ? 'as-tl-cell__anchor' : 'as-tl-cell__recent';
        let line = cell.querySelector('.' + klass);
        if (!line) {
          line = document.createElement('div');
          line.className = klass + ' text-truncate';
          const anchorEl = cell.querySelector('.as-tl-cell__anchor');
          if (!isAnchor && anchorEl) anchorEl.after(line); else cell.prepend(line);
        }
        line.textContent = '';
        // 시스템 항목은 칩 대신 아이콘 — 서버 매크로 분기를 재구현하지 않고 응답에서 옮겨 온다.
        const chip = isAnchor ? null : parsed.querySelector('.as-tl-chip, .as-tl-item__sysicon');
        if (chip) line.append(chip, ' ');
        line.append(text); // 문자열 append = 텍스트 노드(마크업 주입 경로 아님)
        // applyStaticHighlight는 dataset 가드로 재적용을 막는다 — 내용이 바뀌었으니 풀어준다.
        delete line.dataset.highlightApplied;
        highlightTimelineStatic(cell);
        if (!opts.countDelta) return;
        // 기록 0건 셀(.as-tl-cell__empty)은 첫 기록과 함께 확장 버튼으로 승격한다.
        // ponytail: '타임라인 N' 서식이 매크로와 여기 두 곳 — 계약 테스트가 문구 드리프트를 잡는다.
        const badge = cell.querySelector('.as-tl-cell__expand, .as-tl-cell__empty');
        if (!badge) return;
        const prev = badge.classList.contains('as-tl-cell__expand')
          ? parseInt(badge.textContent.replace(/[^0-9]/g, ''), 10) || 0
          : 0;
        badge.className = 'as-tl-cell__expand';
        badge.textContent = '타임라인 ' + (prev + opts.countDelta);
      }

      /**
       * 삭제 응답의 셀 요약 HTML로 접힘 셀(.as-tl-cell)을 통째로 교체한다.
       *
       * 증분 갱신(updateAsCellSummary)을 쓰지 않는 이유 — 방금 지운 기록이 '최근 1줄'이었다면
       * 남은 기록 중 무엇이 새 최근인지 클라가 알 수 없다(스트림 전체를 갖고 있지 않다).
       * 서버가 목록과 같은 매크로로 다시 그린 마크업을 그대로 끼운다.
       *
       * @param {string} orderId 대상 주문 id
       * @param {string} html 서버 렌더 .as-tl-cell 마크업
       */
      function replaceAsCellSummary(orderId, html) {
        const cell = findOneInOrderScopes(orderId, '.as-tl-cell');
        if (!cell || !html) return; // 모바일 상세 표면에는 요약 셀이 없다
        cell.outerHTML = html;
        const fresh = findOneInOrderScopes(orderId, '.as-tl-cell');
        if (fresh) highlightTimelineStatic(fresh);
      }

      /**
       * ver7 회차 차트(T15c): 저장된 마지막 유형을 세그먼트 + 숨김 select 에 적용.
       * ver7 확정 사양 "마지막 선택 기억" — fragment 재조회로 차트가 통째 교체될 때마다
       * 다시 발라야 하므로 함수로 뺀다(초기 삽입·refresh 공용).
       */
      function applyChartTypeMemory(chart) {
        if (!chart) return;
        let saved = '';
        try { saved = window.localStorage.getItem('fomsAsRchartType') || ''; } catch (err) { /* 프라이버시 모드 */ }
        const btn = saved && chart.querySelector('.as-rchart-seg__btn[data-type="' + saved + '"]');
        if (!btn) return;
        chart.querySelectorAll('.as-rchart-seg__btn').forEach((b) => b.classList.toggle('is-on', b === btn));
        const typeEl = chart.querySelector('.as-timeline__type');
        if (typeEl) typeEl.value = saved;
      }

      /**
       * 차트 표면 쓰기 성공 후 fragment 재조회로 통째 갱신.
       *
       * 구 타임라인은 항목 1건 낙관 삽입으로 충분했지만, 차트는 쓰기 한 번에 슬롯 칩·
       * 회차 요약·상태 카드 이력·판정 버튼 노출이 함께 변한다 — 부분 갱신을 미러링하면
       * 서버 파생 로직(as_round_chart)이 클라에 두 벌 생긴다. 저장은 이미 성공했으므로
       * 재조회 실패는 조용히 삼킨다(다음 열기에서 회복).
       */
      async function refreshRoundChart(orderId) {
        const chart = findOneInOrderScopes(orderId, '.as-rchart');
        if (!chart) return;
        try {
          const res = await fetch('/erp/as/timeline/' + encodeURIComponent(orderId), {
            headers: { Accept: 'text/html' }, credentials: 'same-origin' });
          if (!res.ok) return;
          const holder = document.createElement('div');
          holder.innerHTML = await res.text();
          const fresh = holder.querySelector('.as-rchart');
          if (!fresh) return;
          chart.replaceWith(fresh);
          applyChartTypeMemory(fresh);
          highlightTimelineStatic(fresh);
        } catch (err) { /* 네트워크 오류 — 저장 자체는 완료 */ }
      }
      // 가능시간 팝오버 IIFE 등 이 가드 블록 밖 스코프에서도 차트 재조회를 부를 수 있게 노출.
      window.__fomsRefreshRoundChart = refreshRoundChart;

      // 세그먼트 유형 토글(ver7 [C]) — 숨김 select 가 값 SSOT, localStorage 가 기억 SSOT.
      document.addEventListener('click', function (e) {
        const seg = e.target.closest && e.target.closest('.as-rchart-seg__btn');
        if (!seg) return;
        e.preventDefault();
        const chart = seg.closest('.as-rchart');
        if (!chart) return;
        chart.querySelectorAll('.as-rchart-seg__btn').forEach((b) => b.classList.toggle('is-on', b === seg));
        const typeEl = chart.querySelector('.as-timeline__type');
        if (typeEl) typeEl.value = seg.dataset.type || 'memo';
        try { window.localStorage.setItem('fomsAsRchartType', seg.dataset.type || 'memo'); } catch (err) { /* no-op */ }
        const textEl = chart.querySelector('.as-timeline__text');
        if (textEl) textEl.focus();
      });

      // 회차 판정(완결/미결) — 전용 API. prompt 취소(null)=판정 중단(오클릭이 영구 기록이 되지 않게).
      document.addEventListener('click', async function (e) {
        const btn = e.target.closest && e.target.closest('.as-rchart-verdict-btn');
        if (!btn || btn.dataset.busy === '1') return;
        const orderId = orderIdOf(btn);
        const verdict = btn.dataset.verdict;
        if (!orderId || !verdict) return;
        const label = verdict === 'resolved' ? '완결' : '미결(다음 회차 시작)';
        const reason = window.prompt('회차 판정: ' + label + '\n판정 사유를 입력하세요(비워도 됩니다). 취소를 누르면 판정하지 않습니다.', '');
        if (reason === null) return;
        btn.dataset.busy = '1';
        btn.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/verdict', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
            body: JSON.stringify({ verdict: verdict, text: reason.trim() }),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.message || '판정 저장 실패');
          updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
          await refreshRoundChart(orderId); // 회차 구조가 통으로 변한다(미결=새 회차 개시)
        } catch (err) {
          window.alert(String(err && err.message || err || '판정 저장 중 오류'));
        } finally {
          btn.dataset.busy = '';
          btn.disabled = false; // 재조회로 교체됐다면 detached 노드 — 무해한 no-op
        }
      });

      /** 기록 소프트 삭제: confirm 1회 → POST → 항목 DOM 제거 + 셀 요약 교체. */
      document.addEventListener('click', async function (e) {
        const btn = e.target.closest && e.target.closest('.as-tl-item__delete');
        if (!btn || btn.dataset.busy === '1') return;
        const item = btn.closest('.as-tl-item');
        const timeline = btn.closest('.as-timeline, .as-rchart');
        const logId = item && item.dataset.logId;
        const orderId = orderIdOf(timeline);
        if (!item || !logId || !orderId) return;
        if (!window.confirm('이 기록을 삭제할까요? 목록에서 사라집니다.')) return;
        btn.dataset.busy = '1';
        btn.disabled = true;
        try {
          const res = await fetch(
            '/api/orders/' + encodeURIComponent(orderId)
            + '/as/log/' + encodeURIComponent(logId) + '/delete',
            { method: 'POST', credentials: 'same-origin' });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.message || '삭제하지 못했습니다.');
          item.remove(); // btn도 함께 사라지므로 아래 finally의 복구는 무해한 no-op
          replaceAsCellSummary(orderId, data.cell_html);
          // 차트 표면: 삭제가 슬롯/요약에도 반영되도록 재조회(즉시 제거는 위에서 이미 끝).
          if (timeline.classList.contains('as-rchart')) refreshRoundChart(orderId);
        } catch (err) {
          window.alert(err.message || '삭제하지 못했습니다.');
        } finally {
          btn.dataset.busy = '';
          btn.disabled = false;
        }
      });

      /** quick-add 폼 1건 전송 → 성공 시 응답 html을 스트림 맨 앞에 낙관적 삽입. */
      async function submitQuickAdd(form) {
        // 재진입 가드: 버튼 disabled는 키보드 단축키 경로를 막지 못한다. as_log는 append-only라
        // 연타 한 번이 중복 기록을 남긴다(삭제는 소프트 삭제여서 감춰질 뿐 되돌려지지 않는다).
        if (!form || form.dataset.busy === '1') return;
        const orderId = orderIdOf(form);
        const textEl = form.querySelector('.as-timeline__text');
        const typeEl = form.querySelector('.as-timeline__type');
        const text = (textEl && textEl.value || '').trim();
        if (!orderId || !text) return;
        const chart = form.closest('.as-rchart'); // ver7 차트 표면 분기(T15c)
        const stream = form.parentElement.querySelector('.as-timeline__stream');
        const submitBtn = form.querySelector('.as-timeline__submit');
        form.dataset.busy = '1';
        if (submitBtn) submitBtn.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/log', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
            body: JSON.stringify({ type: (typeEl && typeEl.value) || 'memo', text: text }),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.message || '기록 추가 실패');
          // 첨부는 기록 저장 성공 뒤에만 올린다 — 먼저 올리면 결합할 항목 id 가 없다.
          const pending = dockFiles(form);
          if (pending.length && data.entry && data.entry.id) {
            await uploadAsLogFiles(
              orderId, data.entry.id, pending, form.querySelector('.as-rchart-dock__status'),
              { asKind: asKindOf(form) });
            const fileInput = form.querySelector('.as-rchart-dock__file');
            if (fileInput) fileInput.value = '';
            const ctl = dockController(form);
            if (ctl) ctl.clear();
            else renderDockPreview(form);
          }
          if (stream) {
            stream.insertAdjacentHTML('afterbegin', data.html); // optimistic prepend
            highlightTimelineStatic(stream);
            // 첫 기록이면 "기록 없음" 안내가 새 항목 옆에 남는다 — 서버 재렌더 없이 치운다.
            const empty = form.parentElement.querySelector('.as-timeline__empty');
            if (empty) empty.remove();
          }
          // 접힘 셀 요약도 같이 민다 — 확장 행을 닫는 순간 옛 요약만 남으면 안 된다.
          updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
          textEl.value = '';
          if (chart) {
            // 차트: 슬롯 칩·회차 표가 함께 변한다 — 재조회 1회로 정합(유형은 기억 유지).
            await refreshRoundChart(orderId);
          } else if (typeEl) {
            typeEl.value = 'memo'; // 구 표면: 저장 후 memo 리셋(스펙 5.5)
          }
        } catch (err) {
          // 입력 텍스트는 지우지 않는다 — 재시도 가능해야 한다.
          alert(String(err && err.message || err || '기록 추가 중 오류'));
        } finally {
          form.dataset.busy = '';
          if (submitBtn) submitBtn.disabled = false;
        }
      }

      /** 항목 수정 폼 전송 → PATCH 성공 시 해당 항목만 응답 html로 교체((수정됨) 표식 포함). */
      async function submitLogEdit(form) {
        if (!form || form.dataset.busy === '1') return;  // quick-add와 동일한 재진입 가드
        const item = form.closest('.as-tl-item');
        const timeline = form.closest('.as-timeline, .as-rchart');
        const logId = item && item.dataset.logId;
        const orderId = orderIdOf(timeline);
        const textEl = form.querySelector('.as-timeline__text');
        const text = (textEl && textEl.value || '').trim();
        if (!logId || !orderId || !text) return;
        const submitBtn = form.querySelector('.as-timeline__submit');
        form.dataset.busy = '1';
        if (submitBtn) submitBtn.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId)
            + '/as/log/' + encodeURIComponent(logId), {
            method: 'PATCH', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
            body: JSON.stringify({ text: text }),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.message || '기록 수정 실패');
          if (timeline.classList.contains('as-rchart')) {
            // 차트: 응답 html 은 구 타임라인 마크업이라 행에 못 끼운다 — 재조회로 통째 갱신.
            await refreshRoundChart(orderId);
            return;
          }
          const parent = item.parentElement;
          // 셀 요약이 비추는 항목(앵커 = 접수/legacy, 최근 1건 = 스트림 첫 항목)을 고쳤을 때만
          // 셀을 민다. 판정은 교체 전에 — outerHTML 이후 item 참조는 DOM에서 떨어진다.
          const stream = item.closest('.as-timeline__stream');
          const cellLine = item.closest('.as-timeline__anchor') ? 'anchor'
            : (stream && stream.firstElementChild === item ? 'recent' : '');
          item.outerHTML = data.html;
          highlightTimelineStatic(parent);
          if (cellLine) updateAsCellSummary(orderId, data.html, { line: cellLine, countDelta: 0 });
        } catch (err) {
          // 400(캡 초과)·403(타인 기록)에서 입력 원문을 잃지 않는다 — 폼을 연 채로 둔다.
          alert(String(err && err.message || err || '기록 수정 중 오류'));
        } finally {
          form.dataset.busy = '';
          if (submitBtn) submitBtn.disabled = false;
        }
      }

      /** 상태 셀의 비용 배지를 서버 렌더 html로 교체(무배지면 제거). PC 표면 전용. */
      function updateAsBillingBadge(orderId, html) {
        const cell = findOneInOrderScopes(orderId, '.erp-as-status-cell');
        if (!cell) return; // 모바일 카드에는 상태 셀이 없다
        const old = cell.querySelector('.erp-as-billing-badge');
        if (old) old.remove();
        if (html) cell.insertAdjacentHTML('beforeend', html);
      }

      /**
       * 비용 판정 폼 전송 → 판정 표기·상태 배지·타임라인·셀 요약을 응답으로 갱신(재조회 없음).
       *
       * 전환 사유 필수 판정은 서버(400)가 소유한다 — 클라가 미리 막으면 규칙이 두 곳에 산다.
       */
      async function submitBillingDecision(form) {
        if (!form || form.dataset.busy === '1') return; // quick-add와 동일한 재진입 가드
        const timeline = form.closest('.as-timeline, .as-rchart');
        const orderId = orderIdOf(timeline);
        const typeEl = form.querySelector('.as-billing-type');
        const amountEl = form.querySelector('.as-billing-amount');
        const reasonEl = form.querySelector('.as-billing-reason');
        if (!orderId || !typeEl) return;
        const payload = { type: typeEl.value, reason: (reasonEl && reasonEl.value || '').trim() };
        const amountRaw = (amountEl && amountEl.value || '').trim();
        // 빈 금액을 실어 보내면 서버가 "명시적 삭제"로 읽어 확정 청구액을 지운다 —
        // 값이 있을 때만 키를 넣어 기존 금액 보존 경로를 탄다.
        if (payload.type === 'paid' && amountRaw !== '') payload.amount = Number(amountRaw);
        const submitBtn = form.querySelector('.as-timeline__submit');
        form.dataset.busy = '1';
        if (submitBtn) submitBtn.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/billing', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
            body: JSON.stringify(payload),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.message || '판정 저장 실패');
          const state = timeline.querySelector('.as-billing-state');
          if (state) {
            state.textContent = '비용 ' + (data.state_text || '');
            state.dataset.billingType = payload.type;
          }
          updateAsBillingBadge(orderId, data.badge_html);
          // 판정 이벤트가 실제로 기록됐을 때만(동일 유형 재확정은 html이 빈 문자열) 스트림·셀 갱신.
          if (data.html) {
            const stream = timeline.querySelector('.as-timeline__stream');
            if (stream) {
              stream.insertAdjacentHTML('afterbegin', data.html);
              highlightTimelineStatic(stream);
              const empty = timeline.querySelector('.as-timeline__empty');
              if (empty) empty.remove();
            }
            updateAsCellSummary(orderId, data.html, { line: 'recent', countDelta: 1 });
          }
          form.remove();
          // 차트: 비용 이벤트는 상태 카드 이력으로 흡수된다(스트림 없음) — 재조회로 반영.
          if (timeline.classList.contains('as-rchart')) await refreshRoundChart(orderId);
        } catch (err) {
          // 400(사유 누락·금액 오류)·403에서 입력을 잃지 않는다 — 폼을 연 채로 둔다.
          alert(String(err && err.message || err || '판정 저장 중 오류'));
        } finally {
          form.dataset.busy = '';
          if (submitBtn) submitBtn.disabled = false;
        }
      }

      // 시공 잘못 켜기/끄기 → /as/fault. 저장되면 차트를 다시 불러와 머리 배지와 단추 글을 맞춘다.
      document.addEventListener('click', async function (e) {
        const btn = e.target.closest && e.target.closest('.as-fault-toggle');
        if (!btn || btn.dataset.busy === '1') return;
        const orderId = btn.dataset.orderId;
        const cycleId = btn.dataset.cycleId;
        if (!orderId || !cycleId) return;
        btn.dataset.busy = '1';
        btn.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/fault', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
            body: JSON.stringify({ cycle_id: cycleId, value: btn.dataset.faultOn !== '1' }),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.error || data.message || '시공자 직접 처리 표시를 저장하지 못했습니다');
          // 옆 'AS 내용' 요약 칸도 방금 남은 기록 한 줄로 바꾼다(새로 고침 없이).
          replaceAsCellSummary(orderId, data.data && data.data.cell_html);
          await refreshRoundChart(orderId);
        } catch (err) {
          alert(String(err && err.message || err || '시공자 직접 처리 표시를 저장하지 못했습니다'));
        } finally {
          btn.dataset.busy = '';
          btn.disabled = false;
        }
      });

      // 판정 변경 버튼 → 헤더 아래 인라인 폼(멱등). 접수 모달이 안내하는 "AS 대시보드에서 변경".
      document.addEventListener('click', function (e) {
        const btn = e.target.closest && e.target.closest('.as-billing-edit');
        if (!btn) return;
        const timeline = btn.closest('.as-timeline, .as-rchart');
        const header = btn.closest('.as-timeline__header, .as-rchart-head');
        if (!timeline || !header || timeline.querySelector('.as-billing-form')) return;
        const state = timeline.querySelector('.as-billing-state');
        const current = (state && state.dataset.billingType) || 'free';
        const form = document.createElement('form');
        form.className = 'as-billing-form';
        form.setAttribute('data-foms-erp-no-shell', ''); // 셸 GET submit 가로채기 회피
        form.innerHTML = '<select class="as-billing-type erp-pro-select" aria-label="비용 판정">'
          + '<option value="free">무상</option><option value="paid">유상</option>'
          + '<option value="undecided">미정</option></select>'
          + '<input type="number" min="0" step="1000" class="as-billing-amount erp-pro-input" placeholder="금액(원)" aria-label="유상 금액">'
          + '<input type="text" class="as-billing-reason erp-pro-input" placeholder="사유 (확정 후 전환 시 필수)" aria-label="판정 사유">'
          + '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>'
          + '<button type="button" class="btn btn-sm btn-link as-billing-cancel">취소</button>';
        const typeEl = form.querySelector('.as-billing-type');
        const amountEl = form.querySelector('.as-billing-amount');
        typeEl.value = current;
        amountEl.hidden = current !== 'paid';
        typeEl.addEventListener('change', function () { amountEl.hidden = typeEl.value !== 'paid'; });
        header.after(form);
        typeEl.focus();
      });

      document.addEventListener('click', function (e) {
        const cancel = e.target.closest && e.target.closest('.as-billing-cancel');
        if (cancel) cancel.closest('.as-billing-form').remove();
      });

      // 수정 버튼 → 본문 자리에 인라인 폼(멱등: 이미 열려 있으면 무시).
      document.addEventListener('click', function (e) {
        const btn = e.target.closest && e.target.closest('.as-tl-item__edit');
        if (!btn) return;
        const item = btn.closest('.as-tl-item');
        const body = item && item.querySelector('.as-tl-item__body');
        if (!body || item.querySelector('.as-tl-item__edit-form')) return;
        const form = document.createElement('form');
        form.className = 'as-tl-item__edit-form';
        form.setAttribute('data-foms-erp-no-shell', '');  // erp-shell GET submit 가로채기 회피
        form.innerHTML = '<textarea class="as-timeline__text erp-pro-input" rows="2" aria-label="기록 내용 수정"></textarea>'
          + '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>'
          + '<button type="button" class="btn btn-sm btn-link as-tl-item__edit-cancel">취소</button>';
        // innerHTML로 채운다: 본문은 서버 sanitize를 통과한 rich HTML이고 재저장 시 같은
        // sanitizer를 다시 타므로 왕복이 안정적이다. textContent면 서식(<b>/색)이 조용히 사라진다.
        // 단 검색 하이라이트가 실제로 삽입한 <mark class="as-search-highlight">는 화면 장식이지
        // 기록 본문이 아니다 — 사본에서 벗겨낸 뒤 시드해야 사용자가 정체불명 태그를 편집하지 않고
        // 저장 시 <mark>가 본문으로 굳지 않는다(sanitizer는 mark를 unwrap하지만 그 전에 노출된다).
        const seed = body.cloneNode(true);
        seed.querySelectorAll('mark.as-search-highlight')
          .forEach((mark) => mark.replaceWith(...mark.childNodes));
        const textEl = form.querySelector('.as-timeline__text');
        textEl.value = seed.innerHTML.trim();
        body.hidden = true;
        body.after(form);
        textEl.focus();
      });

      document.addEventListener('click', function (e) {
        const cancel = e.target.closest && e.target.closest('.as-tl-item__edit-cancel');
        if (!cancel) return;
        const item = cancel.closest('.as-tl-item');
        const form = item && item.querySelector('.as-tl-item__edit-form');
        if (!form) return;
        form.remove();
        const body = item.querySelector('.as-tl-item__body');
        if (body) body.hidden = false;
      });

      // ── 기록별 첨부(AS-FRESH-01 T5) ────────────────────────────────────────
      // 업로드는 기록 저장 **뒤**에 as_log_id 로 결합한다. 업로드만 실패해도 기록은
      // 되돌리지 않는다 — as_log 는 append-only 라 롤백이 소프트 삭제 흔적을 남기고,
      // 사용자가 쓴 문장이 사라지는 쪽이 훨씬 나쁘다. 재시도는 행의 클립 버튼.
      /** [사진] [도면] 단추에서 고른 값('drawing' 또는 ''). 공용 모듈(as-kind-toggle.js)이 없으면 사진. */
      function asKindOf(root) {
        return typeof window.fomsAsKindValue === 'function' ? window.fomsAsKindValue(root) : '';
      }

      async function uploadAsLogFiles(orderId, logId, files, statusEl, options) {
        options = options || {};
        if (!orderId || !logId || !files || !files.length) return { ok: 0, total: 0 };
        if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') {
          showFeedback('업로드 모듈을 불러오지 못했습니다.', true);
          return { ok: 0, total: files.length };
        }
        if (statusEl) {
          statusEl.hidden = false;
          statusEl.textContent = '첨부 업로드 중... (0/' + files.length + ')';
        }
        const result = await window.fomsUploadOrderAttachmentsBatch({
          orderId: orderId,
          files: files,
          folder: 'orders/' + orderId + '/attachments',
          category: 'as',
          asLogId: logId,
          asKind: options.asKind === 'drawing' ? 'drawing' : '',
          sortOrders: files.map(function (_file, index) { return (options.baseSort || 0) + index; }),
          useDirectUpload: true,
          onUploadProgress: function (info) {
            if (statusEl) {
              statusEl.textContent = '첨부 업로드 중... (' + Math.round(info.done) + '/' + info.total + ')';
            }
          },
        });
        if (statusEl) statusEl.hidden = true;
        if (result.ok !== result.total) {
          showFeedback('첨부 ' + (result.total - result.ok) + '건 업로드 실패 — 기록의 클립 버튼으로 다시 올릴 수 있습니다.', true);
        }
        return result;
      }

      function dockController(form) {
        if (!form) return null;
        if (form._asOrder) return form._asOrder;
        const box = form.querySelector('.as-rchart-dock__preview');
        if (!box || !window.fomsAsAttachmentOrder) return null;
        form._asOrder = window.fomsAsAttachmentOrder.mount(box, {});
        return form._asOrder;
      }

      /** quick-add 폼에 담긴 파일 목록(제출 전). 미리보기는 로컬 objectURL. */
      function dockFiles(form) {
        const ctl = dockController(form);
        if (ctl) return ctl.getFiles();
        const input = form && form.querySelector('.as-rchart-dock__file');
        return input && input.files ? Array.from(input.files) : [];
      }

      function renderDockPreview(form) {
        const ctl = dockController(form);
        if (ctl) return;
        const box = form && form.querySelector('.as-rchart-dock__preview');
        if (!box) return;
        const files = dockFiles(form);
        if (!files.length) {
          box.innerHTML = '';
          box.hidden = true;
          return;
        }
        box.hidden = false;
        box.innerHTML = files.map(function (f) {
          const name = typeof escapeHtml === 'function' ? escapeHtml(f.name) : f.name;
          let inner = '<span class="as-rchart-dock__preview-name">' + name + '</span>';
          if (f.type && f.type.indexOf('image/') === 0) {
            try {
              inner = '<img src="' + URL.createObjectURL(f) + '" alt="' + name + '">';
            } catch (err) { /* objectURL 미지원 브라우저는 파일명 표기로 남는다 */ }
          }
          return '<div class="as-rchart-dock__preview-item" title="' + name + '">' + inner + '</div>';
        }).join('');
      }

      document.addEventListener('click', function (e) {
        const pick = e.target.closest && e.target.closest('.as-rchart-dock__pick');
        if (!pick) return;
        const input = pick.closest('.as-timeline__quick-add')?.querySelector('.as-rchart-dock__file');
        if (input) input.click();
      });

      /** 클립보드에서 이미지만 골라 File[] 로. erporder 와 같은 규칙(image/* item 만). */
      function dockClipboardImageFiles(event) {
        const items = event && event.clipboardData && event.clipboardData.items;
        if (!items || !items.length) return [];
        const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
        const files = [];
        for (let i = 0; i < items.length; i++) {
          const item = items[i];
          if (!item || item.kind !== 'file' || String(item.type || '').indexOf('image/') !== 0) continue;
          const raw = item.getAsFile();
          if (!raw) continue;
          const type = raw.type || item.type || 'image/png';
          const ext = type === 'image/jpeg' ? 'jpg'
            : type === 'image/webp' ? 'webp'
              : type === 'image/gif' ? 'gif' : 'png';
          const name = 'capture-' + stamp + (files.length ? '-' + (files.length + 1) : '') + '.' + ext;
          try {
            files.push(new File([raw], name, { type: type, lastModified: Date.now() }));
          } catch (err) {
            files.push(raw); // File 생성자 미지원 브라우저는 원본 이름 그대로
          }
        }
        return files;
      }

      /** 미리보기 컨트롤러가 없는 경우의 대비 경로 — 파일 인풋에 직접 합친다. */
      function dockAppendToInput(form, files) {
        const input = form && form.querySelector('.as-rchart-dock__file');
        if (!input) return;
        try {
          const dt = new DataTransfer();
          Array.from(input.files || []).concat(files).forEach(function (f) { dt.items.add(f); });
          input.files = dt.files;
        } catch (err) {
          return; // DataTransfer 미지원이면 붙여넣기 첨부는 포기(파일 버튼은 그대로 동작)
        }
        renderDockPreview(form);
      }

      /** 첨부를 받는 자리 찾기 — 새 기록 입력 도크, 또는 이미 저장된 기록의 스테이징. */
      function attachTargetFrom(el) {
        if (!el || typeof el.closest !== 'function') return null;
        const dock = el.closest('.as-rchart-dock');
        if (dock) return { kind: 'dock', el: dock };
        const stage = el.closest('.as-rchart-row__stage');
        if (stage) return { kind: 'stage', el: stage, item: stage.closest('.as-tl-item') };
        return null;
      }

      /** 찾은 자리에 파일을 넣고 한 번 깜빡인다. */
      function attachFilesToTarget(target, files) {
        if (!target || !files.length) return;
        if (target.kind === 'dock') {
          const ctl = dockController(target.el);
          if (ctl) ctl.addFiles(files);
          else dockAppendToInput(target.el, files);
        } else {
          stageAddFiles(target.item, files);
        }
        target.el.classList.add('is-paste-hit');
        setTimeout(function () { target.el.classList.remove('is-paste-hit'); }, 700);
      }

      // 캡처 붙여넣기 — 입력 도크나 스테이징 안에 포커스가 있으면 Ctrl/⌘+V 로 바로 첨부한다.
      // 클립보드에 이미지가 없으면 막지 않는다(텍스트 붙여넣기 그대로).
      document.addEventListener('paste', function (e) {
        const target = attachTargetFrom(e.target) || attachTargetFrom(document.activeElement);
        if (!target) return;
        const files = dockClipboardImageFiles(e);
        if (!files.length) return;
        e.preventDefault();
        attachFilesToTarget(target, files);
      });

      /** 바깥에서 끌고 온 파일인지 — 차트 안 첨부 순서 바꾸기(내부 드래그)와 가른다. */
      function isExternalFileDrag(e) {
        const dt = e.dataTransfer;
        if (!dt || chartDragWrap) return false;
        const types = dt.types ? Array.from(dt.types) : [];
        return types.indexOf('Files') >= 0;
      }

      /** 끌어다 놓기를 받는 자리 — 기록 행에 그냥 떨어뜨리면 스테이징을 연다. */
      function dropTargetFrom(el) {
        const target = attachTargetFrom(el);
        if (target) return target;
        if (!el || typeof el.closest !== 'function') return null;
        const item = el.closest('.as-tl-item');
        if (!item || !item.dataset.logId) return null;
        return { kind: 'stage', el: item, item: item };
      }

      // 끌어다 놓기 — dragover 에서 막아 주지 않으면 브라우저가 파일을 그냥 연다.
      document.addEventListener('dragover', function (e) {
        if (!isExternalFileDrag(e)) return;
        const target = dropTargetFrom(e.target);
        if (!target) return;
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
        target.el.classList.add('is-drop-over');
      });

      document.addEventListener('dragleave', function (e) {
        const target = dropTargetFrom(e.target);
        if (target) target.el.classList.remove('is-drop-over');
      });

      document.addEventListener('drop', function (e) {
        if (!isExternalFileDrag(e)) return;
        const target = dropTargetFrom(e.target);
        if (!target) return;
        e.preventDefault();
        target.el.classList.remove('is-drop-over');
        const files = e.dataTransfer && e.dataTransfer.files
          ? Array.from(e.dataTransfer.files) : [];
        if (!files.length) return;
        if (target.kind === 'stage' && target.item && target.el === target.item) {
          // 기록 행에 바로 떨어뜨린 경우 — 스테이징을 열고 그쪽으로 넣는다.
          const stage = ensureRowStage(target.item);
          attachFilesToTarget({ kind: 'stage', el: stage, item: target.item }, files);
          try { stage.focus({ preventScroll: true }); } catch (err) { stage.focus(); }
          return;
        }
        attachFilesToTarget(target, files);
      });

      document.addEventListener('change', function (e) {
        const input = e.target.closest && e.target.closest('.as-rchart-dock__file');
        if (!input) return;
        const form = input.closest('.as-timeline__quick-add');
        const ctl = dockController(form);
        const picked = Array.from(input.files || []);
        if (ctl) ctl.addFiles(picked);
        else renderDockPreview(form);
        input.value = '';
      });

      function ensureRowStage(item) {
        let stage = item.querySelector('.as-rchart-row__stage');
        if (!stage) {
          stage = document.createElement('div');
          stage.className = 'as-rchart-row__stage';
          // tabindex: 붙여넣기(paste)는 포커스한 곳에서 올라온다 — 스테이징이 포커스를 받아야 Ctrl+V 가 닿는다.
          stage.setAttribute('tabindex', '-1');
          stage.innerHTML = '<div class="as-rchart-row__stage-preview as-attach-order"></div>'
            + '<div class="foms-as-kind" role="group" aria-label="올리는 것"><button type="button" data-as-kind="" aria-pressed="true">사진</button><button type="button" data-as-kind="drawing" aria-pressed="false">도면</button></div>'
            + '<div class="as-rchart-row__stage-actions">'
            + '<button type="button" class="btn btn-sm btn-outline-secondary as-rchart-row__stage-pick">'
            + '<i class="fas fa-paperclip" aria-hidden="true"></i> 파일</button>'
            + '<span class="as-rchart-row__stage-hint">캡처는 Ctrl+V · 파일은 끌어다 놓기</span>'
            + '<button type="button" class="btn btn-sm btn-primary as-rchart-row__stage-send">올리기</button>'
            + '<button type="button" class="btn btn-sm btn-link as-rchart-row__stage-cancel">취소</button>'
            + '</div>';
          const text = item.querySelector('.as-rchart-row__text');
          (text || item).appendChild(stage);
        }
        if (!stage._asOrder && window.fomsAsAttachmentOrder) {
          stage._asOrder = window.fomsAsAttachmentOrder.mount(
            stage.querySelector('.as-rchart-row__stage-preview'), {});
        }
        return stage;
      }

      function clearRowStage(item) {
        const stage = item && item.querySelector('.as-rchart-row__stage');
        if (!stage) return;
        if (stage._asOrder) stage._asOrder.clear();
        stage.remove();
      }

      /** 스테이징에 파일을 넣는다. 미리보기 컨트롤러가 없으면 곧바로 올린다(옛 경로). */
      function stageAddFiles(item, files) {
        if (!item || !files || !files.length) return;
        const chart = item.closest('.as-rchart');
        const logId = item.dataset.logId;
        const orderId = chart && chart.dataset.orderId;
        if (!logId || !orderId) return;
        const stage = ensureRowStage(item);
        if (stage._asOrder) {
          stage._asOrder.addFiles(files);
          return;
        }
        uploadAsLogFiles(orderId, logId, files, null, { asKind: asKindOf(stage) }).then(function () {
          return refreshRoundChart(orderId);
        });
      }

      /** 파일 고르기 창 — 고른 파일은 스테이징으로 들어간다. */
      function openRowFilePicker(item) {
        const picker = document.createElement('input');
        picker.type = 'file';
        picker.multiple = true;
        picker.accept = 'image/*,video/*,.pdf,.doc,.docx';
        picker.addEventListener('change', function () {
          stageAddFiles(item, this.files ? Array.from(this.files) : []);
        });
        picker.click();
      }

      // 이미 저장된 기록에 파일 추가(행 클립 버튼) — 스테이징을 열어 붙여넣기·끌어놓기·파일 고르기를 함께 받는다.
      document.addEventListener('click', function (e) {
        const attach = e.target.closest && e.target.closest('.as-tl-item__attach');
        if (!attach) return;
        const item = attach.closest('.as-tl-item');
        const chart = attach.closest('.as-rchart');
        if (!item || !item.dataset.logId || !chart || !chart.dataset.orderId) return;
        const stage = ensureRowStage(item);
        try { stage.focus({ preventScroll: true }); } catch (err) { stage.focus(); }
      });

      // 스테이징 안 '파일' 버튼 — 옛 동선(클립 = 파일 창)을 그대로 남긴다.
      document.addEventListener('click', function (e) {
        const pick = e.target.closest && e.target.closest('.as-rchart-row__stage-pick');
        if (!pick) return;
        const item = pick.closest('.as-tl-item');
        if (item) openRowFilePicker(item);
      });

      document.addEventListener('click', function (e) {
        const send = e.target.closest && e.target.closest('.as-rchart-row__stage-send');
        const cancel = e.target.closest && e.target.closest('.as-rchart-row__stage-cancel');
        if (!send && !cancel) return;
        const item = (send || cancel).closest('.as-tl-item');
        const chart = (send || cancel).closest('.as-rchart');
        if (cancel) { clearRowStage(item); return; }
        const stage = item && item.querySelector('.as-rchart-row__stage');
        const files = stage && stage._asOrder ? stage._asOrder.getFiles() : [];
        const logId = item && item.dataset.logId;
        const orderId = chart && chart.dataset.orderId;
        if (!files.length || !logId || !orderId) { clearRowStage(item); return; }
        const baseSort = item.querySelectorAll('.as-rchart-file-wrap').length;
        send.disabled = true;
        uploadAsLogFiles(orderId, logId, files, null, { baseSort: baseSort, asKind: asKindOf(stage) })
          .then(function () { return refreshRoundChart(orderId); })
          .finally(function () { send.disabled = false; });
      });

      function renumberFileWraps(row) {
        Array.from(row.querySelectorAll('.as-rchart-file-wrap')).forEach(function (wrap, idx) {
          const badge = wrap.querySelector('.as-attach-ord');
          if (badge) badge.textContent = String(idx + 1);
        });
      }

      async function persistFileOrder(row) {
        const item = row.closest('.as-tl-item');
        const chart = row.closest('.as-rchart');
        const orderId = chart && chart.dataset.orderId;
        const logId = item && item.dataset.logId;
        const ids = Array.from(row.querySelectorAll('.as-rchart-file-wrap'))
          .map(function (el) { return Number(el.dataset.attachmentId); })
          .filter(function (n) { return Number.isFinite(n) && n > 0; });
        if (!orderId || !logId || !ids.length) return;
        try {
          const res = await fetch(
            '/api/orders/' + encodeURIComponent(orderId) + '/attachments/reorder',
            {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              credentials: 'same-origin',
              body: JSON.stringify({ as_log_id: logId, ids: ids }),
            }
          );
          const data = await readTimelineJson(res);
          if (!data.success) {
            showFeedback((data && data.message) || '순서 저장 실패', true);
            await refreshRoundChart(orderId);
          }
        } catch (err) {
          showFeedback((err && err.message) || '순서 저장 중 오류가 났습니다.', true);
          await refreshRoundChart(orderId);
        }
      }

      // ASKIND-01: 올린 그림을 사진 ↔ 도면으로 바꾼다. 서버가 받은 뒤에만 표시를 바꾼다.
      document.addEventListener('click', async function (e) {
        const flip = e.target.closest && e.target.closest('.as-kind-flip');
        if (!flip || flip.disabled) return;
        e.preventDefault();
        const wrap = flip.closest('.as-rchart-file-wrap');
        const chart = flip.closest('.as-rchart');
        const orderId = chart && chart.dataset.orderId;
        const attId = wrap && wrap.dataset.attachmentId;
        if (!orderId || !attId) return;
        const toDrawing = flip.getAttribute('aria-pressed') !== 'true';
        flip.disabled = true;
        try {
          const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(attId), {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' }, // CSRF 는 전역 인터셉터가 붙인다
            credentials: 'same-origin',
            body: JSON.stringify({ as_kind: toDrawing ? 'drawing' : null }),
          });
          const data = await readTimelineJson(res);
          if (!data.success) throw new Error(data.error || data.message || '도면 표시를 바꾸지 못했습니다.');
          flip.setAttribute('aria-pressed', toDrawing ? 'true' : 'false');
          flip.classList.toggle('as-kind-flip--on', toDrawing);
          flip.title = toDrawing ? '도면입니다. 누르면 사진으로 바꿉니다' : '사진입니다. 누르면 도면으로 바꿉니다';
          const tag = wrap.querySelector('.foms-as-kind-tag');
          if (toDrawing && !tag) {
            const el = document.createElement('span');
            el.className = 'foms-as-kind-tag foms-as-kind-tag--on-thumb';
            el.textContent = '도면';
            wrap.insertBefore(el, flip);
          } else if (!toDrawing && tag) {
            tag.remove();
          }
        } catch (err) {
          showFeedback((err && err.message) || '도면 표시를 바꾸지 못했습니다.', true);
        } finally {
          flip.disabled = false;
        }
      });

      document.addEventListener('click', function (e) {
        const nudge = e.target.closest && e.target.closest('.as-attach-nudge');
        if (!nudge) return;
        e.preventDefault();
        const wrap = nudge.closest('.as-rchart-file-wrap');
        const row = nudge.closest('.as-rchart-row__files');
        if (!wrap || !row) return;
        const dir = Number(nudge.getAttribute('data-dir'));
        if (dir < 0 && wrap.previousElementSibling) row.insertBefore(wrap, wrap.previousElementSibling);
        else if (dir > 0 && wrap.nextElementSibling) row.insertBefore(wrap.nextElementSibling, wrap);
        else return;
        renumberFileWraps(row);
        persistFileOrder(row);
      });

      let chartDragWrap = null;
      document.addEventListener('dragstart', function (e) {
        const wrap = e.target.closest && e.target.closest('.as-rchart-file-wrap[draggable="true"]');
        if (!wrap) return;
        chartDragWrap = wrap;
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
      });
      document.addEventListener('dragover', function (e) {
        if (!chartDragWrap) return;
        const row = e.target.closest && e.target.closest('.as-rchart-row__files');
        if (!row || !row.contains(chartDragWrap)) return;
        e.preventDefault();
      });
      document.addEventListener('drop', function (e) {
        const wrap = e.target.closest && e.target.closest('.as-rchart-file-wrap');
        const row = wrap && wrap.closest('.as-rchart-row__files');
        if (!wrap || !row || !chartDragWrap || wrap === chartDragWrap || !row.contains(chartDragWrap)) {
          return;
        }
        e.preventDefault();
        const wraps = Array.from(row.querySelectorAll('.as-rchart-file-wrap'));
        const fromIdx = wraps.indexOf(chartDragWrap);
        const toIdx = wraps.indexOf(wrap);
        if (fromIdx < 0 || toIdx < 0) return;
        if (fromIdx < toIdx) row.insertBefore(chartDragWrap, wrap.nextSibling);
        else row.insertBefore(chartDragWrap, wrap);
        chartDragWrap = null;
        renumberFileWraps(row);
        persistFileOrder(row);
      });
      document.addEventListener('dragend', function () { chartDragWrap = null; });

      // 기록 줄 썸네일 클릭 — 이미지 뷰어 SSOT(GlobalImageViewer)로 위임.
      document.addEventListener('click', function (e) {
        const fileBtn = e.target.closest && e.target.closest('.as-rchart-file');
        if (!fileBtn) return;
        const row = fileBtn.closest('.as-rchart-row__files');
        const buttons = row ? Array.from(row.querySelectorAll('.as-rchart-file')) : [fileBtn];
        const index = buttons.indexOf(fileBtn);
        const images = buttons
          .filter(function (b) { return b.dataset.fileImage === '1'; })
          .map(function (b) { return { url: b.dataset.fileUrl, name: b.dataset.fileName, type: 'image' }; });
        if (fileBtn.dataset.fileImage === '1' && window.GlobalImageViewer && images.length) {
          const imageIndex = buttons
            .filter(function (b) { return b.dataset.fileImage === '1'; })
            .indexOf(fileBtn);
          window.GlobalImageViewer.open(images, imageIndex < 0 ? 0 : imageIndex);
          return;
        }
        if (fileBtn.dataset.fileUrl) window.open(fileBtn.dataset.fileUrl, '_blank', 'noopener');
        void index;
      });

      document.addEventListener('submit', function (e) {
        const quickAdd = e.target.closest && e.target.closest('.as-timeline__quick-add');
        if (quickAdd) { e.preventDefault(); submitQuickAdd(quickAdd); return; }
        const editForm = e.target.closest && e.target.closest('.as-tl-item__edit-form');
        if (editForm) { e.preventDefault(); submitLogEdit(editForm); return; }
        const billingForm = e.target.closest && e.target.closest('.as-billing-form');
        if (billingForm) { e.preventDefault(); submitBillingDecision(billingForm); }
      });

      // Ctrl/⌘+Enter 단축키. 한글 IME 조합 확정 Enter가 전송으로 새지 않도록 isComposing·229 가드.
      document.addEventListener('keydown', function (e) {
        const textEl = e.target.closest && e.target.closest('.as-timeline__text');
        if (!textEl) return;
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) {
          e.preventDefault();
          const quickAdd = textEl.closest('.as-timeline__quick-add');
          if (quickAdd) { submitQuickAdd(quickAdd); return; }
          submitLogEdit(textEl.closest('.as-tl-item__edit-form'));
        }
      });

      // T15 원탭 프리셋: 초안 주입 + 유형 설정 + focus 까지만. **자동 전송 금지** —
      // as_log 는 append-only(삭제 API 없음)라 오탭 한 번이 영구 기록이 된다. 사람이 문장을
      // 다듬고 스스로 전송하는 것이 이 기능의 본체이고, 프리셋은 타이핑만 줄인다.
      document.addEventListener('click', function (e) {
        const preset = e.target.closest && e.target.closest('.as-tl-preset');
        if (!preset) return;
        const timeline = preset.closest('.as-timeline');
        const form = timeline && timeline.querySelector('.as-timeline__quick-add');
        if (!form) return;
        const textEl = form.querySelector('.as-timeline__text');
        const typeEl = form.querySelector('.as-timeline__type');
        if (typeEl) typeEl.value = preset.dataset.type || 'memo';
        if (textEl) {
          // 비파괴 주입: 타이핑 중이던 원고를 덮지 않고 뒤에 잇는다(입력 손실 0).
          // value 대입은 undo 스택을 어차피 끊으므로, 최소한 글자는 잃지 않게 한다.
          const prev = textEl.value.trim();
          textEl.value = prev
            ? prev + ' ' + (preset.dataset.text || '')
            : (preset.dataset.text || '');
          textEl.focus(); // 수기 수정 후 저장 — 전송은 사람이 한다
        }
      });

      // 더보기: 기본 렌더는 최근 8건이라 ?full=1로 스트림 전량(상한 200)을 다시 받아 통째 교체.
      document.addEventListener('click', function (e) {
        const more = e.target.closest && e.target.closest('.as-timeline__more');
        if (!more) return;
        const orderId = orderIdOf(more);
        const timeline = more.closest('.as-timeline');
        const body = more.closest('.as-tl-expand-body')
          || more.closest('.erp-as-mobile-card__content')
          || (timeline && timeline.parentElement);
        if (!orderId || !body) return;
        // 수정 폼은 JS가 만든 것이라 재렌더로 복원할 수 없다 — 편집 중 원고가 있으면 먼저 확인받는다.
        // ponytail: 확인 1회로 끝낸다. 편집 원고까지 자동 보존하려면 log-id로 폼을 재개설해야 하는데
        // 흔치 않은 동선(수정 열어둔 채 더보기)에 비해 비싸다.
        if (body.querySelector('.as-tl-item__edit-form')
            && !window.confirm('수정 중인 기록이 있습니다. 이전 기록을 더 불러오면 수정 내용이 사라집니다. 계속할까요?')) {
          return;
        }
        // innerHTML 교체는 미전송 초안을 지운다 — quick-add 입력값을 보존했다 되돌린다.
        const draftEl = body.querySelector('.as-timeline__quick-add .as-timeline__text');
        const draft = draftEl ? draftEl.value : '';
        fetch('/erp/as/timeline/' + encodeURIComponent(orderId) + '?full=1',
              { headers: { Accept: 'text/html' }, credentials: 'same-origin' })
          .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
          .then((html) => {
            body.innerHTML = html;
            const nextDraftEl = body.querySelector('.as-timeline__quick-add .as-timeline__text');
            if (nextDraftEl && draft) nextDraftEl.value = draft;
            highlightTimelineStatic(body);
          })
          .catch(() => { more.textContent = '이전 기록을 불러오지 못했습니다.'; });
      });
    }

    addAsDashboardListener(document, 'click', async function (e) {
      const btn = e.target.closest('.as-sales-delivery-btn');
      if (!btn) return;
      e.preventDefault();

      // 토글은 타임라인 헤더 소속이라 구 리치에디터 조상이 없다 — 행 컨테이너에서 역참조한다.
      const orderId = orderIdOf(btn);
      if (!orderId) {
        showFeedback('영업/택배 분류 대상을 찾지 못했습니다.', true);
        return;
      }

      const prevDisabled = btn.disabled;
      const wasActive = btn.dataset.salesDeliveryActive === '1';
      // 완료일 입력은 확장 행/상세 밖(행·카드 본문)에 있으므로 order_id로 문서 전역에서 찾는다.
      const completedInput = getDateInputsForOrder(orderId, 'as_completed_date')[0];
      btn.disabled = true;
      try {
        await flushDateFieldIfNeeded(completedInput, { silent: true, redirectAfterComplete: false });
        const baseTab = completedInput && completedInput.value ? 'completed' : 'incomplete';
        const nextActive = !wasActive;
        const targetTab = nextActive ? (baseTab === 'completed' ? 'completed' : 'sales_delivery') : baseTab;
        const data = await saveOrderFieldDirect(orderId, 'sales_delivery', nextActive);
        applyOrderUiFromResponse(orderId, data, { updatedField: 'sales_delivery' });
        window.location.href = buildAsDashboardUrl({
          tab: targetTab,
          status: targetTab === 'completed' ? 'AS_COMPLETED' : null,
          focus_order: orderId,
        });
      } catch (err) {
        btn.disabled = prevDisabled;
        showFeedback(String(err?.message || err || '영업/택배 분류 중 오류가 발생했습니다.'), true);
      }
    });

    // ───────── 기준 일정 매칭 링크(schedule_link) 공용 배선 ─────────
    // 스펙: docs/specs/2026-07-30-as-schedule-link-drift-design.md §5·§6.
    // T3(모달 '이 일정에 매칭')과 T5(행 재적용/무시/해제)가 같은 POST를 쓰므로 헬퍼는 여기 하나.
    // CSRF 헤더는 layout_head.html의 전역 fetch 인터셉터가 붙인다(여기서 수동 부착 금지 — 중복).

    /**
     * 응답 본문을 텍스트로 받아 방어적으로 JSON 파싱한다(선례: shipment-dashboard.js).
     *
     * 세션 만료 리다이렉트는 HTML을 200/302로 돌려준다 — res.json()을 바로 쓰면
     * SyntaxError가 나고, .catch가 없으면 버튼이 아무 반응 없이 죽는다(무음 실패).
     * 파싱 실패는 상태코드를 담은 실패 객체로 접어 호출부가 항상 메시지를 낼 수 있게 한다.
     */
    function parseJsonResponse(r) {
      return r.text().then(function (text) {
        var data = null;
        try {
          data = text ? JSON.parse(text) : null;
        } catch (e) {
          data = null;
        }
        if (!data || typeof data !== 'object') {
          data = { success: false, message: '서버 응답 오류 (' + r.status + ')' };
        }
        return { ok: r.ok, status: r.status, data: data };
      });
    }

    /** POST /api/orders/<id>/as/schedule-link — body는 {action, ref_order_id?, ref_date?}. */
    function postScheduleLink(asOrderId, body) {
      return fetch('/api/orders/' + encodeURIComponent(asOrderId) + '/as/schedule-link', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin',
        body: JSON.stringify(body),
      }).then(parseJsonResponse);
    }

    /** 링크 API 응답에서 사람이 읽을 실패 사유를 뽑는다(없으면 기본 문구). */
    function scheduleLinkErrorText(res, fallback) {
      var d = (res && res.data) || {};
      return String(d.message || d.error || fallback);
    }

    /**
     * 재적용 1단계 — 기존 날짜 저장 경로(saveDateField)를 그대로 태운다.
     *
     * 새 날짜 쓰기 엔드포인트/포맷을 만들지 않는 이유: as_visit_date 쓰기는
     * POST /api/update_order_field 하나가 SSOT고, 그 경로가 as_log에 '방문일 확정'
     * system 항목까지 남긴다. 여기서 직접 fetch하면 그 부수효과와 화면 동기화가 갈라진다.
     * saveDateField는 실패 시 입력값을 원래대로 되돌리고 throw한다(silent=토스트만 억제).
     */
    async function applyRefDateToAsVisit(orderId, refCurrentDate) {
      const input = getDateInputsForOrder(orderId, 'as_visit_date')[0];
      if (!input) throw new Error('방문일 입력을 찾을 수 없습니다. 새로고침 후 다시 시도해주세요.');
      // 순서 주의: 저장 상태는 첫 조회 시점의 input.value 로 savedValue 를 굳힌다.
      // 값을 먼저 바꾸면 savedValue == value 가 되어 saveDateField 가 skipped 로 빠지고
      // 요청이 아예 안 나간다(무음 no-op). 그래서 상태를 먼저 깨운다.
      getDateFieldSaveState(input);
      input.value = refCurrentDate;
      return saveDateField(input, { silent: true });
    }

    // 행 액션 3종(재적용/무시/연결 해제). 성공 후 목록 재조회는 이 파일의 기존 방식
    // (buildAsDashboardUrl + focus_order)을 그대로 쓴다 — 배지 문구·배너 카운트의 SSOT가
    // 서버(as_dashboard_display)라 클라에서 라벨을 다시 조립하면 두 구현으로 갈라진다.
    addAsDashboardListener(document.body, 'click', async function (e) {
      const btn = e.target.closest('.js-as-drift-relink, .js-as-drift-ack, .js-as-drift-unlink');
      if (!btn) return;
      e.stopPropagation();
      e.preventDefault();
      const orderId = btn.dataset.asOrderId;
      if (!orderId) return;
      const refCurrentDate = btn.dataset.refCurrentDate || '';
      const isRelink = btn.classList.contains('js-as-drift-relink');
      const isUnlink = btn.classList.contains('js-as-drift-unlink');
      if (isUnlink && !window.confirm('기준 일정 연결을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).')) return;
      // both_moved = 방문일도 손으로 따로 바뀐 상태 — 재적용은 그 값을 덮어쓴다(스펙 §4).
      if (isRelink && btn.dataset.driftState === 'both_moved'
        && !window.confirm('AS 방문일이 따로 변경돼 있습니다. 기준 주문의 새 일정(' + refCurrentDate + ')으로 덮어쓸까요?')) return;
      const action = isRelink ? 'relink' : (isUnlink ? 'unlink' : 'ack');
      btn.disabled = true;
      try {
        if (isRelink) {
          if (!refCurrentDate) throw new Error('기준 주문의 새 일정을 알 수 없습니다.');
          await applyRefDateToAsVisit(orderId, refCurrentDate);
        }
        const res = await postScheduleLink(orderId, { action: action });
        if (!res.ok || res.data.success !== true) {
          throw new Error(scheduleLinkErrorText(res, '기준 일정 처리에 실패했습니다.'));
        }
        // 연결만 풀고 방문일은 둔 경우(직접 바꾼 값이 있을 때) 서버가 안내 문구를 준다 — 이동 전에 보여 준다.
        if (isUnlink && res.data.message) window.alert(res.data.message);
        window.location.href = buildAsDashboardUrl({ focus_order: orderId });
      } catch (err) {
        btn.disabled = false;
        showFeedback(String((err && err.message) || err || '기준 일정 처리 중 오류가 발생했습니다.'), true);
      }
    });

    // ───────── 가까운 일정 찾기 ─────────
    (function () {
      // 탭별 pre-computed 리스트 (백엔드에서 각각 계산해 내려줌)
      let _lists = { distance: [], date: [], combined: [] };
      // 재검색 시 사용할 현재 주문 컨텍스트.
      // linkedRefId = 이 AS 건에 이미 걸려 있는 기준 주문 id(서버 렌더 data-linked-ref-order-id).
      // /api/orders/nearby 는 링크를 모르므로 이 값이 없으면 모달을 다시 열 때마다
      // 이미 매칭된 후보가 미매칭('이 일정에 매칭')으로 그려진다.
      let _searchState = { excludeId: null, lat: null, lng: null, linkedRefId: '' };
      // 일정찾기 성공 응답 기준 좌표 (지도 모달 출발점)
      let _refLat = null;
      let _refLng = null;
      let _refAddress = '';

      function esc(s) {
        if (s == null) return '';
        return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
      }

      function fmtDate(d) {
        const m = d && d.match(/^(\d{4})-(\d{2})-(\d{2})$/);
        return m ? `${parseInt(m[2])}월 ${parseInt(m[3])}일` : esc(d || '');
      }

      function localDateIso() {
        const d = new Date();
        return [
          d.getFullYear(),
          String(d.getMonth() + 1).padStart(2, '0'),
          String(d.getDate()).padStart(2, '0')
        ].join('-');
      }

      function parseYmdDate(value) {
        const m = String(value || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
        if (!m) return null;
        return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
      }

      // 정렬은 백엔드 담당 — renderResults는 표시만 수행
      function renderResults(items, sortType) {
        const resList = document.getElementById('scheduleSearchResults');
        if (!resList) return;
        const today = localDateIso();
        resList.innerHTML = '';
        if (!items || items.length === 0) {
          resList.innerHTML = `<div class="text-center py-5 text-muted">
            <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
            <p>해당 기준으로 조회된 일정이 없습니다.</p></div>`;
          return;
        }
        items.forEach(item => {
          const el = document.createElement('a');
          el.className = 'list-group-item list-group-item-action p-3';
          el.href = `/edit/${esc(item.id)}?open=erp-order`;
          let badgeClass = 'bg-secondary';
          if (item.type === '상차') badgeClass = 'bg-warning text-dark';
          else if (item.type === '시공') badgeClass = 'bg-success';
          let extraBadge = '';
          if (sortType === 'distance' && item.dist_km != null) {
            extraBadge = `<span class="badge bg-info text-dark ms-1">직선 ${esc(item.dist_km)}km</span>`;
          } else if (sortType === 'date' && item.date) {
            const itemDate = parseYmdDate(item.date);
            const todayDate = parseYmdDate(today);
            if (itemDate && todayDate) {
              const days = Math.round((itemDate - todayDate) / 86400000);
              if (days >= 0) extraBadge = `<span class="badge bg-info text-dark ms-1">D+${days}</span>`;
            }
          } else if (sortType === 'combined') {
            extraBadge = `<span class="badge bg-secondary ms-1">거리+날짜 최적</span>`;
          }
          const itemLat = Number(item.lat);
          const itemLng = Number(item.lng);
          const mapBtnHtml = (Number.isFinite(itemLat) && Number.isFinite(itemLng))
            ? `<button type="button" class="btn btn-sm btn-outline-info schedule-map-btn"
                data-lat="${itemLat}" data-lng="${itemLng}"
                data-address="${esc(item.address)}" data-name="${esc(item.customer_name)}"
                data-score-text="${esc(item.score_text || '')}">
                <i class="fas fa-map"></i> 지도
              </button>`
            : '<span></span>';
          // '이 일정에 매칭'(T3) — 기준 AS id는 모달을 연 버튼이 남긴 _searchState.excludeId.
          // 없으면(주소 재검색 등으로 컨텍스트 유실) 버튼 자체를 렌더하지 않는다: 대상 없는
          // 버튼이 눌리면 어디에도 못 쓰고 조용히 실패한다.
          const linkBtnHtml = _searchState.excludeId
            ? `<button type="button" class="btn btn-sm btn-outline-primary js-as-schedule-link"
                data-ref-order-id="${esc(item.id)}" data-ref-date="${esc(item.date)}">
                <i class="fas fa-link"></i> 이 일정에 매칭
              </button>`
            : '';
          el.innerHTML = `
            <div class="d-flex w-100 justify-content-between align-items-center mb-2">
              <div>
                <span class="badge ${badgeClass} me-2">${esc(item.type)}</span>
                <span class="fw-bold">${fmtDate(item.date)}</span>
                <span class="mx-2 text-muted">|</span>
                <span class="fw-semibold">${esc(item.customer_name)}</span>
                ${extraBadge}
              </div>
              <small class="text-muted">#${esc(item.id)}</small>
            </div>
            <p class="mb-1 text-dark">
              <i class="fas fa-map-marker-alt text-danger me-1"></i> ${esc(item.address)}
              ${item.score_text ? `<span class="badge bg-light text-dark border ms-2"><i class="fas fa-car-side me-1"></i>${esc(item.score_text)}</span>` : ''}
            </p>
            <div class="d-flex justify-content-between align-items-end mt-1">
              <span class="as-schedule-result__btns">${mapBtnHtml}${linkBtnHtml}</span>
              <small class="text-primary fw-bold"><i class="fas fa-external-link-alt"></i> 바로가기</small>
            </div>
            ${linkBtnHtml ? '<div class="as-schedule-link-msg text-danger small mt-1" role="alert"></div>' : ''}`;
          resList.appendChild(el);
        });
        // 기존 링크 표시는 매칭 직후와 **같은 함수**를 탄다 — 라벨/비활성/클래스를 여기서
        // 따로 조립하면 두 구현이 반드시 갈라진다(모달 재오픈 시 '매칭됨' 소실 회귀).
        // 링크는 있는데 후보 목록에 그 주문이 없으면 activeBtn=null → 전부 '매칭 변경'(정확한 표시).
        if (_searchState.linkedRefId) {
          markScheduleLinkApplied(
            Array.from(resList.querySelectorAll('.js-as-schedule-link'))
              .find((b) => b.dataset.refOrderId === _searchState.linkedRefId) || null
          );
        }
      }

      // API 호출 + 결과 렌더링 — 버튼 클릭/재검색 공통 사용
      async function runSearch(address, excludeId, lat, lng) {
        const tabs = document.getElementById('scheduleSortTabs');
        if (tabs) {
          tabs.style.display = 'none';
          tabs.querySelectorAll('.nav-link').forEach((t, i) => t.classList.toggle('active', i === 0));
        }
        const radiusBadge = document.getElementById('scheduleSearchRadiusBadge');
        if (radiusBadge) radiusBadge.style.display = 'none';
        const mapLink = document.getElementById('scheduleMapLink');
        if (mapLink) mapLink.style.display = 'none';
        const fallbackAlert = document.getElementById('scheduleSearchFallbackAlert');
        if (fallbackAlert) fallbackAlert.style.display = 'none';
        const resList = document.getElementById('scheduleSearchResults');
        if (resList) resList.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div><div class="mt-2 text-muted small">주변 일정을 검색 중입니다...</div></div>';

        _refLat = null;
        _refLng = null;
        _refAddress = '';

        try {
          const params = new URLSearchParams({ address });
          if (excludeId) params.append('exclude_id', excludeId);
          if (lat && lng) { params.append('lat', lat); params.append('lng', lng); }
          const res = await fetch(`/api/orders/nearby?${params.toString()}`);
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();

          const hasAny = data.success &&
            ((data.by_distance && data.by_distance.length) ||
             (data.by_date && data.by_date.length) ||
             (data.by_combined && data.by_combined.length));

          if (!hasAny) {
            if (resList) resList.innerHTML = `
              <div class="text-center py-5 text-muted">
                <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
                <p>30km 반경 내에 예정된 출고/시공 일정이 없습니다.</p>
              </div>`;
            return;
          }

          _lists = {
            distance: data.by_distance || [],
            date:     data.by_date     || [],
            combined: data.by_combined || [],
          };

          if (typeof data.ref_lat === 'number' && Number.isFinite(data.ref_lat) &&
              typeof data.ref_lng === 'number' && Number.isFinite(data.ref_lng)) {
            _refLat = data.ref_lat;
            _refLng = data.ref_lng;
            _refAddress = String(address || '');
          }

          // geocoding 실패(fallback) 시 경고 표시
          if (fallbackAlert) {
            fallbackAlert.style.display = data.search_radius_km ? 'none' : '';
          }
          if (radiusBadge && data.search_radius_km) {
            document.getElementById('scheduleSearchRadiusText').textContent =
              `반경 ${data.search_radius_km}km 내 검색 결과`;
            radiusBadge.style.display = 'block';
          }
          if (mapLink) {
            const kakaoUrl = (data.ref_lat && data.ref_lng)
              ? `https://map.kakao.com/link/to/${encodeURIComponent(address)},${data.ref_lat},${data.ref_lng}`
              : `https://map.kakao.com/?q=${encodeURIComponent(address)}`;
            mapLink.href = kakaoUrl;
            mapLink.style.display = '';
          }
          if (tabs) tabs.style.display = '';
          renderResults(_lists.distance, 'distance');
        } catch (err) {
          console.error(err);
          if (resList) resList.innerHTML = '<div class="text-center py-3 text-danger">오류가 발생했습니다.</div>';
        }
      }

      addAsDashboardListener(document.getElementById('scheduleSortTabs'), 'click', function (e) {
        const tab = e.target.closest('[data-sort]');
        if (!tab) return;
        this.querySelectorAll('.nav-link').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        renderResults(_lists[tab.dataset.sort] || [], tab.dataset.sort);
      });

      addAsDashboardListener(document.body, 'click', async function (e) {
        const btn = e.target.closest('.find-schedule-btn');
        if (!btn) return;
        const addr = btn.dataset.address;
        const orderId = orderIdOf(btn);
        const btnLat = btn.dataset.lat;
        const btnLng = btn.dataset.lng;
        const modalEl = document.getElementById('scheduleSearchModal');
        if (!modalEl) { alert('페이지를 새로고침(F5) 해주세요.'); location.reload(); return; }

        const addrEl = document.getElementById('scheduleSearchAddr');
        if (addrEl) addrEl.value = addr;
        _searchState = {
          excludeId: orderId,
          lat: btnLat,
          lng: btnLng,
          linkedRefId: String(btn.dataset.linkedRefOrderId || ''),
        };
        new bootstrap.Modal(modalEl).show();
        await runSearch(addr, orderId, btnLat, btnLng);
      });

      // 주소 수정 후 재검색 — 잘못된 주소 직접 고쳐서 다시 검색 가능
      const retryBtn = document.getElementById('scheduleSearchRetryBtn');
      if (retryBtn) {
        addAsDashboardListener(retryBtn, 'click', async function () {
          const addrEl = document.getElementById('scheduleSearchAddr');
          const newAddr = addrEl ? addrEl.value.trim() : '';
          if (!newAddr) return;
          // 재검색 시 lat/lng는 초기화 (새 주소 기준 geocoding)
          await runSearch(newAddr, _searchState.excludeId, null, null);
        });
      }

      /**
       * 매칭 상태 표시의 단일 경로 — 걸린 버튼은 '매칭됨'(눌러서 해제), 나머지는 '매칭 변경'
       * (1 AS = 1 링크). 매칭 직후와 모달 최초 렌더가 이 함수를 공유한다(renderResults 말미 호출).
       * activeBtn=null 이면 전부 '매칭 변경'. '매칭됨' 버튼은 글자는 그대로 두고 누르면 해제 확인이
       * 뜬다(js-as-schedule-unlink — 마우스를 올리면 안내 말풍선).
       */
      function markScheduleLinkApplied(activeBtn) {
        const resList = document.getElementById('scheduleSearchResults');
        if (!resList) return;
        resList.querySelectorAll('.js-as-schedule-link').forEach(function (b) {
          const isActive = b === activeBtn;
          b.textContent = isActive ? '매칭됨' : '매칭 변경';
          b.disabled = false;
          b.classList.toggle('btn-outline-primary', !isActive);
          b.classList.toggle('btn-success', isActive);
          b.classList.toggle('js-as-schedule-unlink', isActive);
          if (isActive) b.title = '눌러서 매칭을 해제합니다';
          else b.removeAttribute('title');
        });
      }

      // 결과 행 전체가 <a href="/edit/...">라 stopPropagation+preventDefault가 첫 줄이어야 한다
      // (지도 버튼 선례). 없으면 요청은 날아가지만 화면이 편집 페이지로 이탈해 결과를 못 본다.
      //
      // 매칭 = 출고 탭 [넣기]와 같은 길(서버가 방문일 · 담당 · 연결 기록을 한 번에 쓴다) — 화면이 방문일을
      // 따로 저장하지 않는다. 방문일이 이미 다르면 서버가 409(AS_VISIT_CONFLICT)로 알려 주고,
      // 확인을 받으면 force 로 다시 보낸다.
      addAsDashboardListener(document.body, 'click', async function (e) {
        const btn = e.target.closest('.js-as-schedule-link');
        if (!btn) return;
        e.stopPropagation();
        e.preventDefault();
        const asOrderId = _searchState.excludeId;
        if (!asOrderId) return;
        const row = btn.closest('.list-group-item');
        const msgEl = row ? row.querySelector('.as-schedule-link-msg') : null;
        function notify(text) {
          if (msgEl) msgEl.textContent = text;
          else showFeedback(text, true);
        }
        if (msgEl) msgEl.textContent = '';
        const isUnlink = btn.classList.contains('js-as-schedule-unlink');
        if (isUnlink && !window.confirm('이 기준 일정 매칭을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).')) return;
        btn.disabled = true;
        try {
          let res;
          if (isUnlink) {
            res = await postScheduleLink(asOrderId, { action: 'unlink' });
          } else {
            const body = { action: 'link', ref_order_id: parseInt(btn.dataset.refOrderId, 10) };
            res = await postScheduleLink(asOrderId, body);
            if (!res.ok && res.data && res.data.code === 'AS_VISIT_CONFLICT') {
              const current = res.data.existing_visit_date || '';
              const refDate = res.data.ref_date || btn.dataset.refDate || '';
              if (!window.confirm('AS 방문일이 ' + current + '로 지정돼 있습니다. 기준 일정(' + refDate + ')으로 바꿀까요?')) {
                btn.disabled = false;
                notify('방문일을 바꾸지 않아 매칭하지 않았습니다.');
                return;
              }
              body.force = true;
              res = await postScheduleLink(asOrderId, body);
            }
          }
          if (!res.ok || res.data.success !== true) {
            throw new Error(scheduleLinkErrorText(res, isUnlink ? '매칭 해제에 실패했습니다.' : '매칭에 실패했습니다.'));
          }
          // 연결만 풀고 방문일은 둔 경우(직접 바꾼 값이 있을 때) 서버가 안내 문구를 준다 — 이동 전에 보여 준다.
          if (isUnlink && res.data.message) window.alert(res.data.message);
        } catch (err) {
          // 라벨은 손대지 않는다 — 실패 시 되돌리면 아이콘(<i>)까지 지워진다.
          btn.disabled = false;
          notify(String((err && err.message) || err || (isUnlink ? '매칭 해제 중 오류가 발생했습니다.' : '매칭 중 오류가 발생했습니다.')));
          return;
        }
        if (isUnlink) {
          _searchState.linkedRefId = '';
          markScheduleLinkApplied(null);
        } else {
          _searchState.linkedRefId = String(btn.dataset.refOrderId || '');
          markScheduleLinkApplied(btn);
        }
        // 배지·배너 문구의 SSOT 는 서버(as_dashboard_display) — 행 액션과 같은 방식으로
        // 목록을 다시 받아 재계산시킨다.
        window.location.href = buildAsDashboardUrl({ focus_order: asOrderId });
      });

      // 지도 렌더·SDK 주입·경로 조회·정리는 공용 모듈 static/js/common/foms-schedule-map.js 소관
      // (출고 대시보드와 공유). 여기서는 기준 좌표 + 버튼 data-* 만 넘긴다.
      addAsDashboardListener(document.body, 'click', function (e) {
        const btn = e.target.closest('.schedule-map-btn');
        if (!btn) return;
        e.stopPropagation();
        e.preventDefault();
        const modalEl = document.getElementById('scheduleMapModal');
        if (!modalEl || !window.FOMS_SCHEDULE_MAP) return;
        const targetLat = parseFloat(btn.dataset.lat);
        const targetLng = parseFloat(btn.dataset.lng);
        if (!_refLat || !_refLng) return;
        if (!Number.isFinite(targetLat) || !Number.isFinite(targetLng)) return;
        window.FOMS_SCHEDULE_MAP.open({
          modalEl: modalEl,
          ref: { lat: _refLat, lng: _refLng, address: _refAddress },
          target: {
            lat: targetLat,
            lng: targetLng,
            address: btn.dataset.address || '',
            name: btn.dataset.name || ''
          },
          scoreText: btn.dataset.scoreText || ''
        });
      });
    })();

    function showFeedback(msg, isError = false) {
      toastMsg.textContent = msg;
      toastEl.classList.remove('bg-success', 'bg-danger');
      toastEl.classList.add(isError ? 'bg-danger' : 'bg-success');
      toast.show();
    }

    // AS 대시보드 첨부 파일 모달 (ERP 첨부 파일 모달과 동일: 4탭 + 카드 갤러리, 미리보기 = GlobalImageViewer)
    (function () {
      function escapeHtml(s) {
        if (s == null) return '';
        var str = String(s);
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
      }
      var ATTACHMENT_CATEGORY_META = {
        measurement: { label: '실측', icon: 'fa-ruler-combined' },
        drawing: { label: '도면', icon: 'fa-drafting-compass' },
        construction: { label: '시공', icon: 'fa-hammer' },
        as: { label: 'AS', icon: 'fa-wrench' },
        // 생산 도면 펜 기록(설계서 2026-11-28 §5) — 그림이 있을 때만 탭이 생긴다(없으면 탭 넷 그대로)
        production: { label: '생산', icon: 'fa-pen-nib' }
      };
      function normalizeAttachmentCategory(category) {
        var c = String(category || '').trim().toLowerCase();
        if (c === 'drawing' || c === 'construction' || c === 'as' || c === 'production') return c;
        return 'measurement';
      }
      function attachmentCanDelete(a) {
        return !!(a && a.can_delete === true);
      }
      function getAttachmentCategoryLabel(category) {
        var key = normalizeAttachmentCategory(category);
        return (ATTACHMENT_CATEGORY_META[key] || ATTACHMENT_CATEGORY_META.measurement).label;
      }
      var __attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
      var __activeAttachmentCategory = 'measurement';
      var __currentAttachmentList = [];

      function renderAttachmentCategoryTabs() {
        var tabsEl = document.getElementById('erp-attachments-category-tabs');
        if (!tabsEl) return;
        var keys = ['measurement', 'drawing', 'construction', 'as', 'production'].filter(function (key) {
          return key !== 'production' || (__attachmentsByCategory.production || []).length > 0;
        });
        tabsEl.innerHTML = keys.map(function (key) {
          var meta = ATTACHMENT_CATEGORY_META[key];
          var count = (__attachmentsByCategory[key] || []).length;
          var isActive = key === __activeAttachmentCategory;
          var activeCls = isActive ? 'btn-primary' : 'btn-outline-primary';
          var badgeCls = isActive ? 'bg-light text-dark' : 'bg-primary text-white';
          return '<button type="button" class="btn btn-sm ' + activeCls + '" onclick="window.selectAttachmentCategoryAs && window.selectAttachmentCategoryAs(\'' + key + '\')">' +
            '<i class="fas ' + meta.icon + '"></i> ' + meta.label +
            ' <span class="badge ' + badgeCls + ' ms-1">' + count + '</span></button>';
        }).join('');
      }
      function renderAttachmentCategoryGallery() {
        var galleryEl = document.getElementById('erp-attachments-category-gallery');
        if (!galleryEl) return;
        var list = __attachmentsByCategory[__activeAttachmentCategory] || [];
        if (!list.length) {
          galleryEl.innerHTML = '<div class="col-12"><div class="text-muted small p-3 border rounded bg-light">' +
            getAttachmentCategoryLabel(__activeAttachmentCategory) + ' 카테고리에 첨부 파일이 없습니다.</div></div>';
          return;
        }
        galleryEl.innerHTML = list.map(function (a, index) {
          var name = escapeHtml(a.filename || '');
          var type = (a.file_type || 'file').toLowerCase();
          // 카드 칸(높이 180 · col-md-4) = 640 중간 크기 그림(mid_url, SPEC 2026-11-20-mid-size-image). 누르면 view_url 원본.
          var thumb = a.mid_url || a.thumbnail_view_url || a.view_url || '#';
          var viewUrl = a.view_url || '#';
          var downloadUrl = a.download_url || '#';
          var attachmentId = a.id ? String(a.id) : '';
          var cat = __activeAttachmentCategory;
          var mediaHtml;
          if (type === 'video') {
            mediaHtml = '<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">' +
              '<video src="' + escapeHtml(viewUrl) + '" controls preload="metadata" style="width:100%;height:100%;"></video></div>';
          } else if (type === 'image') {
            mediaHtml = '<img src="' + escapeHtml(thumb) + '" alt="' + name + '" class="img-fluid rounded" ' +
              'style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;" ' +
              'onclick="window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ')">';
          } else {
            mediaHtml = '<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light" style="height: 180px;">' +
              '<i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>' +
              '<div class="small text-muted text-center px-2">문서 파일</div></div>';
          }
          return '<div class="col-md-4 col-sm-6 col-12">' +
            '<div class="card h-100">' +
            '<div class="card-body p-2">' + mediaHtml +
            '<div class="d-flex justify-content-between align-items-center mt-2">' +
            '<div class="small text-truncate" title="' + name + '" style="max-width: 70%;">' + name + '</div>' +
            '<div class="btn-group btn-group-sm">' +
            '<button type="button" class="btn btn-outline-secondary" title="미리보기" onclick="window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ')">' +
            '<i class="fas fa-eye"></i></button>' +
            '<a class="btn btn-outline-primary" href="' + escapeHtml(downloadUrl) + '" title="다운로드" target="_blank" rel="noopener"><i class="fas fa-download"></i></a>' +
            (attachmentCanDelete(a) ?
            '<button type="button" class="btn btn-outline-danger" title="삭제" onclick="window.deleteAttachmentFromCategoryAs && window.deleteAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ', \'' + escapeHtml(attachmentId) + '\')">' +
            '<i class="fas fa-trash"></i></button>' : '') +
            '</div></div></div></div></div>';
        }).join('');
      }
      function selectAttachmentCategory(category) {
        __activeAttachmentCategory = normalizeAttachmentCategory(category);
        renderAttachmentCategoryTabs();
        renderAttachmentCategoryGallery();
      }
      function showAttachmentAtIndex(index) {
        if (!__currentAttachmentList || index < 0 || index >= __currentAttachmentList.length) return;
        if (window.GlobalImageViewer) {
          window.GlobalImageViewer.open(__currentAttachmentList, index);
        } else {
          showFeedback('이미지 뷰어를 불러올 수 없습니다.', true);
        }
      }
      function openAttachmentFromCategory(category, index) {
        var key = normalizeAttachmentCategory(category);
        var list = __attachmentsByCategory[key] || [];
        if (!list.length) return;
        __activeAttachmentCategory = key;
        __currentAttachmentList = list;
        showAttachmentAtIndex(index);
      }
      async function deleteAttachmentFromCategory(category, index, attachmentId) {
        var orderId = __currentAsModalOrderId;
        var key = normalizeAttachmentCategory(category);
        var list = __attachmentsByCategory[key] || [];
        var attachment = list[index] || {};
        var id = attachmentId || attachment.id;
        if (!orderId || !id) {
          showFeedback('삭제할 첨부 파일을 찾을 수 없습니다.', true);
          return;
        }
        if (!attachmentCanDelete(attachment)) {
          showFeedback('첨부파일 삭제 권한이 없습니다.', true);
          return;
        }
        if (!confirm('첨부 파일을 삭제하시겠습니까?')) return;
        try {
          var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(id), {
            method: 'DELETE'
          });
          var data = await res.json();
          if (!res.ok || !data.success) {
            showFeedback((data && data.message) || '첨부 파일 삭제에 실패했습니다.', true);
            return;
          }
          await refreshAsModalAttachments();
          showFeedback('첨부 파일을 삭제했습니다.');
        } catch (err) {
          showFeedback(err && err.message ? err.message : '첨부 파일 삭제 중 오류가 발생했습니다.', true);
        }
      }
      window.selectAttachmentCategoryAs = selectAttachmentCategory;
      window.openAttachmentFromCategoryAs = openAttachmentFromCategory;
      window.deleteAttachmentFromCategoryAs = deleteAttachmentFromCategory;

      var __currentAsModalOrderId = null;

      async function refreshAsModalAttachments() {
        var orderId = __currentAsModalOrderId;
        var galleryEl = document.getElementById('erp-attachments-category-gallery');
        if (!orderId || !galleryEl) return;
        try {
          var res = await fetch('/api/orders/' + orderId + '/attachments');
          var data = await res.json();
          var rawList = (data && data.attachments) ? data.attachments : [];
          __attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
          rawList.forEach(function (a) {
            var key = normalizeAttachmentCategory(a.category);
            if (!__attachmentsByCategory[key]) __attachmentsByCategory[key] = [];
            __attachmentsByCategory[key].push(Object.assign({}, a, { category: key }));
          });
          var firstNonEmpty = ['as', 'measurement', 'drawing', 'construction'].filter(function (k) {
            return (__attachmentsByCategory[k] || []).length > 0;
          })[0];
          __activeAttachmentCategory = firstNonEmpty || 'measurement';
          renderAttachmentCategoryTabs();
          renderAttachmentCategoryGallery();
          if (rawList.length === 0) {
            galleryEl.innerHTML = '<div class="col-12"><div class="text-muted small p-3 border rounded bg-light">등록된 첨부 파일이 없습니다.</div></div>';
          }
        } catch (err) {
          galleryEl.innerHTML = '<div class="col-12 text-center py-3 text-danger">불러오기에 실패했습니다.</div>';
        }
      }

      addAsDashboardListener(document.body, 'click', async function (e) {
        var btn = e.target.closest('.as-photos-btn');
        if (!btn) return;
        var orderId = orderIdOf(btn);
        if (!orderId) return;
        __currentAsModalOrderId = orderId;
        var modalEl = document.getElementById('asErpAttachmentsCategoryModal');
        var tabsEl = document.getElementById('erp-attachments-category-tabs');
        var galleryEl = document.getElementById('erp-attachments-category-gallery');
        if (!modalEl || !tabsEl || !galleryEl) return;
        tabsEl.innerHTML = '';
        galleryEl.innerHTML = '<div class="col-12 text-center py-4"><div class="spinner-border text-primary" role="status"></div><p class="mt-2 mb-0 text-muted small">불러오는 중...</p></div>';
        var modal = new bootstrap.Modal(modalEl);
        modal.show();
        try {
          await refreshAsModalAttachments();
        } catch (err) {
          galleryEl.innerHTML = '<div class="col-12 text-center py-3 text-danger">불러오기에 실패했습니다.</div>';
          showFeedback('첨부 파일을 불러올 수 없습니다.', true);
        }
      });

      // AS PUSH: 본문은 서버가 저장된 주문으로 조립한다(SSOT) — 이 화면에는 주문 폼이 없다.
      // 전송 전 확인창(AS-FRESH-01 T7)은 as-push-confirm.js 공용 모듈.
      var asChannelPushBtn = document.getElementById('as-modal-channel-push-btn');
      if (asChannelPushBtn) {
        addAsDashboardListener(asChannelPushBtn, 'click', async function () {
          var orderId = __currentAsModalOrderId;
          if (!orderId) return;
          if (typeof window.fomsConfirmAndSendAsPush !== 'function') {
            showFeedback('AS 전송 확인창을 불러오지 못했습니다.', true);
            return;
          }
          asChannelPushBtn.disabled = true;
          try {
            var result = await window.fomsConfirmAndSendAsPush({ orderId: orderId });
            if (!result || result.cancelled) return;
            if (result.success) {
              showFeedback('AS방으로 전송했습니다. (첨부 ' + (result.files_count || 0) + '건)');
            } else {
              showFeedback('전송 실패: ' + (result.error || result.message || '알 수 없는 오류'), true);
            }
          } catch (err) {
            showFeedback('네트워크 오류: ' + String((err && err.message) || err || ''), true);
          } finally {
            asChannelPushBtn.disabled = false;
          }
        });
      }

      var asUploadInput = document.getElementById('as-modal-upload-input');
      var asUploadBtn = document.getElementById('as-modal-upload-btn');
      var asUploadStatus = document.getElementById('as-modal-upload-status');
      if (asUploadBtn && asUploadInput) {
        addAsDashboardListener(asUploadBtn, 'click', function () {
          if (!__currentAsModalOrderId) return;
          asUploadInput.value = '';
          asUploadInput.click();
        });
        addAsDashboardListener(asUploadInput, 'change', async function () {
          var orderId = __currentAsModalOrderId;
          var files = this.files ? Array.from(this.files) : [];
          this.value = '';
          if (!orderId || files.length === 0) return;
          asUploadBtn.disabled = true;
          var ok = 0;
          try {
            if (typeof window.fomsEnsureAsUploadAnchor !== 'function') {
              showFeedback('AS 첨부 위치를 준비하지 못했습니다.', true);
              return;
            }
            var anchor = await window.fomsEnsureAsUploadAnchor(orderId);

            // --- Optimistic UI Start ---
            var galleryEl = document.getElementById('erp-attachments-category-gallery');
            if (galleryEl) {
                const emptyText = galleryEl.querySelector('.text-muted');
                if (emptyText && emptyText.textContent.includes('없습니다')) {
                    const emptyPanel = emptyText.closest('.col-12');
                    if (emptyPanel) emptyPanel.remove();
                }

                files.forEach((f, fi) => {
                    const uniqueId = 'opt-ul-as-' + Date.now() + '-' + fi;
                    f._optId = uniqueId;
                    const name = typeof escapeHtml === 'function' ? escapeHtml(f.name) : f.name;
                    let previewUrl = '';
                    try {
                      previewUrl = URL.createObjectURL(f);
                    } catch (e) {
                      console.warn('AS 첨부 미리보기 URL 생성 실패', e);
                    }
                    const previewHtml = previewUrl
                      ? `<img src="${previewUrl}" class="rounded mb-2" style="width:100%;height:100px;object-fit:cover;filter:grayscale(80%);">`
                      : `<div class="w-100 rounded mb-2 d-flex align-items-center justify-content-center bg-white border" style="height:100px; color:#6c757d; font-size:0.8rem;">미리보기 없음</div>`;

                    const placeholderHtml = `
  <div id="${uniqueId}" class="col-md-4 col-sm-6 col-12 opacity-75">
      <div class="card h-100 bg-light border-dashed">
          <div class="card-body p-2 d-flex flex-column align-items-center justify-content-center position-relative" style="height: 180px;">
              ${previewHtml}
              <div class="spinner-border text-primary position-absolute" style="top:50%;left:50%;margin-top:-1rem;margin-left:-1rem;" role="status"></div>
              <div class="small text-truncate w-100 text-center" title="${name}">${name}</div>
              <div class="small text-primary fw-bold mt-1 opt-pct">0%</div>
          </div>
      </div>
  </div>`;
                    galleryEl.insertAdjacentHTML('afterbegin', placeholderHtml);
                });
            }
            // --- Optimistic UI End ---

            if (asUploadStatus) {
              asUploadStatus.style.display = 'block';
              asUploadStatus.textContent = '업로드 중... (0/' + files.length + ')';
            }
            
            var category = 'as';
            var folder = 'orders/' + orderId + '/attachments';

            const uploadResult = await window.fomsUploadOrderAttachmentsBatch({
                orderId: orderId,
                files: files,
                folder: folder,
                category: category,
                asLogId: anchor.asLogId,
                asKind: asKindOf(asUploadBtn),
                sortOrders: files.map(function (_file, index) { return anchor.nextSort + index; }),
                useDirectUpload: true,
                onPrepareProgress: function (info) {
                    if (asUploadStatus) asUploadStatus.textContent = '이미지 최적화 중... (' + info.done + '/' + info.total + ')';
                },
                onUploadProgress: function (info) {
                    if (asUploadStatus) asUploadStatus.textContent = '업로드 중... (' + Math.round(info.done) + '/' + info.total + ')';
                },
                onFileDone: function (info) {
                    const f = info.entry.originalFile;
                    const result = info.result || { success: false };
                    const el = document.getElementById(f._optId);
                    if (!el) return;
                    el.classList.remove('opacity-75');
                    const spinner = el.querySelector('.spinner-border');
                    if (spinner) spinner.remove();
                    const pctSpan = el.querySelector('.opt-pct');
                    if (pctSpan) {
                      pctSpan.textContent = result.success ? '완료' : '실패';
                      pctSpan.classList.toggle('text-primary', !!result.success);
                      pctSpan.classList.toggle('text-danger', !result.success);
                    }
                    const card = el.querySelector('.card');
                    if (card) {
                      card.classList.toggle('border-danger', !result.success);
                    }
                    if (!result.success && result.message) {
                      el.title = result.message;
                    }
                }
            });
            ok = uploadResult.ok;

            if (asUploadStatus) {
              asUploadStatus.textContent = ok === files.length ? '업로드 완료.' : '업로드 완료 (' + ok + '/' + files.length + ').';
              setTimeout(function () { asUploadStatus.style.display = 'none'; }, 2000);
            }
            if (ok > 0) {
              try {
                await refreshAsModalAttachments();
              } catch (refreshErr) {
                console.warn('AS 첨부 목록 새로고침 실패', refreshErr);
              }
              showFeedback('AS 사진 ' + ok + '개가 추가되었습니다.');
            } else {
              showFeedback('AS 사진 업로드에 실패했습니다.', true);
            }
          } catch (err) {
            console.error(err);
            if (asUploadStatus) {
              asUploadStatus.style.display = 'block';
              asUploadStatus.textContent = '업로드 중 오류가 발생했습니다.';
              setTimeout(function () { asUploadStatus.style.display = 'none'; }, 2500);
            }
            showFeedback(err && err.message ? err.message : 'AS 사진 업로드 중 오류가 발생했습니다.', true);
          } finally {
            asUploadBtn.disabled = false;
          }
        });
      }
    })();

    // AS 방문일/완료일 자동 저장 + 시공자 리스트 초기화
    bindAsDateAndWorkerInputs(document);
    loadConstructionWorkerOptions().catch(() => {});

    addAsDashboardListener(document, 'mousedown', function (e) {
      if (!e.target.closest('.as-btn-remove-construction-worker, .as-btn-load-saved-worker')) return;
      const row = e.target.closest('.as-construction-worker-row');
      if (row) row.dataset.skipBlurSave = '1';
    }, true);

    addAsDashboardListener(document, 'blur', function (e) {
      const input = e.target && e.target.closest('.as-construction-worker-input');
      if (!input) return;
      const row = input.closest('.as-construction-worker-row');
      const list = getConstructionWorkerList(input);
      if (!row || !list) return;
      if (row.dataset.skipBlurSave === '1') {
        row.dataset.skipBlurSave = '';
        return;
      }
      syncConstructionWorkerRowState(row);
      saveConstructionWorkersList(list).catch(() => {});
    }, true);

    addAsDashboardListener(document, 'keydown', function (e) {
      const input = e.target && e.target.closest('.as-construction-worker-input');
      if (!input || e.key !== 'Enter') return;
      e.preventDefault();
      input.blur();
    });

    addAsDashboardListener(document, 'click', function (e) {
      const view = e.target && e.target.closest('.as-construction-worker-view');
      if (view) {
        const row = view.closest('.as-construction-worker-row');
        if (!row) return;
        e.preventDefault();
        e.stopPropagation();
        row.classList.remove('has-value');
        row.classList.add('editing');
        focusAsConstructionWorkerInput(row);
        return;
      }

      const addBtn = e.target && e.target.closest('.as-btn-add-construction-worker');
      if (addBtn) {
        const list = getConstructionWorkerList(addBtn);
        if (!list) return;
        e.preventDefault();
        e.stopPropagation();
        const row = buildAsConstructionWorkerRow(list, '', true);
        const actionsRow = addBtn.closest('.as-construction-worker-actions-row');
        list.insertBefore(row, actionsRow || null);
        list.classList.remove('show-add-actions');
        focusAsConstructionWorkerInput(row);
        return;
      }

      const loadBtn = e.target && e.target.closest('.as-btn-load-saved-worker');
      if (loadBtn) {
        e.preventDefault();
        const wrap = loadBtn.closest('.as-construction-worker-edit');
        const input = wrap ? wrap.querySelector('.as-construction-worker-input') : null;
        if (input) openAsConstructionWorkerMenu(loadBtn, input);
        return;
      }

      const removeBtn = e.target && e.target.closest('.as-btn-remove-construction-worker');
      if (removeBtn) {
        e.preventDefault();
        closeAsConstructionWorkerMenu();
        const list = getConstructionWorkerList(removeBtn);
        const row = removeBtn.closest('.as-construction-worker-row');
        if (!list || !row) return;
        row.remove();
        saveConstructionWorkersList(list).catch(() => {});
        return;
      }

      const list = e.target && e.target.closest('.as-construction-worker-list');
      if (list && !e.target.closest('button, input')) {
        e.preventDefault();
        const isOpen = list.classList.contains('show-add-actions');
        closeAsConstructionWorkerAddActions(list);
        list.classList.toggle('show-add-actions', !isOpen);
        return;
      }

      if (activeAsConstructionWorkerMenu && !e.target.closest('.as-construction-worker-list')) {
        closeAsConstructionWorkerMenu();
      }
      closeAsConstructionWorkerAddActions(e.target);
    });

    // AS 미결 버튼 클릭: 미결 ↔ 미결 해제 토글 (낙관적 UI 후 서버와 동기화)
    addAsDashboardListener(document, 'click', function (e) {
      var btn = e.target && e.target.closest('.as-pending-btn');
      var orderId = orderIdOf(btn);
      if (!btn || !orderId) return;
      e.preventDefault();
      var originallyPending = btn.dataset.asPending === '1';
      var nextPending = !originallyPending;
      applyOrderUiFromResponse(orderId, buildOptimisticAsPendingPayload(orderId, nextPending), { updatedField: 'as_pending' });
      btn.disabled = true;
      fetch('/api/update_order_field', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_id: orderId, field_name: 'as_pending', new_value: nextPending ? '1' : '0' })
      })
        .then(function (res) { return res.json(); })
        .then(function (data) {
          btn.disabled = false;
          if (data.success) {
            applyOrderUiFromResponse(orderId, data, { updatedField: 'as_pending' });
            showFeedback(originallyPending ? '미결 표시를 해제했습니다.' : '미결로 표시했습니다.');
          } else {
            applyOrderUiFromResponse(orderId, revertAsPendingAfterFailedRequest(orderId, originallyPending), { updatedField: 'as_pending' });
            showFeedback('저장 실패: ' + (data.message || ''), true);
          }
        })
        .catch(function () {
          btn.disabled = false;
          applyOrderUiFromResponse(orderId, revertAsPendingAfterFailedRequest(orderId, originallyPending), { updatedField: 'as_pending' });
          showFeedback('네트워크 오류가 발생했습니다.', true);
        });
    });

    addAsDashboardListener(document, 'change', function (e) {
      const checkbox = e.target && e.target.closest('.as-blueprint-checkbox');
      const orderId = orderIdOf(checkbox);
      if (!checkbox || !orderId) return;

      const nextChecked = checkbox.checked;
      const relatedCheckboxes = findInOrderScopes(orderId, '.as-blueprint-checkbox');
      const confirmed = window.confirm(
        nextChecked
          ? 'AS도면 확인으로 표시할까요?'
          : 'AS도면 확인을 해제할까요?'
      );
      if (!confirmed) {
        relatedCheckboxes.forEach((input) => {
          input.checked = !nextChecked;
        });
        return;
      }

      relatedCheckboxes.forEach((input) => {
        input.checked = nextChecked;
        input.disabled = true;
      });

      saveOrderFieldDirect(orderId, 'as_blueprint', nextChecked)
        .then((data) => {
          applyOrderUiFromResponse(orderId, data, { updatedField: 'as_blueprint' });
          showFeedback('AS도면 여부가 저장되었습니다.');
        })
        .catch((err) => {
          relatedCheckboxes.forEach((input) => {
            input.checked = !nextChecked;
          });
          showFeedback('저장 실패: ' + String(err?.message || err || ''), true);
        })
        .finally(() => {
          relatedCheckboxes.forEach((input) => {
            input.disabled = false;
          });
        });
    });

    // ───────── 완료일 비우기 확인 팝업 (AS 건 상태별) ─────────
    // 서버는 완료일이 비워질 때 그 AS 건 상태로 길이 갈린다
    // (foms/api/orders/field_update.py _bridge_as_completed_date):
    //   RECEIVED/IN_PROGRESS → clear_as_completed_date (잘못 남은 날짜만 삭제)
    //   그 외(COMPLETED·건 없음) → reopen_as_cycle (완료 되돌리기)
    // 화면이 한 가지 질문만 하면 열린 건에서 "되돌릴까요"라는 거짓말을 하게 되므로
    // 서버와 **같은 술어**로 가른다. 판정값은 행이 실어 준다(data-as-cycle-status, 추가 fetch 0).
    const AS_OPEN_CYCLE_STATUSES = ['RECEIVED', 'IN_PROGRESS'];

    /**
     * 완료일 비우기에 확인이 필요한 유형을 판정한다.
     * @param {HTMLInputElement} input .editable-date-as
     * @returns {'reopen'|'clear'|null} null = 확인 없이 기존 저장 경로 그대로
     */
    function getAsCompletedClearKind(input) {
      if (!input || input.dataset.field !== 'as_completed_date') return null;
      if ((input.value || '').trim() !== '') return null;
      // 건 상태를 안 실어 주는 표면(모바일/태블릿 대조 등)은 기존 동작을 그대로 둔다.
      const status = (input.dataset.asCycleStatus || '').trim();
      if (!status) return null;
      // 원래 비어 있던 칸은 지울 것이 없다(saveDateField 도 skip 한다).
      if (!getDateFieldSaveState(input).savedValue) return null;
      return AS_OPEN_CYCLE_STATUSES.indexOf(status) >= 0 ? 'clear' : 'reopen';
    }

    // 팝업 마크업. 문구는 목업(docs/design/mockups/as-reintake-workbench.html §1-C) 그대로.
    // .alert 를 쓰지 않는다 — 전역 자동 닫힘(5초)이 확인 팝업을 삼킨다.
    const AS_CLEAR_DIALOG_HTML = {
      reopen: [
        '<div class="erp-as-clear-dialog__card" role="dialog" aria-modal="true" aria-labelledby="as-clear-dialog-title">',
        '<p class="erp-as-clear-dialog__title" id="as-clear-dialog-title">⚠ 완료일을 지웠어요. 어떻게 할까요?</p>',
        '<p class="erp-as-clear-dialog__who"></p>',
        '<div class="erp-as-clear-dialog__body">',
        '<button type="button" class="erp-as-clear-choice" data-as-clear-choice="reopen">',
        '<span class="erp-as-clear-choice__n">①</span>',
        '<span class="erp-as-clear-choice__text">',
        '<span class="erp-as-clear-choice__t">실수로 완료를 눌렀어요 → 되돌리기</span>',
        '<span class="erp-as-clear-choice__d">지난 기록이 그대로 이어져요. 건은 늘지 않아요.</span>',
        '</span></button>',
        '<button type="button" class="erp-as-clear-choice erp-as-clear-choice--new" data-as-clear-choice="new">',
        '<span class="erp-as-clear-choice__n">②</span>',
        '<span class="erp-as-clear-choice__text">',
        '<span class="erp-as-clear-choice__t">AS가 또 생겼어요 → 새로 접수 <span class="erp-as-cycle-badge" data-as-next-badge></span></span>',
        '<span class="erp-as-clear-choice__d">새 접수 화면이 열려요. 지난 건은 기록으로 남고, 이 행은 미완료 탭으로 옮겨져요.</span>',
        '</span></button>',
        '</div>',
        '<div class="erp-as-clear-dialog__foot">',
        '<span class="erp-as-clear-dialog__hint">잘못 눌렀으면 취소하세요.</span>',
        '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ghost" data-as-clear-choice="cancel">취소</button>',
        '</div></div>'
      ].join(''),
      clear: [
        '<div class="erp-as-clear-dialog__card" role="dialog" aria-modal="true" aria-labelledby="as-clear-dialog-title">',
        '<p class="erp-as-clear-dialog__title" id="as-clear-dialog-title">🧹 잘못 남은 완료 날짜만 지울게요</p>',
        '<p class="erp-as-clear-dialog__who"></p>',
        '<div class="erp-as-clear-dialog__body">',
        '<p class="erp-as-clear-dialog__say">이 AS는 <b>아직 진행 중</b>이에요. 잘못 남은 완료 날짜만 지울게요.',
        '<span class="erp-as-clear-dialog__muted">상태는 그대로 «AS 접수»예요. 새 건도 안 생기고, 되돌릴 것도 없어요.</span></p>',
        '</div>',
        '<div class="erp-as-clear-dialog__foot">',
        '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ghost" data-as-clear-choice="cancel">취소</button>',
        '<button type="button" class="erp-as-clear-btn erp-as-clear-btn--ok" data-as-clear-choice="clear">확인 — 날짜만 지우기</button>',
        '</div></div>'
      ].join('')
    };

    /** 팝업 부제("주문 #123 · 김서연 · 2번째 AS · 2026-06-11 완료"). 값은 전부 textContent 로 넣는다. */
    function buildAsClearDialogWho(input) {
      const parts = ['주문 #' + (orderIdOf(input) || '')];
      const name = (input.dataset.asCustomerName || '').trim();
      if (name) parts.push(name);
      const no = parseInt(input.dataset.asCycleNo || '0', 10);
      if (no > 0) parts.push(no + '번째 AS');
      const saved = getDateFieldSaveState(input).savedValue;
      if (saved) parts.push(saved + ' 완료');
      return parts.join(' · ');
    }

    function closeAsClearDialog() {
      document.querySelectorAll('.erp-as-clear-dialog').forEach((el) => el.remove());
    }

    /**
     * 완료일 비우기 확인 팝업을 띄우고 사용자의 선택을 돌려준다.
     * @param {HTMLInputElement} input 완료일 인풋
     * @param {'reopen'|'clear'} kind getAsCompletedClearKind 판정값
     * @returns {Promise<'reopen'|'new'|'clear'|'cancel'>}
     */
    function openAsCompletedClearDialog(input, kind) {
      closeAsClearDialog();
      const overlay = document.createElement('div');
      overlay.className = 'erp-as-clear-dialog';
      // 상시 안내 블록이라 전역 .alert 자동 닫힘 대상이 되면 안 된다(방어적 표식).
      overlay.dataset.fomsNoAutodismiss = '1';
      overlay.innerHTML = AS_CLEAR_DIALOG_HTML[kind];
      const who = overlay.querySelector('.erp-as-clear-dialog__who');
      if (who) who.textContent = buildAsClearDialogWho(input);
      const nextBadge = overlay.querySelector('[data-as-next-badge]');
      if (nextBadge) {
        const no = parseInt(input.dataset.asCycleNo || '0', 10);
        if (no > 0) nextBadge.textContent = (no + 1) + '번째 AS';
        else nextBadge.remove();
      }
      // 편집 권한이 없으면 딥링크가 안 실린다 → '새로 접수' 갈래 자체를 내지 않는다.
      const newChoice = overlay.querySelector('[data-as-clear-choice="new"]');
      if (newChoice && !input.dataset.asReintakeUrl) newChoice.remove();
      document.body.appendChild(overlay);
      return waitForAsClearDialogChoice(overlay);
    }

    /** 팝업 이벤트(선택/배경 클릭/Esc)를 한 번만 해소해 선택 문자열로 resolve 한다. */
    function waitForAsClearDialogChoice(overlay) {
      return new Promise((resolve) => {
        let settled = false;
        function finish(choice) {
          if (settled) return;
          settled = true;
          document.removeEventListener('keydown', onKeydown, true);
          closeAsClearDialog();
          resolve(choice);
        }
        function onKeydown(e) {
          if (e.key !== 'Escape') return;
          e.preventDefault();
          finish('cancel');
        }
        overlay.addEventListener('click', (e) => {
          const btn = e.target && e.target.closest('[data-as-clear-choice]');
          if (btn) { finish(btn.dataset.asClearChoice || 'cancel'); return; }
          if (e.target === overlay) finish('cancel');
        });
        document.addEventListener('keydown', onKeydown, true);
        const first = overlay.querySelector('[data-as-clear-choice]');
        if (first && first.focus) first.focus();
      });
    }

    // ───────── 완료 탭 잔류 안내 줄(목업 1-A) ─────────
    // 되돌리기가 성공하면 그 행은 완료 탭 조건(as_completed_date IS NOT NULL)에서 빠진다.
    // 예전에는 곧바로 미완료 탭으로 리다이렉트했는데, 그러면 "누른 순간 화면이 통째로
    // 바뀌고 행이 사라진" 것처럼 보여 CS 가 "주문이 없어졌다"고 읽었다. 목업 1-A 대로
    // **그 자리에** 왜 사라지는지 남기고(안내 줄) 행만 1.5초 뒤 접는다.
    const AS_MOVE_NOTICE_ROW_DELAY_MS = 1500;

    /**
     * 완료 탭 PC 표에서 **화면에 보이는** 그 주문의 행을 찾는다.
     *
     * 보이지 않으면(모바일 폭에서 표가 통째로 d-none 등) 안내 줄을 낼 자리가 없다 —
     * 그럴 때는 호출부가 기존 리다이렉트로 돌아가야 사용자가 결과를 볼 수 있다.
     *
     * @param {string} orderId 주문 id.
     * @returns {HTMLTableRowElement|null}
     */
    function getVisibleAsTableRowForOrder(orderId) {
      if (!orderId) return null;
      const row = document.querySelector(`#as-dashboard-table tbody tr[data-order-id="${orderId}"]`);
      return row && row.offsetParent !== null ? row : null;
    }

    /** 그 주문에 이미 떠 있는 안내 줄을 걷어낸다(같은 행을 두 번 되돌린 경우). */
    function removeAsMoveNotice(orderId) {
      document.querySelectorAll(`tr[data-as-moverow="${orderId}"]`).forEach((el) => el.remove());
    }

    /**
     * 안내 줄 한 줄(`<tr>`)을 만든다. 사용자 값(고객명)은 전부 textContent 로만 넣는다.
     *
     * @param {string} orderId 주문 id.
     * @param {string} customerName 고객명(빈 값 허용).
     * @param {number} colSpan 표 컬럼 수(행에서 실측 — 컬럼이 늘어도 안 깨진다).
     * @returns {HTMLTableRowElement}
     */
    function buildAsMoveNoticeRow(orderId, customerName, colSpan) {
      const tr = document.createElement('tr');
      tr.className = 'erp-as-moverow';
      tr.dataset.asMoverow = String(orderId);
      // 상시 안내 줄이라 전역 .alert 자동 닫힘(5초)에 걸리면 안 된다(방어적 표식).
      tr.dataset.fomsNoAutodismiss = '1';
      const td = document.createElement('td');
      td.colSpan = colSpan;
      const box = document.createElement('div');
      box.className = 'erp-as-move';
      const ico = document.createElement('span');
      ico.className = 'erp-as-move__ico';
      ico.setAttribute('aria-hidden', 'true');
      ico.textContent = '↗';
      const txt = document.createElement('span');
      txt.className = 'erp-as-move__txt';
      const strong = document.createElement('b');
      strong.textContent = `#${orderId}${customerName ? ' ' + customerName : ''} — 미완료 탭으로 옮겼어요.`;
      txt.appendChild(strong);
      txt.appendChild(document.createTextNode(
        ' 완료를 되돌려서 «완료» 조건에서 빠졌어요. 없어진 게 아니에요.'));
      const go = document.createElement('a');
      go.className = 'erp-as-move__go';
      go.href = buildAsDashboardUrl({ tab: 'incomplete', status: 'AS_RECEIVED', focus_order: orderId });
      go.textContent = '미완료 탭에서 보러가기 ▸';
      const close = document.createElement('button');
      close.type = 'button';
      close.className = 'erp-as-move__x';
      close.dataset.asMoveClose = String(orderId);
      close.textContent = '닫기';
      box.append(ico, txt, go, close);
      td.appendChild(box);
      tr.appendChild(td);
      return tr;
    }

    /**
     * 되돌리기 성공 직후 그 행 자리에 안내 줄을 남기고, 1.5초 뒤 행만 접는다.
     *
     * @param {HTMLInputElement} input 완료일 인풋(고객명 출처).
     * @param {HTMLTableRowElement} row 안내 줄을 붙일 행.
     * @returns {void}
     */
    function showAsReopenMoveNotice(input, row) {
      const orderId = orderIdOf(input);
      removeAsMoveNotice(orderId);
      const notice = buildAsMoveNoticeRow(
        orderId, (input.dataset.asCustomerName || '').trim(), row.cells.length || 1);
      row.parentNode.insertBefore(notice, row.nextSibling);
      row.classList.add('erp-as-row--leaving');
      window.setTimeout(() => {
        row.classList.add('erp-as-row--gone');
      }, AS_MOVE_NOTICE_ROW_DELAY_MS);
      notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    /**
     * AS 날짜 인풋 change 진입점. 완료일을 **비우는** 경우에만 건 상태별 확인을 거치고,
     * 나머지(방문일·완료일 입력)는 기존 저장 경로 그대로다.
     *
     * saveDateField 초입이 아니라 이 change 핸들러에 두는 이유: flushDateFieldIfNeeded·
     * 영업/택배 버튼(silent)·applyRefDateToAsVisit 등 무관한 경로에서도 팝업이 뜬다.
     * @param {HTMLInputElement} input .editable-date-as
     * @returns {Promise<void>}
     */
    async function handleAsDateInputChange(input) {
      const kind = getAsCompletedClearKind(input);
      if (!kind) {
        await saveDateField(input, { redirectAfterComplete: true });
        return;
      }
      const choice = await openAsCompletedClearDialog(input, kind);
      const orderId = orderIdOf(input);
      if (choice === 'cancel') {
        // 아무것도 저장하지 않고 원래 완료일로 되돌린다.
        syncDateFieldInputs(orderId, 'as_completed_date', getDateFieldSaveState(input).savedValue || '');
        return;
      }
      if (choice === 'new') {
        // 완료일 저장은 **취소**하고 재접수 화면으로 보낸다 — 새 건 발급 경로가
        // as_completed_date=None 을 이미 하므로(as_cycle_service.register_as_cycle) 여기서
        // 빈 값을 먼저 저장하면 건이 하나 열리기 전에 완료가 풀려 상태가 어긋난다.
        syncDateFieldInputs(orderId, 'as_completed_date', getDateFieldSaveState(input).savedValue || '');
        window.location.href = input.dataset.asReintakeUrl;
        return;
      }
      // 되돌리기는 그 행을 완료 탭에서 빼므로(legacy_status_projection) 왜 사라졌는지
      // **그 자리에** 남긴다(목업 1-A). 안내 줄을 낼 수 있으면 리다이렉트를 끈다 —
      // 페이지가 통째로 넘어가 버리면 남길 자리 자체가 없어진다.
      const noticeRow = (choice === 'reopen' && currentAsTab === 'completed')
        ? getVisibleAsTableRowForOrder(orderId)
        : null;
      try {
        await saveDateField(input, { silent: true, redirectAfterComplete: !noticeRow });
      } catch (err) {
        showFeedback('저장 실패: ' + String((err && err.message) || err || ''), true);
        return;
      }
      if (noticeRow) {
        showAsReopenMoveNotice(input, noticeRow);
        showFeedback('완료를 되돌렸어요 — 이 주문은 «미완료» 탭으로 옮겨집니다.');
        return;
      }
      showFeedback(choice === 'reopen'
        ? '완료를 되돌렸어요 — 이 주문은 «미완료» 탭으로 옮겨집니다.'
        : '잘못 남은 완료 날짜만 지웠어요. 상태는 그대로예요.');
    }

    // 모바일 v2 날짜 타일: 투명 date 입력은 터치 기기에선 탭 = 피커지만, 마우스(좁은 PC 창)
    // 로 누르면 보이지 않는 날짜 칸에 커서만 들어간다 → 정밀 포인터일 때만 피커를 직접 연다.
    // 터치에서 부르면 iOS 가 피커를 두 번 여는 수가 있어 막는다.
    addAsDashboardListener(document, 'click', (e) => {
      const input = e.target && e.target.closest ? e.target.closest('.erp-as-date-tile__input') : null;
      if (!input || typeof input.showPicker !== 'function') return;
      if (!window.matchMedia || !window.matchMedia('(pointer: fine)').matches) return;
      try {
        input.showPicker();
      } catch (err) {
        // 사용자 동작 밖·미지원 — 포커스는 이미 들어가 키보드 입력으로 대체된다.
      }
    });

    // 안내 줄 '닫기' — 문서 위임이라 fragment 스왑·행 재렌더 뒤에도 산다.
    addAsDashboardListener(document, 'click', (e) => {
      const btn = e.target && e.target.closest ? e.target.closest('[data-as-move-close]') : null;
      if (!btn) return;
      removeAsMoveNotice(btn.dataset.asMoveClose);
    });

    // --- per-card 바인딩 함수 (페이지별 렌더마다 init에서 호출, dataset 가드로 멱등) ---
    function bindAsDateAndWorkerInputs(scope) {
      const root = scope || document;
      root.querySelectorAll('.editable-date-as').forEach(input => {
        if (input.dataset.asDateBound === '1') return;
        input.dataset.asDateBound = '1';
        getDateFieldSaveState(input);
        addAsDashboardListener(input, 'change', function () {
          handleAsDateInputChange(this).catch(() => {});
        });
      });
      root.querySelectorAll('.as-construction-worker-list').forEach(list => {
        if (list.dataset.asWorkerInit === '1') return;
        list.dataset.asWorkerInit = '1';
        list.dataset.savedValue = formatAsConstructionWorkers(list.dataset.savedValue || '');
      });
    }

    // ═══════════════════════════════════════════════════════════════════════
    // 영업 전달 배정(salesDeliveryAssign) — AS 영업/택배 탭의 전달 건을 영업담당 실측
    // 일정에 태운다. 스펙 §7, 목업 AssignModal/NoCandidate 아트보드.
    //
    // 기존 '가까운 일정 찾기' IIFE(#scheduleSearchModal)를 **재사용하지 않는다**:
    // 엔드포인트(kind=measurement), 상태(4상태 + drift), 액션(8종)이 전부 다르다.
    // 이벤트는 기존 addAsDashboardListener 위임 인프라를 그대로 쓴다(AbortController 정리).
    // CSRF 는 전역 인터셉터가 붙인다 — 여기서 수동 부착하지 않는다.
    // 실패는 .alert/토스트로만 알리지 않는다(5초 자동 닫힘 = 무음 실패). 버튼 옆
    // 인라인 상태 텍스트(.js-as-sd-msg / .erp-as-sd-cand__msg / .js-as-sd-modal-msg)를 병행한다.
    // ═══════════════════════════════════════════════════════════════════════
    (function salesDeliveryAssign() {
      const SD_ENDPOINT = (orderId) => '/api/orders/' + encodeURIComponent(orderId) + '/sales-delivery';
      const KO_DOW = ['일', '월', '화', '수', '목', '금', '토'];

      let sdState = {
        orderId: '',
        address: '',
        lat: '',
        lng: '',
        customerName: '',
        reassign: false,
        lists: { distance: [], date: [], combined: [] },
      };

      function sdEscape(value) {
        if (value == null) return '';
        return String(value)
          .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
      }

      /** 셀 안 인라인 상태 텍스트 — 토스트와 함께 쓴다(무음 실패 금지). */
      function sdNote(fromEl, text, kind) {
        const cell = fromEl && fromEl.closest ? fromEl.closest('.erp-as-sd-cell') : null;
        const msg = cell ? cell.querySelector('.js-as-sd-msg') : null;
        if (!msg) return;
        msg.textContent = text || '';
        msg.classList.toggle('is-error', kind === 'error');
        msg.classList.toggle('is-ok', kind === 'ok');
      }

      function sdModalNote(text, isError) {
        const el = document.querySelector('#salesDeliveryModal .js-as-sd-modal-msg');
        if (!el) return;
        el.textContent = text || '';
        el.classList.toggle('is-error', !!isError);
      }

      /** POST /api/orders/<id>/sales-delivery — 응답은 {success, link, drift, display_state, method}. */
      async function postSalesDelivery(orderId, body) {
        const res = await fetch(SD_ENDPOINT(orderId), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
          credentials: 'same-origin',
          body: JSON.stringify(body),
        });
        return parseJsonResponse(res);
      }

      function sdErrorText(res, fallback) {
        const d = (res && res.data) || {};
        return String(d.message || d.error || fallback);
      }

      /**
       * 행 액션 공통 실행부 — 버튼 잠금 → POST → 성공 시 목록 재조회.
       *
       * 표시 상태의 SSOT 는 서버(as_dashboard_display)다. 낙관적으로 셀을 갈아끼우지 않고
       * 목록을 다시 받아 재계산시킨다(드리프트 배지·요약 pill 이 함께 움직여야 한다).
       *
       * @param {HTMLElement} btn 누른 버튼.
       * @param {object} body 요청 body({action, ...}).
       * @param {string} okText 성공 토스트 문구.
       * @returns {Promise<boolean>} 성공 여부.
       */
      async function runSalesDeliveryAction(btn, body, okText) {
        // 주문 식별자는 행 컨테이너에만 실린다 — 버튼은 orderIdOf 로 역참조한다.
        const orderId = orderIdOf(btn);
        if (!orderId) return false;
        btn.disabled = true;
        sdNote(btn, '처리 중...', '');
        let res;
        try {
          res = await postSalesDelivery(orderId, body);
        } catch (err) {
          btn.disabled = false;
          const text = '전달 배정 저장 실패: ' + String((err && err.message) || err || '네트워크 오류');
          sdNote(btn, text, 'error');
          showFeedback(text, true);
          return false;
        }
        if (!res.ok || res.data.success !== true) {
          btn.disabled = false;
          const text = sdErrorText(res, '전달 배정을 저장하지 못했습니다.');
          sdNote(btn, text, 'error');
          showFeedback(text, true);
          return false;
        }
        sdNote(btn, okText, 'ok');
        showFeedback(okText);
        window.location.href = buildAsDashboardUrl({ focus_order: orderId });
        return true;
      }

      // ── 후보 모달 ─────────────────────────────────────────────────────────
      function sdModalEl() {
        return document.getElementById('salesDeliveryModal');
      }

      function sdSetHint(html, isError) {
        const list = document.getElementById('salesDeliveryResults');
        if (!list) return;
        list.innerHTML = '<div class="erp-as-sd-modal__hint' + (isError ? ' erp-as-sd-modal__hint--error' : '')
          + '">' + html + '</div>';
      }

      function sdShowEmpty(show) {
        const empty = document.getElementById('salesDeliveryEmpty');
        const tabs = document.getElementById('salesDeliverySortTabs');
        const list = document.getElementById('salesDeliveryResults');
        if (empty) empty.classList.toggle('d-none', !show);
        if (tabs) tabs.classList.toggle('d-none', show);
        if (list) list.classList.toggle('d-none', show);
      }

      /** 'YYYY-MM-DD' → {md:'09-11', dow:'목'}. 파싱 실패면 원문 그대로. */
      function sdDateParts(value) {
        const text = String(value || '').slice(0, 10);
        const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);
        if (!m) return { md: text, dow: '' };
        const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
        return { md: m[2] + '-' + m[3], dow: KO_DOW[d.getDay()] || '' };
      }

      function sdCandidateHtml(item, index) {
        const parts = sdDateParts(item.date);
        const dist = item.distance_km != null ? item.distance_km + 'km'
          : (item.dist_km != null ? '약 ' + item.dist_km + 'km' : '');
        const dur = item.duration_min != null ? '차량 ' + item.duration_min + '분' : (item.score_text || '');
        return ''
          + '<div class="erp-as-sd-cand' + (index === 0 ? ' erp-as-sd-cand--top' : '') + '">'
          + '  <div class="erp-as-sd-cand__main">'
          + '    <div class="erp-as-sd-cand__date">'
          + '      <span class="erp-as-sd-cand__date-md">' + sdEscape(parts.md) + '</span>'
          + '      <span class="erp-as-sd-cand__date-dow">' + sdEscape(parts.dow) + '</span>'
          + '    </div>'
          + '    <div class="erp-as-sd-cand__body">'
          + '      <div class="erp-as-sd-cand__line">'
          + (item.manager ? '<span class="erp-as-sd-cand__manager">' + sdEscape(item.manager) + '</span>' : '')
          + '        <span class="erp-as-sd-cand__who">#' + sdEscape(item.id) + ' ' + sdEscape(item.customer_name) + '</span>'
          + (item.time ? '<span class="erp-as-sd-cand__time">' + sdEscape(item.time) + '</span>' : '')
          + '      </div>'
          + '      <span class="erp-as-sd-cand__addr">' + sdEscape(item.address) + '</span>'
          + '    </div>'
          + '    <div class="erp-as-sd-cand__dist">'
          + '      <span>' + sdEscape(dist) + '</span>'
          + '      <span class="erp-as-sd-cand__dist-sub">' + sdEscape(dur) + '</span>'
          + '    </div>'
          + '  </div>'
          + '  <div class="erp-as-sd-cand__foot">'
          + '    <span class="erp-as-sd-cand__note">' + sdEscape(item.type || '실측') + ' 일정</span>'
          + '    <span class="erp-as-sd-cand__msg js-as-sd-cand-msg" role="status"></span>'
          + '    <button type="button" class="erp-as-sd-cand__pick js-as-sd-pick" data-ref-order-id="' + sdEscape(item.id) + '">'
          + '이 일정에 태우기</button>'
          + '  </div>'
          + '</div>';
      }

      function sdRenderList(sort) {
        const list = document.getElementById('salesDeliveryResults');
        if (!list) return;
        const items = sdState.lists[sort] || [];
        if (!items.length) {
          sdSetHint('이 정렬에는 후보가 없습니다.');
          return;
        }
        list.innerHTML = items.map(sdCandidateHtml).join('');
      }

      /**
       * 후보 조회 — GET /api/orders/nearby?kind=measurement.
       *
       * 후보 0건이고 서버가 parcel_suggested 를 주면 택배 전환 빈 상태를 1차로 낸다
       * (사용자 결정 2026-09-09 — 근처 실측이 없으면 택배를 먼저 권한다).
       */
      async function sdRunSearch() {
        sdShowEmpty(false);
        sdSetHint('근처 실측 일정을 찾는 중입니다...');
        const radius = document.getElementById('salesDeliveryRadius');
        if (radius) radius.textContent = '';
        try {
          const params = new URLSearchParams({ kind: 'measurement', address: sdState.address });
          if (sdState.orderId) params.append('exclude_id', sdState.orderId);
          if (sdState.lat && sdState.lng) {
            params.append('lat', sdState.lat);
            params.append('lng', sdState.lng);
          }
          const res = await fetch('/api/orders/nearby?' + params.toString(), { credentials: 'same-origin' });
          const parsed = await parseJsonResponse(res);
          if (!parsed.ok || parsed.data.success !== true) {
            throw new Error(sdErrorText(parsed, '후보를 불러오지 못했습니다.'));
          }
          const data = parsed.data;
          sdState.lists = {
            distance: data.by_distance || [],
            date: data.by_date || [],
            combined: data.by_combined || [],
          };
          const hasAny = sdState.lists.distance.length || sdState.lists.date.length
            || sdState.lists.combined.length;
          if (!hasAny) {
            // parcel_suggested 가 아니어도 후보가 없으면 같은 빈 상태를 낸다 —
            // 사람이 볼 화면은 하나뿐이고, 택배 버튼은 언제나 유효한 출구다.
            sdShowEmpty(true);
            return;
          }
          if (radius && data.search_radius_km) radius.textContent = '반경 ' + data.search_radius_km + 'km';
          const tabs = document.getElementById('salesDeliverySortTabs');
          if (tabs) {
            tabs.querySelectorAll('.nav-link').forEach((t, i) => t.classList.toggle('active', i === 0));
          }
          sdRenderList('distance');
        } catch (err) {
          sdSetHint(sdEscape(String((err && err.message) || err || '오류가 발생했습니다.')), true);
        }
      }

      addAsDashboardListener(document.body, 'click', async function (e) {
        const btn = e.target.closest ? e.target.closest('.js-as-sd-open') : null;
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        const modalEl = sdModalEl();
        if (!modalEl) {
          showFeedback('화면이 오래되었습니다. 새로고침(F5) 해주세요.', true);
          return;
        }
        sdState = {
          orderId: orderIdOf(btn),
          address: btn.dataset.address || '',
          lat: btn.dataset.lat || '',
          lng: btn.dataset.lng || '',
          customerName: btn.dataset.customerName || '',
          reassign: btn.dataset.reassign === '1',
          lists: { distance: [], date: [], combined: [] },
        };
        const subtitle = document.getElementById('salesDeliveryModalSubtitle');
        if (subtitle) {
          subtitle.textContent = 'AS #' + sdState.orderId
            + (sdState.customerName ? ' · ' + sdState.customerName : '');
        }
        const addrEl = document.getElementById('salesDeliveryModalAddress');
        if (addrEl) addrEl.textContent = sdState.address || '주소 없음';
        sdModalNote('', false);
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
        if (!sdState.address) {
          sdSetHint('주소가 없어 근처 실측 일정을 찾을 수 없습니다. 주문 주소를 먼저 채워주세요.', true);
          return;
        }
        await sdRunSearch();
      });

      addAsDashboardListener(document.getElementById('salesDeliverySortTabs'), 'click', function (e) {
        const tab = e.target.closest ? e.target.closest('[data-sd-sort]') : null;
        if (!tab) return;
        this.querySelectorAll('.nav-link').forEach((t) => t.classList.remove('active'));
        tab.classList.add('active');
        sdRenderList(tab.dataset.sdSort);
      });

      // 후보 선택 = 배정/재배정. ref_date·담당자는 서버가 실측 주문에서 다시 읽는다(스펙 §5).
      addAsDashboardListener(document.body, 'click', async function (e) {
        const btn = e.target.closest ? e.target.closest('.js-as-sd-pick') : null;
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        const msgEl = btn.parentElement ? btn.parentElement.querySelector('.js-as-sd-cand-msg') : null;
        if (msgEl) msgEl.textContent = '';
        btn.disabled = true;
        let res;
        try {
          res = await postSalesDelivery(sdState.orderId, {
            action: sdState.reassign ? 'reassign' : 'assign',
            ref_order_id: parseInt(btn.dataset.refOrderId, 10),
          });
        } catch (err) {
          btn.disabled = false;
          const text = String((err && err.message) || err || '배정 중 오류가 발생했습니다.');
          if (msgEl) msgEl.textContent = text;
          sdModalNote(text, true);
          return;
        }
        if (!res.ok || res.data.success !== true) {
          btn.disabled = false;
          const text = sdErrorText(res, '배정에 실패했습니다.');
          if (msgEl) msgEl.textContent = text;
          sdModalNote(text, true);
          return;
        }
        showFeedback('실측 일정에 전달을 태웠습니다.');
        window.location.href = buildAsDashboardUrl({ focus_order: sdState.orderId });
      });

      // 택배 전환 — 모달 푸터/빈 상태 두 버튼이 같은 훅을 쓴다(문구·경로 1개).
      addAsDashboardListener(document.body, 'click', async function (e) {
        const btn = e.target.closest ? e.target.closest('.js-as-sd-parcel') : null;
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        const carrier = document.getElementById('salesDeliveryCarrier');
        const tracking = document.getElementById('salesDeliveryTracking');
        btn.disabled = true;
        sdModalNote('처리 중...', false);
        let res;
        try {
          res = await postSalesDelivery(sdState.orderId, {
            action: 'parcel',
            carrier: carrier ? carrier.value.trim() : '',
            tracking_no: tracking ? tracking.value.trim() : '',
          });
        } catch (err) {
          btn.disabled = false;
          sdModalNote('택배 전환 실패: ' + String((err && err.message) || err || '네트워크 오류'), true);
          return;
        }
        if (!res.ok || res.data.success !== true) {
          btn.disabled = false;
          sdModalNote(sdErrorText(res, '택배 전환에 실패했습니다.'), true);
          return;
        }
        showFeedback('택배로 보내는 것으로 바꿨습니다.');
        window.location.href = buildAsDashboardUrl({ focus_order: sdState.orderId });
      });

      // ── 행 액션(배정 해제 / 전달 완료 / 되돌리기 / 택배 취소 / 일정변경 확인) ──
      const SD_ROW_ACTIONS = [
        { hook: '.js-as-sd-unassign', action: 'unassign', ok: '배정을 해제했습니다.' },
        { hook: '.js-as-sd-deliver', action: 'deliver', ok: '전달 완료로 기록했습니다.' },
        { hook: '.js-as-sd-undeliver', action: 'undeliver', ok: '전달 완료를 되돌렸습니다.' },
        { hook: '.js-as-sd-parcel-cancel', action: 'parcel_cancel', ok: '택배 전환을 취소했습니다.' },
        { hook: '.js-as-sd-ack', action: 'ack', ok: '바뀐 실측일 그대로 유지합니다.' },
      ];

      addAsDashboardListener(document.body, 'click', async function (e) {
        if (!e.target.closest) return;
        for (const spec of SD_ROW_ACTIONS) {
          const btn = e.target.closest(spec.hook);
          if (!btn) continue;
          e.preventDefault();
          e.stopPropagation();
          await runSalesDeliveryAction(btn, { action: spec.action }, spec.ok);
          return;
        }
      });
    })();

    }

    // static defer 모듈 부트스트랩:
    // - 최초 풀페이지 로드: defer 실행 시점 readyState는 'interactive'(아직 다른 defer 스크립트(bootstrap.bundle 등) 미실행)
    //   → DOMContentLoaded까지 대기해야 bootstrap/flatpickr 등 전역이 모두 준비된다.
    // - erp-shell fragment swap: 페이지가 이미 'complete' → 즉시 init(스왑마다 재실행, AbortController로 idempotent).
    if (document.readyState === 'complete') {
      initAsDashboard();
    } else {
      document.addEventListener('DOMContentLoaded', initAsDashboard, { once: true });
    }
  })();
