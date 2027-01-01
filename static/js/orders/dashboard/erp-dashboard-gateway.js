        var __drawingGatewayImageGroups = {};

        function gatewayFileName(f) {
          return String((f && f.filename) || '첨부파일');
        }

        // 저장된 URL 은 믿지 않는다(검증 없이 저장된 옛 값 — javascript: 가능). key 로만 만든다.
        function gatewayViewUrl(f) {
          return (f && f.key) ? `/api/files/view/${f.key}` : '';
        }

        // 작은 그림 주소(SPEC 2026-11-19 · 2026-11-20-mid-size-image). size 640 은 교체 대상 카드용이고, 안 적으면 320 이다.
        // 판정은 서버 foms/services/files/list_thumb.py is_list_thumb_source 와 같은 규칙(그림 확장자 · 점 없는 한글 이름
        // `_png` 꼴 · 파생 파일 제외). 만들 수 없는 key 면 '' 를 돌려주고, 부르는 쪽이 원본 주소를 쓴다.
        function gatewaySmallUrl(key, size) {
          const text = String(key || '').trim();
          if (!text) return '';
          const name = text.split('/').pop().toLowerCase();
          if (/^(thumb_|pthumb720_|pview1920_|sthumb320_|sthumb640_)/.test(name)) return '';
          const exts = ['jpg', 'jpeg', 'png', 'webp', 'gif', 'bmp'];
          const dot = name.lastIndexOf('.');
          const tail = dot >= 0 ? name.slice(dot + 1) : name.split('_').pop();
          const query = size === 640 ? '?w=640' : '';
          return exts.indexOf(tail) >= 0 ? `/api/files/thumb/${text}${query}` : '';
        }

        function gatewayDownloadUrl(f) {
          return (f && f.key) ? `/api/files/download/${f.key}` : '';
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
