/**
 * AS 사진 칸 공용 준비 — 갤러리도 열리게(카메라 강제 없음).
 * 안드로이드는 사진 밖 형식 하나를 섞어 기기 갤러리 앱(삼성 갤러리 앨범 포함)을 연다.
 * 시공 화면(dashboard.js · foms-as-done.js · foms-remake-report.js)과 폰 AS 탭(as-installer-verdict.js)이 함께 쓴다.
 */
(function () {
  'use strict';
  window.fomsPrepAsPhotoInput = function (fileInput) {
    if (!fileInput) return;
    fileInput.value = '';
    fileInput.removeAttribute('capture');
    fileInput.setAttribute('accept', /Android/i.test(navigator.userAgent || '') ? 'image/*,video/*,application/x-foms-gallery' : 'image/*,video/*');
  };
})();
