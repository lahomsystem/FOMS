function drawingActionLabel(action) {
          const map = {
            TRANSFER: '도면 전달',
            REQUEST_REVISION: '수정 요청',
            REVISION_CANCELLED: '수정요청 취소',
            CANCEL_TRANSFER: '전달 취소'
          };
          return map[action] || (action || '기타');
        }

        // 번호만 보이면 도면 장 안의 페이지 번호와 헷갈린다(#5600) — 이력에 실린 파일 이름을 붙인다.
        function drawingHistoryNames(history) {
          const names = {};
          (Array.isArray(history) ? history : []).forEach((ev) => {
            ['files', 'previous_current_files'].forEach((bucket) => {
              const list = ev && Array.isArray(ev[bucket]) ? ev[bucket] : [];
              list.forEach((f) => {
                const key = String((f && f.key) || '').trim();
                if (key && f.filename && !names[key]) names[key] = String(f.filename).replace(/\.[^.]+$/, '');
              });
            });
          });
          return names;
        }

        function drawingTargetLabel(h, names) {
          if (!h || typeof h !== 'object') return '';
          const n = Number(h.target_drawing_number || h.replace_target_number || 0);
          if (!(n > 0)) return '';
          const key = String(h.target_drawing_key || h.replace_target_key || '').trim();
          const name = key && names ? names[key] : '';
          return name ? `${n}번 · ${name}` : `${n}번 대상`;
        }

        var __drawingGatewayImageGroups = {};
        var __drawingGatewayViewerFiles = [];
        var __drawingGatewayViewerIndex = 0;
        var __drawingGatewayViewerScale = 1;
        var __drawingGatewayViewerPanX = 0;
        var __drawingGatewayViewerPanY = 0;
        var __drawingGatewayViewerDragging = false;
        var __drawingGatewayViewerStartX = 0;
        var __drawingGatewayViewerStartY = 0;
        var __drawingGatewayViewerStartPanX = 0;
        var __drawingGatewayViewerStartPanY = 0;
        var __drawingGatewayViewerTouchDistance = 0;
        var __drawingGatewayViewerTouchScale = 1;
        window.__fomsDrawingGatewayViewerBound = false;

        function gatewayFileName(f) {
          return String((f && f.filename) || '첨부파일');
        }

        // 저장된 URL 은 믿지 않는다(검증 없이 저장된 옛 값 — javascript: 가능). key 로만 만든다.
        function gatewayViewUrl(f) {
          return (f && f.key) ? `/api/files/view/${f.key}` : '';
        }

        // 110x84 칸 <img src> 전용 320px 작은 그림 길(SPEC 2026-11-19). 판정은 서버
        // foms/services/files/list_thumb.py is_list_thumb_source 와 같은 규칙(그림 확장자 · 점 없는 한글 이름
        // `_png` 꼴 · 파생 파일 제외). 만들 수 없는 key 면 '' — 원본 주소를 쓴다. 판정이 어긋나 404 가 나도
        // 칸의 onerror 가 원본(data-full-src)으로 한 번 되돌린다. 눌러 크게 보기는 gatewayViewUrl(원본).
        // size 640 = 중간 크기 칸(교체 대상 카드 등)용 `?w=640`(SPEC 2026-11-20-mid-size-image). 320(기본)은 꼬리 없음.
        function gatewaySmallUrl(key, size) {
          const text = String(key || '').trim();
          if (!text) return '';
          const name = text.split('/').pop().toLowerCase();
          if (/^(thumb_|pthumb720_|sthumb320_|sthumb640_)/.test(name)) return '';
          const exts = ['jpg', 'jpeg', 'png', 'webp', 'gif', 'bmp'];
          const dot = name.lastIndexOf('.');
          const tail = dot >= 0 ? name.slice(dot + 1) : name.split('_').pop();
          const query = size === 640 ? '?w=640' : '';
          return exts.indexOf(tail) >= 0 ? `/api/files/thumb/${text}${query}` : '';
        }

        function gatewayDownloadUrl(f) {
          return (f && f.key) ? `/api/files/download/${f.key}` : '';
        }

        function isGatewayImageFile(f) {
          const probe = `${gatewayFileName(f)} ${gatewayViewUrl(f)} ${String((f && f.key) || '')}`.toLowerCase();
          return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(probe);
        }

        function getDrawingGatewayViewerElements() {
          return {
            root: document.getElementById('drawing-gateway-image-viewer'),
            backdrop: document.getElementById('drawing-gateway-viewer-backdrop'),
            closeBtn: document.getElementById('drawing-gateway-viewer-close'),
            prevBtn: document.getElementById('drawing-gateway-viewer-prev'),
            nextBtn: document.getElementById('drawing-gateway-viewer-next'),
            stage: document.getElementById('drawing-gateway-viewer-stage'),
            image: document.getElementById('drawing-gateway-viewer-image'),
            zoomBadge: document.getElementById('drawing-gateway-viewer-zoom-badge'),
            filename: document.getElementById('drawing-gateway-viewer-filename'),
            counter: document.getElementById('drawing-gateway-viewer-counter')
          };
        }

        function applyDrawingGatewayViewerTransform() {
          const { image, zoomBadge } = getDrawingGatewayViewerElements();
          if (!image || !zoomBadge) return;
          const uz = (window.fomsUiZoom ? window.fomsUiZoom() : 1);  // 옮김은 보이는 px(clientX) — 화면 크기 배율이 붙으면 나눈다
          image.style.transform = `translate(${__drawingGatewayViewerPanX / uz}px, ${__drawingGatewayViewerPanY / uz}px) scale(${__drawingGatewayViewerScale})`;
          zoomBadge.textContent = `${Math.round(__drawingGatewayViewerScale * 100)}%`;
          zoomBadge.style.display = __drawingGatewayViewerScale === 1 ? 'none' : 'block';
          positionDrawingGatewayViewerNav();
        }

        function positionDrawingGatewayViewerNav() {
          const { root, image, prevBtn, nextBtn } = getDrawingGatewayViewerElements();
          if (!root || !image || !prevBtn || !nextBtn) return;
          if (!root.classList.contains('gateway-has-multiple')) return;

          const rootRect = root.getBoundingClientRect();
          const imgRect = image.getBoundingClientRect();
          if (!imgRect.width || !imgRect.height || !rootRect.width || !rootRect.height) return;

          const navSize = 48;
          const edgePad = 10;
          const minX = 12;
          const maxX = Math.max(minX, rootRect.width - navSize - 12);
          const centerY = Math.max(28, Math.min(rootRect.height - 28, (imgRect.top - rootRect.top) + (imgRect.height / 2)));

          let leftX = (imgRect.left - rootRect.left) + edgePad;
          let rightX = (imgRect.right - rootRect.left) - navSize - edgePad;
          leftX = Math.max(minX, Math.min(maxX, leftX));
          rightX = Math.max(minX, Math.min(maxX, rightX));
          if (rightX - leftX < navSize + 12) {
            leftX = Math.max(minX, leftX - 24);
            rightX = Math.min(maxX, rightX + 24);
          }

          const uzNav = (window.fomsUiZoom ? window.fomsUiZoom() : 1);  // rect 는 보이는 px, style 은 배율 전 px
          prevBtn.style.left = `${leftX / uzNav}px`;
          prevBtn.style.right = 'auto';
          prevBtn.style.top = `${centerY / uzNav}px`;

          nextBtn.style.left = `${rightX / uzNav}px`;
          nextBtn.style.right = 'auto';
          nextBtn.style.top = `${centerY / uzNav}px`;
        }

        function resetDrawingGatewayViewerTransform() {
          __drawingGatewayViewerScale = 1;
          __drawingGatewayViewerPanX = 0;
          __drawingGatewayViewerPanY = 0;
          applyDrawingGatewayViewerTransform();
        }

        function zoomDrawingGatewayViewerAt(deltaY, clientX, clientY) {
          const { stage } = getDrawingGatewayViewerElements();
          if (!stage) return;
          const rect = stage.getBoundingClientRect();
          const centerX = rect.left + rect.width / 2;
          const centerY = rect.top + rect.height / 2;
          const x = clientX - centerX;
          const y = clientY - centerY;

          const oldScale = __drawingGatewayViewerScale;
          const zoomFactor = deltaY > 0 ? 0.9 : 1.1;
          __drawingGatewayViewerScale = Math.max(0.5, Math.min(10, __drawingGatewayViewerScale * zoomFactor));

          if (__drawingGatewayViewerScale !== oldScale) {
            const ratio = __drawingGatewayViewerScale / oldScale;
            __drawingGatewayViewerPanX = x - (x - __drawingGatewayViewerPanX) * ratio;
            __drawingGatewayViewerPanY = y - (y - __drawingGatewayViewerPanY) * ratio;
          }
          applyDrawingGatewayViewerTransform();
        }

        function updateDrawingGatewayViewerNav() {
          const { prevBtn, nextBtn, counter, root } = getDrawingGatewayViewerElements();
          const total = __drawingGatewayViewerFiles.length;
          const current = __drawingGatewayViewerIndex + 1;
          const hasMultiple = total > 1;
          if (counter) counter.textContent = `${current} / ${total}`;
          if (prevBtn) prevBtn.style.display = hasMultiple ? 'flex' : 'none';
          if (nextBtn) nextBtn.style.display = hasMultiple ? 'flex' : 'none';
          if (root) {
            root.classList.toggle('gateway-has-multiple', hasMultiple);
            if (!hasMultiple) root.classList.remove('gateway-nav-visible');
          }
          requestAnimationFrame(positionDrawingGatewayViewerNav);
        }

        function renderDrawingGatewayViewerImage() {
          const { image, filename } = getDrawingGatewayViewerElements();
          if (!image || !filename) return;
          const current = __drawingGatewayViewerFiles[__drawingGatewayViewerIndex];
          if (!current) return;
          image.src = gatewayViewUrl(current);
          image.alt = gatewayFileName(current);
          filename.textContent = gatewayFileName(current);
          resetDrawingGatewayViewerTransform();
          updateDrawingGatewayViewerNav();
        }

        function showPrevDrawingGatewayImage() {
          if (!__drawingGatewayViewerFiles.length) return;
          __drawingGatewayViewerIndex = (__drawingGatewayViewerIndex - 1 + __drawingGatewayViewerFiles.length) % __drawingGatewayViewerFiles.length;
          renderDrawingGatewayViewerImage();
        }

        function showNextDrawingGatewayImage() {
          if (!__drawingGatewayViewerFiles.length) return;
          __drawingGatewayViewerIndex = (__drawingGatewayViewerIndex + 1) % __drawingGatewayViewerFiles.length;
          renderDrawingGatewayViewerImage();
        }

        function closeDrawingGatewayImageViewer() {
          const { root } = getDrawingGatewayViewerElements();
          if (!root) return;
          root.classList.remove('gateway-nav-visible');
          root.classList.add('d-none');
          root.setAttribute('aria-hidden', 'true');
          document.body.style.overflow = '';
        }

        function openDrawingGatewayImageViewer(groupKey, index) {
          const files = __drawingGatewayImageGroups[groupKey] || [];
          if (!files.length) return;
          
          if (window.GlobalImageViewer) {
             const viewerFiles = files.map(f => ({
                view_url: gatewayViewUrl(f),
                download_url: gatewayDownloadUrl(f),
                filename: gatewayFileName(f),
                file_type: 'image',
                key: (f && f.key) || ''
             }));
             window.GlobalImageViewer.open(viewerFiles, index || 0);
          } else {
             console.error('GlobalImageViewer not found');
             alert('이미지 뷰어를 불러올 수 없습니다.');
          }
        }

        function initDrawingGatewayImageViewer() {
          if (window.__fomsDrawingGatewayViewerBound) return;
          const { backdrop, closeBtn, prevBtn, nextBtn, stage, root, image } = getDrawingGatewayViewerElements();
          if (!stage || !root || !image) return;
          window.__fomsDrawingGatewayViewerBound = true;

          if (backdrop) backdrop.addEventListener('click', closeDrawingGatewayImageViewer);
          if (closeBtn) closeBtn.addEventListener('click', closeDrawingGatewayImageViewer);
          if (prevBtn) prevBtn.addEventListener('click', showPrevDrawingGatewayImage);
          if (nextBtn) nextBtn.addEventListener('click', showNextDrawingGatewayImage);

          root.addEventListener('mouseenter', () => {
            if (root.classList.contains('gateway-has-multiple')) {
              root.classList.add('gateway-nav-visible');
            }
          });
          root.addEventListener('mousemove', () => {
            if (root.classList.contains('gateway-has-multiple')) {
              root.classList.add('gateway-nav-visible');
            }
          });
          root.addEventListener('mouseleave', () => {
            root.classList.remove('gateway-nav-visible');
          });
          image.addEventListener('load', () => requestAnimationFrame(positionDrawingGatewayViewerNav));
          window.addEventListener('resize', () => {
            if (!root.classList.contains('d-none')) requestAnimationFrame(positionDrawingGatewayViewerNav);
          });

          document.addEventListener('keydown', (e) => {
            if (root.classList.contains('d-none')) return;
            if (e.key === 'Escape') closeDrawingGatewayImageViewer();
            else if (e.key === 'ArrowLeft') showPrevDrawingGatewayImage();
            else if (e.key === 'ArrowRight') showNextDrawingGatewayImage();
          });

          stage.addEventListener('wheel', (e) => {
            if (root.classList.contains('d-none')) return;
            e.preventDefault();
            zoomDrawingGatewayViewerAt(e.deltaY, e.clientX, e.clientY);
          }, { passive: false });

          stage.addEventListener('mousedown', (e) => {
            if (__drawingGatewayViewerScale <= 1) return;
            __drawingGatewayViewerDragging = true;
            stage.style.cursor = 'grabbing';
            __drawingGatewayViewerStartX = e.clientX;
            __drawingGatewayViewerStartY = e.clientY;
            __drawingGatewayViewerStartPanX = __drawingGatewayViewerPanX;
            __drawingGatewayViewerStartPanY = __drawingGatewayViewerPanY;
            e.preventDefault();
          });

          document.addEventListener('mousemove', (e) => {
            if (!__drawingGatewayViewerDragging) return;
            __drawingGatewayViewerPanX = __drawingGatewayViewerStartPanX + (e.clientX - __drawingGatewayViewerStartX);
            __drawingGatewayViewerPanY = __drawingGatewayViewerStartPanY + (e.clientY - __drawingGatewayViewerStartY);
            applyDrawingGatewayViewerTransform();
          });

          document.addEventListener('mouseup', () => {
            if (!__drawingGatewayViewerDragging) return;
            __drawingGatewayViewerDragging = false;
            stage.style.cursor = __drawingGatewayViewerScale > 1 ? 'grab' : 'default';
          });

          stage.addEventListener('dblclick', () => resetDrawingGatewayViewerTransform());

          const rebaseDrawingGatewayViewerPan = (t) => { __drawingGatewayViewerStartX = t.clientX; __drawingGatewayViewerStartY = t.clientY; __drawingGatewayViewerStartPanX = __drawingGatewayViewerPanX; __drawingGatewayViewerStartPanY = __drawingGatewayViewerPanY; };
          stage.addEventListener('touchstart', (e) => {
            if (e.touches.length === 1) rebaseDrawingGatewayViewerPan(e.touches[0]);
            else if (e.touches.length === 2) {
              const t1 = e.touches[0];
              const t2 = e.touches[1];
              __drawingGatewayViewerTouchDistance = Math.hypot(t2.clientX - t1.clientX, t2.clientY - t1.clientY);
              __drawingGatewayViewerTouchScale = __drawingGatewayViewerScale;
            }
          }, { passive: true });

          stage.addEventListener('touchmove', (e) => {
            if (root.classList.contains('d-none')) return;
            if (e.touches.length === 1 && __drawingGatewayViewerScale > 1) {
              e.preventDefault();
              const t = e.touches[0];
              __drawingGatewayViewerPanX = __drawingGatewayViewerStartPanX + (t.clientX - __drawingGatewayViewerStartX);
              __drawingGatewayViewerPanY = __drawingGatewayViewerStartPanY + (t.clientY - __drawingGatewayViewerStartY);
              applyDrawingGatewayViewerTransform();
            } else if (e.touches.length === 2) {
              e.preventDefault();
              const t1 = e.touches[0];
              const t2 = e.touches[1];
              const distance = Math.hypot(t2.clientX - t1.clientX, t2.clientY - t1.clientY);
              __drawingGatewayViewerScale = Math.max(0.5, Math.min(10, __drawingGatewayViewerTouchScale * (distance / (__drawingGatewayViewerTouchDistance || distance))));
              applyDrawingGatewayViewerTransform();
            }
          }, { passive: false });

          // 두 손가락 중 하나를 떼면 남은 손가락으로 기준을 다시 잡아 그림이 튀지 않게 한다.
          ['touchend', 'touchcancel'].forEach((type) => stage.addEventListener(type, (e) => { if (e.touches.length === 1) rebaseDrawingGatewayViewerPan(e.touches[0]); }, { passive: true }));
        }

        function renderGatewayFiles(files, groupKey) {
          if (!Array.isArray(files) || files.length === 0) return '';
          // key 가 없는 항목은 링크를 그리지 않고 개수만 알린다.
          const hiddenCount = files.filter(f => !(f && f.key)).length;
          files = files.filter(f => f && f.key);

          const imageFiles = files.filter(isGatewayImageFile);
          __drawingGatewayImageGroups[groupKey] = imageFiles;

          const imageItems = imageFiles.map((f, idx) => {
            const name = escapeHtml(gatewayFileName(f));
            const viewUrl = escapeHtml(gatewayViewUrl(f));
            const smallUrl = escapeHtml(gatewaySmallUrl(f.key) || gatewayViewUrl(f));
            const downloadUrl = escapeHtml(gatewayDownloadUrl(f));
            return `
              <div class="drawing-gateway-thumb-wrap me-2 mb-2">
                <div class="drawing-gateway-thumb" onclick="openDrawingGatewayImageViewer('${groupKey}', ${idx})">
                  <img src="${smallUrl}" data-full-src="${viewUrl}" alt="${name}" loading="lazy" onerror="this.onerror=null;if(this.dataset.fullSrc)this.src=this.dataset.fullSrc;">
                </div>
                <div class="small text-truncate mt-1" title="${name}" style="max-width: 110px;">${name}</div>
                <a href="${downloadUrl}" target="_blank" rel="noopener" class="small text-muted">
                  <i class="fas fa-download"></i>
                </a>
              </div>
            `;
          }).join('');

          const fileItems = files.filter(f => !isGatewayImageFile(f)).map((f) => {
            const name = escapeHtml(gatewayFileName(f));
            const viewUrl = escapeHtml(gatewayViewUrl(f));
            const downloadUrl = escapeHtml(gatewayDownloadUrl(f));
            return `
              <div class="d-flex align-items-center gap-1 me-2 mb-1">
                <i class="fas fa-paperclip text-secondary"></i>
                <a href="${viewUrl}" target="_blank" rel="noopener" class="small">${name}</a>
                <a href="${downloadUrl}" target="_blank" rel="noopener" class="small text-muted">
                  <i class="fas fa-download"></i>
                </a>
              </div>
            `;
          }).join('');

          const hiddenNote = hiddenCount ? `<div class="small text-muted">첨부 ${hiddenCount}건은 여기서 열 수 없음</div>` : '';
          return `
            <div class="d-flex flex-wrap mt-1">
              ${imageItems}
              ${fileItems}
            </div>
            ${hiddenNote}
          `;
        }


        function renderDrawingGatewayTimeline(history) {
          if (!Array.isArray(history) || history.length === 0) {
            return '<div class="text-muted small">아직 요청/전달 이력이 없습니다.</div>';
          }
          const names = drawingHistoryNames(history);
          const sorted = [...history].reverse();
          return sorted.map((h, idx) => {
            const action = drawingActionLabel(h.action);
            const byName = escapeHtml(h.by_user_name || '알 수 없음');
            const when = escapeHtml(h.transferred_at || h.at || '');
            const note = escapeHtml(h.action === 'REVISION_CANCELLED'
              ? (h.reason ? `취소 이유: ${h.reason}` : '')
              : (h.note || ''));
            const cancelledReq = (h.action === 'REVISION_CANCELLED' && h.request) ? h.request : null;
            const cancelledNote = cancelledReq && cancelledReq.note ? escapeHtml(`원래 요청: ${cancelledReq.note}`) : '';
            const targetLabel = escapeHtml(drawingTargetLabel(h, names));
            const groupKey = `gateway_${idx}_${String(h.transferred_at || h.at || '').replace(/[^0-9A-Za-z]/g, '')}`;
            const filesHtml = renderGatewayFiles(h.files || [], groupKey);
            const badgeClass = h.action === 'REQUEST_REVISION'
              ? 'bg-danger'
              : (h.action === 'TRANSFER' ? 'bg-primary'
                : (h.action === 'REVISION_CANCELLED' ? 'bg-warning text-dark' : 'bg-secondary'));
            return `
              <div class="border rounded p-2 mb-2 bg-white">
                <div class="d-flex justify-content-between align-items-center flex-wrap gap-2">
                  <div>
                    <span class="badge ${badgeClass}">${action}</span>
                    <span class="small text-muted ms-2">${byName}</span>
                    ${targetLabel ? `<span class="badge bg-info text-dark ms-1">${targetLabel}</span>` : ''}
                  </div>
                  <span class="small text-muted">${when}</span>
                </div>
                ${note ? `<div class="small mt-1">${note}</div>` : ''}
                ${cancelledNote ? `<div class="small text-muted mt-1">${cancelledNote}</div>` : ''}
                ${filesHtml}
              </div>
            `;
          }).join('');
        }
