/**
 * 파일 업로드 시 실제 업로드 %를 보여주기 위한 XHR 기반 업로드 유틸.
 * fetch()는 upload progress 이벤트를 지원하지 않으므로 XMLHttpRequest 사용.
 * 사용: uploadWithProgress(url, formData, { onProgress: (percent) => { ... } }).then(data => ...)
 */
(function () {
  'use strict';

  function uploadWithProgress(url, formData, options) {
    options = options || {};
    var onProgress = options.onProgress || function () { };
    var timeout = options.timeout != null ? options.timeout : 300000;

    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      xhr.timeout = timeout;

      xhr.upload.addEventListener('progress', function (e) {
        if (e.lengthComputable) {
          var percent = Math.round((e.loaded / e.total) * 100);
          onProgress(percent);
        }
      });

      xhr.addEventListener('load', function () {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            var data = JSON.parse(xhr.responseText);
            resolve(data);
          } catch (err) {
            reject(new Error('응답 파싱 실패'));
          }
        } else {
          // 서버가 JSON 으로 이유를 준 실패(예: 409 DRAWING_FINAL_EXISTS)는 본문을 함께 싣는다.
          var httpErr = new Error('HTTP ' + xhr.status);
          httpErr.status = xhr.status;
          try { httpErr.body = JSON.parse(xhr.responseText); } catch (_) { httpErr.body = null; }
          reject(httpErr);
        }
      });

      xhr.addEventListener('error', function () {
        reject(new Error('네트워크 오류'));
      });

      xhr.addEventListener('timeout', function () {
        reject(new Error('업로드 시간 초과'));
      });

      xhr.open('POST', url);
      xhr.send(formData);
    });
  }

  window.uploadWithProgress = uploadWithProgress;

  var COMPRESSIBLE_IMAGE_TYPES = {
    'image/jpeg': true,
    'image/png': true,
    'image/webp': true
  };

  function fomsIsCoarsePointer() {
    try {
      return !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    } catch (_) {
      return false;
    }
  }

  function fomsGetUploadQueuePolicy(options) {
    options = options || {};
    var mobile = options.mobile != null ? !!options.mobile : fomsIsCoarsePointer();
    return {
      compressConcurrency: Number(options.compressConcurrency || (mobile ? 1 : 2)),
      uploadConcurrency: Number(options.uploadConcurrency || (mobile ? 3 : 5)),
      mobile: mobile
    };
  }

  function fomsShouldCompressImage(file, options) {
    options = options || {};
    var minSize = options.minSizeBytes || 800 * 1024;
    if (!file || !file.type || !COMPRESSIBLE_IMAGE_TYPES[file.type]) return false;
    if (file.size && file.size < minSize) return false;
    return true;
  }

  function fomsNextFrame() {
    return new Promise(function (resolve) {
      var raf = window.requestAnimationFrame || function (cb) { return window.setTimeout(cb, 0); };
      raf(function () { resolve(); });
    });
  }

  // 사진 종류(시공 · AS · 실측)인지 — PC 에서 붙여넣은 사진은 PNG 로 들어와 PNG 로는 거의 안 줄어든다(AS 1.5MB 넘는 741장 대부분, 2026-12-17 운영 측정).
  // 이 종류의 큰 PNG 는 JPG 로 바꿔 줄인다. 도면(category 'drawing' · AS 도면)은 가는 선이 뭉개지므로 PNG 그대로 둔다.
  function fomsIsPhotoCategory(category, asKind) {
    return ['construction', 'as', 'measurement'].indexOf(String(category || '')) >= 0 && asKind !== 'drawing';
  }

  // 반투명 픽셀 비율(0~1). 캡처해 붙여넣은 사진은 가장자리 몇 줄만 반투명한 일이 있다
  // (2026-12-18 운영: 주문 6275 시공 사진 4장, 반투명 0.24% 때문에 PNG 3~4MB 그대로 올라감).
  function fomsTransparentShare(ctx, width, height) {
    try {
      var data = ctx.getImageData(0, 0, width, height).data;
      var count = 0;
      for (var i = 3; i < data.length; i += 4) {
        if (data[i] < 255) count++;
      }
      return count / (width * height);
    } catch (_) {
      return 1;  // 못 읽으면 투명하다고 보고 PNG 로 둔다
    }
  }

  function fomsCreateFile(blob, sourceFile, mimeType, fileName) {
    var name = fileName || sourceFile.name;
    if (typeof File === 'function') {
      return new File([blob], name, {
        type: mimeType,
        lastModified: Date.now()
      });
    }
    blob.name = name;
    blob.lastModified = Date.now();
    return blob;
  }

  function fomsDecodeImageFallback(file, registerObjectUrl) {
    return new Promise(function (resolve, reject) {
      if (!window.URL || typeof window.URL.createObjectURL !== 'function') {
        reject(new Error('object URL unsupported'));
        return;
      }
      var url = window.URL.createObjectURL(file);
      registerObjectUrl(url);
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error('image decode failed')); };
      img.src = url;
    });
  }

  function fomsCanvasToBlob(canvas, mimeType, quality) {
    return new Promise(function (resolve) {
      if (!canvas || typeof canvas.toBlob !== 'function') {
        resolve(null);
        return;
      }
      canvas.toBlob(function (blob) {
        resolve(blob || null);
      }, mimeType, quality);
    });
  }

  /**
   * 모바일 안전형 클라이언트 이미지 압축.
   * 실패·미지원·timeout·MIME 불일치 시 원본 파일로 안전 fallback.
   */
  function compressImageFile(file, options) {
    options = options || {};
    if (!fomsShouldCompressImage(file, options)) {
      return Promise.resolve(file);
    }

    var maxLongSide = options.maxLongSide || options.maxWidth || 1920;
    var quality = options.quality !== undefined ? options.quality : 0.82;
    var timeoutMs = options.timeoutMs || 10000;
    var mimeType = file.type;

    return new Promise(function (resolve) {
      var settled = false;
      var bitmap = null;
      var canvas = null;
      var objectUrl = null;
      var timer = null;

      function cleanup() {
        if (bitmap && typeof bitmap.close === 'function') {
          try { bitmap.close(); } catch (_) { }
        }
        bitmap = null;
        if (canvas) {
          try {
            canvas.width = 0;
            canvas.height = 0;
          } catch (_) { }
        }
        canvas = null;
        if (objectUrl && window.URL && typeof window.URL.revokeObjectURL === 'function') {
          try { window.URL.revokeObjectURL(objectUrl); } catch (_) { }
        }
        objectUrl = null;
      }

      function finish(result) {
        if (settled) {
          cleanup();
          return;
        }
        settled = true;
        if (timer) window.clearTimeout(timer);
        cleanup();
        resolve(result || file);
      }

      timer = window.setTimeout(function () {
        finish(file);
      }, timeoutMs);

      (async function () {
        try {
          await fomsNextFrame();
          if (settled) return;

          var source;
          if (typeof window.createImageBitmap === 'function') {
            bitmap = await window.createImageBitmap(file, { imageOrientation: 'from-image' });
            if (settled) {
              cleanup();
              return;
            }
            source = bitmap;
          } else {
            source = await fomsDecodeImageFallback(file, function (url) { objectUrl = url; });
            if (settled) {
              cleanup();
              return;
            }
          }

          var sourceWidth = source.width || source.naturalWidth || 0;
          var sourceHeight = source.height || source.naturalHeight || 0;
          if (!sourceWidth || !sourceHeight) {
            finish(file);
            return;
          }

          var scale = Math.min(maxLongSide / sourceWidth, maxLongSide / sourceHeight, 1);
          var width = Math.max(1, Math.round(sourceWidth * scale));
          var height = Math.max(1, Math.round(sourceHeight * scale));
          canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          var ctx = canvas.getContext('2d');
          if (!ctx) {
            finish(file);
            return;
          }
          // 기본값('낮음')으로 줄이면 방충망 · 블라인드처럼 결이 고운 사진에 바둑판 무늬가 생긴다(2026-12-18 판정)
          ctx.imageSmoothingEnabled = true;
          ctx.imageSmoothingQuality = 'high';
          ctx.drawImage(source, 0, 0, width, height);
          if (settled) {
            cleanup();
            return;
          }

          var outType = mimeType;
          var outName = file.name;
          var clearShare = (mimeType === 'image/png' && options.pngToJpeg) ? fomsTransparentShare(ctx, width, height) : 1;
          // 투명 바탕 그림(로고 등)은 PNG 로 둔다. 반투명이 1% 미만인 사진은 흰 바탕에 얹어 JPG 로(JPG 는 투명이 검게 나옴).
          if (clearShare < 0.01) {
            if (clearShare > 0) {
              ctx.globalCompositeOperation = 'destination-over';
              ctx.fillStyle = '#ffffff';
              ctx.fillRect(0, 0, width, height);
              ctx.globalCompositeOperation = 'source-over';
            }
            outType = 'image/jpeg';
            outName = String(file.name || 'photo').replace(/\.png$/i, '') + '.jpg';
          }
          var blob = await fomsCanvasToBlob(canvas, outType, quality);
          if (settled) {
            cleanup();
            return;
          }
          if (!blob || (blob.type && blob.type !== outType)) {
            finish(file);
            return;
          }
          var newFile = fomsCreateFile(blob, file, outType, outName);
          if (newFile.size > file.size) {
            finish(file);
            return;
          }
          finish(newFile);
        } catch (_) {
          finish(file);
        }
      })();
    });
  }

  function fomsRunLimitedQueue(items, concurrency, worker) {
    var list = Array.prototype.slice.call(items || []);
    var limit = Math.max(1, Math.min(Number(concurrency) || 1, list.length || 1));
    var results = new Array(list.length);
    var nextIndex = 0;
    var active = 0;
    var done = 0;
    var failed = false;

    return new Promise(function (resolve, reject) {
      if (list.length === 0) {
        resolve([]);
        return;
      }

      function pump() {
        if (failed) return;
        while (active < limit && nextIndex < list.length) {
          (function (index) {
            active += 1;
            Promise.resolve(worker(list[index], index))
              .then(function (result) {
                results[index] = result;
              }, function (err) {
                failed = true;
                reject(err);
              })
              .then(function () {
                if (failed) return;
                active -= 1;
                done += 1;
                if (done >= list.length) {
                  resolve(results);
                  return;
                }
                pump();
              });
          })(nextIndex);
          nextIndex += 1;
        }
      }

      pump();
    });
  }

  function fomsMakeUploadClientId(index) {
    return 'foms-upload-' + Date.now() + '-' + index + '-' + Math.random().toString(36).slice(2, 8);
  }

  async function fomsPrepareUploadFiles(files, options) {
    options = options || {};
    if (options.pngToJpeg == null) {
      options = Object.assign({}, options, { pngToJpeg: fomsIsPhotoCategory(options.category, options.asKind) });
    }
    var policy = fomsGetUploadQueuePolicy(options);
    var entries = Array.prototype.slice.call(files || []).map(function (file, index) {
      return {
        clientId: fomsMakeUploadClientId(index),
        originalFile: file,
        file: file,
        compressed: false,
        skipped: !fomsShouldCompressImage(file, options),
        error: null
      };
    });
    var completed = 0;
    await fomsRunLimitedQueue(entries, policy.compressConcurrency, async function (entry, index) {
      if (typeof options.onPrepareProgress === 'function') {
        options.onPrepareProgress({
          index: index,
          done: completed,
          total: entries.length,
          entry: entry,
          phase: 'start'
        });
      }
      try {
        var preparedFile = await compressImageFile(entry.originalFile, options);
        entry.file = preparedFile || entry.originalFile;
        entry.compressed = entry.file !== entry.originalFile;
        entry.skipped = !entry.compressed;
      } catch (err) {
        entry.file = entry.originalFile;
        entry.error = err;
      }
      completed += 1;
      if (typeof options.onPrepareProgress === 'function') {
        options.onPrepareProgress({
          index: index,
          done: completed,
          total: entries.length,
          entry: entry,
          phase: 'done'
        });
      }
      return entry;
    });
    return entries;
  }

  async function fomsRequestUploadSessions(preparedFiles, options) {
    options = options || {};
    var response = await fetch('/api/upload/session/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        files: (preparedFiles || []).map(function (entry) {
          return {
            client_id: entry.clientId,
            filename: entry.file.name,
            size: entry.file.size
          };
        }),
        folder: options.folder,
        category: options.category,
        ack_drawing_final: options.ackDrawingFinal ? 1 : 0
      })
    });
    var data = await response.json();
    var sessionMap = {};
    if (data && data.success && Array.isArray(data.sessions)) {
      data.sessions.forEach(function (session) {
        if (session && session.client_id) {
          session.success = true;
          sessionMap[session.client_id] = session;
        }
      });
    }
    return sessionMap;
  }

    async function fomsUploadOrderAttachmentsBatch(options) {
    options = options || {};
    var files = Array.prototype.slice.call(options.files || []);
    var orderId = options.orderId;
    var category = options.category || 'measurement';
    var itemIndex = options.itemIndex == null ? null : options.itemIndex;
    // AS-FRESH-01: 어느 AS 기록의 파일인지(선택). direct/fallback 두 경로에 같이 실어야
    // 업로드 경로에 따라 결합되기도 안 되기도 하는 갈림이 생기지 않는다.
    var asLogId = options.asLogId || null;
    // AS-SORT-01: 미리보기 순서. files 와 같은 길이여야 하며 0 도 유효값이다.
    var sortOrders = options.sortOrders;
    // 도면팀 최종본이 있는 주문의 '도면' 업로드는 확인 창을 거친 뒤에만 서버가 받는다
    // (DRAWING_FINAL_EXISTS 409, foms/services/files/drawing_upload_guard.py).
    var ackDrawingFinal = options.ackDrawingFinal ? 1 : 0;
    var asKind = options.asKind === 'drawing' ? 'drawing' : null; // ASKIND-01
    if (sortOrders != null && (!Array.isArray(sortOrders) || sortOrders.length !== files.length)) {
      return { ok: 0, total: files.length, results: [], preparedFiles: [], error: 'sortOrders 길이가 파일 수와 다릅니다.' };
    }
    // M10: 도면은 도면 폴더에 둔다(전달 필터가 attachments/ 를 도면으로 보지 않는다).
    var folder = options.folder || ('orders/' + orderId + '/' + (category === 'drawing' ? 'drawing' : 'attachments'));
    var total = files.length;
    var ok = 0;
    var policy = fomsGetUploadQueuePolicy(options);
    var preparedFiles = await fomsPrepareUploadFiles(files, options);
    var sessionMap = {};

    async function fallbackFormUpload(entry, uploadIndex) {
      var formData = new FormData();
      formData.append('file', entry.file);
      formData.append('category', category);
      if (itemIndex != null) formData.append('item_index', String(itemIndex));
      if (asLogId) formData.append('as_log_id', asLogId);
      if (sortOrders) formData.append('sort_order', String(sortOrders[uploadIndex]));
      if (ackDrawingFinal) formData.append('ack_drawing_final', '1');
      if (asKind) formData.append('as_kind', asKind);
      if (typeof uploadWithProgress !== 'undefined') {
        return uploadWithProgress('/api/orders/' + orderId + '/attachments', formData, {
          onProgress: function (p) {
            if (typeof options.onUploadProgress === 'function') {
              options.onUploadProgress({ done: uploadIndex + p / 100, total: total, entry: entry });
            }
          }
        });
      }
      var res = await fetch('/api/orders/' + orderId + '/attachments', { method: 'POST', body: formData });
      return res.json();
    }

    if (options.useDirectUpload) {
      try {
        sessionMap = await fomsRequestUploadSessions(preparedFiles, { folder: folder, category: category, ackDrawingFinal: ackDrawingFinal });
      } catch (_) {
        sessionMap = {};
      }
    }

    var completed = 0;
    var results = await fomsRunLimitedQueue(preparedFiles, options.useDirectUpload ? policy.uploadConcurrency : 1, async function (entry, index) {
      var result;
      if (options.useDirectUpload) {
        var session = sessionMap[entry.clientId];
        if (!session || !session.success || !session.upload_url) {
          try {
            var sessRes = await fetch('/api/upload/session', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ filename: entry.file.name, size: entry.file.size, folder: folder, category: category, ack_drawing_final: ackDrawingFinal })
            });
            session = await sessRes.json();
          } catch (_) {
            session = null;
          }
        }
        // 확인이 필요한 도면 업로드는 폼 업로드로 돌려도 같은 409 라 그대로 돌려준다.
        if (session && session.error === 'DRAWING_FINAL_EXISTS') {
          result = session;
        }

        if (session && session.upload_url) {
          try {
            var putRes = await fetch(session.upload_url, {
              method: 'PUT',
              // 서버가 서명한 Content-Type 을 먼저 쓴다(PC 크롬은 HEIC 의 file.type 이 빈 값).
              headers: { 'Content-Type': session.content_type || entry.file.type || 'application/octet-stream' },
              body: entry.file
            });
            if (putRes.ok) {
              var completeRes = await fetch('/api/orders/' + orderId + '/attachments/complete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  key: session.key,
                  filename: entry.file.name,
                  category: category,
                  item_index: itemIndex,
                  as_log_id: asLogId,
                  sort_order: sortOrders ? sortOrders[index] : null,
                  size: entry.file.size,
                  ack_drawing_final: ackDrawingFinal,
                  as_kind: asKind
                })
              });
              result = await completeRes.json();
            }
          } catch (_) {
            result = null;
          }
        }
      }

      if ((!result || !result.success) && !(result && result.error === 'DRAWING_FINAL_EXISTS')) {
        try {
          result = await fallbackFormUpload(entry, index);
        } catch (err) {
          result = (err && err.body && err.body.error) ? err.body : {
            success: false,
            message: err && err.message ? err.message : '업로드 실패'
          };
        }
      }

      completed += 1;
      if (result && result.success) ok += 1;
      if (typeof options.onFileDone === 'function') {
        options.onFileDone({ done: completed, total: total, entry: entry, result: result });
      }
      if (typeof options.onUploadProgress === 'function') {
        options.onUploadProgress({ done: completed, total: total, entry: entry, result: result });
      }
      entry.file = entry.originalFile;
      return result;
    });

    return { ok: ok, total: total, results: results, preparedFiles: preparedFiles };
  }

  window.compressImageFile = compressImageFile;
  window.fomsIsPhotoCategory = fomsIsPhotoCategory;
  window.fomsGetUploadQueuePolicy = fomsGetUploadQueuePolicy;
  window.fomsShouldCompressImage = fomsShouldCompressImage;
  window.fomsRunLimitedQueue = fomsRunLimitedQueue;
  window.fomsPrepareUploadFiles = fomsPrepareUploadFiles;
  window.fomsRequestUploadSessions = fomsRequestUploadSessions;
  window.fomsUploadOrderAttachmentsBatch = fomsUploadOrderAttachmentsBatch;

  async function fomsEnsureAsUploadAnchor(orderId) {
    var response = await fetch('/api/orders/' + orderId + '/as/upload-anchor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: '{}'
    });
    var data = await response.json();
    if (!data || !data.success || !data.as_log_id) {
      throw new Error((data && (data.message || data.error)) || 'AS 첨부 위치를 만들지 못했습니다.');
    }
    var nextSort = Number(data.next_sort_order);
    if (!Number.isFinite(nextSort) || nextSort < 0) nextSort = 0;
    return { asLogId: data.as_log_id, nextSort: nextSort };
  }
  window.fomsEnsureAsUploadAnchor = fomsEnsureAsUploadAnchor;
})();
