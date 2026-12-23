/**
 * 화면에서 만든 그림을 PNG 파일로 저장한다 — 출고 · 실측 · 지방 상차 [이미지 저장] 공용.
 *
 * - 안드로이드 크롬은 긴 data: 주소(약 2MB 넘음)를 내려받지 못해 blob 주소로 받는다.
 * - 아이폰 · 아이패드는 앱 안 화면에서 blob 내려받기가 안 되는 일이 있어(WebKit 216918) data: 주소를 쓴다.
 * - 공장 태블릿 기존 앱(0.4.3 미만)은 https 주소만 받는다 — 서버에 10분 맡기고 그 주소로 받는다(설계서 2026-12-23).
 *
 * 전역: window.FomsSaveImage = { fromCanvas(canvas, 이름), fromBlob(blob, 이름), inTabletApp() }
 */
(function () {
  'use strict';
  if (window.FomsSaveImage) return;

  var BLOB_SAVE_SINCE = [0, 4, 3];

  function inTabletApp() {
    return !!window.FomsTabletApp;
  }

  function needsServer() {
    if (!inTabletApp()) return false;
    var have = String(window.FomsTabletApp.app || '').split('.').map(function (n) { return parseInt(n, 10) || 0; });
    for (var i = 0; i < BLOB_SAVE_SINCE.length; i += 1) {
      if ((have[i] || 0) !== BLOB_SAVE_SINCE[i]) return (have[i] || 0) < BLOB_SAVE_SINCE[i];
    }
    return false;
  }

  function clickLink(url, filename) {
    var link = document.createElement('a');
    link.download = filename;
    link.href = url;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  async function handOff(blob, filename) {
    var data = null;
    try {
      var res = await fetch('/api/files/image-handoff?name=' + encodeURIComponent(filename), {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'image/png' },
        body: blob
      });
      data = await res.json();
    } catch (err) {
      console.error('이미지 맡기기 실패:', err);
    }
    if (!data || !data.success) {
      throw new Error((data && data.error) || '서버에 연결하지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    }
    return data.data.url;
  }

  async function fromBlob(blob, filename) {
    if (needsServer()) {
      clickLink(await handOff(blob, filename), filename);
      return;
    }
    var url = URL.createObjectURL(blob);
    clickLink(url, filename);
    // 내려받기는 뒤에서 파일을 읽는다 — 바로 지우면 저장이 깨진다.
    setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
  }

  async function fromCanvas(canvas, filename) {
    var isIos = /iPhone|iPad|iPod/i.test(navigator.userAgent || '') ||
      (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    if (isIos) {
      clickLink(canvas.toDataURL('image/png'), filename);
      return;
    }
    var blob = await new Promise(function (resolve) { canvas.toBlob(resolve, 'image/png'); });
    if (!blob) throw new Error('기기 메모리가 부족해 이미지를 만들지 못했습니다.');
    await fromBlob(blob, filename);
  }

  window.FomsSaveImage = { fromCanvas: fromCanvas, fromBlob: fromBlob, inTabletApp: inTabletApp };
})();
