/** 도면을 고쳐 달라고 부탁하고 담당을 정한다. */
import { offer } from '../../shell/hub';
import { showErpToast } from './core';
import { getDrawingCurrentFiles, getDrawingTargetNumber, renderRevisionTargetSelector } from './drawing-targets';

const USE_DIRECT_UPLOAD = (function () {
  if (typeof window.USE_DIRECT_UPLOAD !== 'undefined') return window.USE_DIRECT_UPLOAD;
  const el = document.getElementById('erp-dashboard-config');
  const raw = el && el.getAttribute('data-use-direct-upload');
  return raw === 'true' ? true : (raw === 'false' ? false : true);
})();

export let __currentRevisionOrderId = null;

function openRevisionRequestModal(orderId) {
__currentRevisionOrderId = orderId;
document.getElementById('drawing-revision-note').value = '';
const revisionTargetSelect = document.getElementById('drawing-revision-target-key');
if (revisionTargetSelect) revisionTargetSelect.value = '';
const revisionFilesInput = document.getElementById('drawing-revision-files');
if (revisionFilesInput) revisionFilesInput.value = '';
renderRevisionTargetSelector(orderId);
const modal = new bootstrap.Modal(document.getElementById('erpDrawingRevisionModal'));
modal.show();
}

async function uploadRevisionGatewayFiles(orderId, files) {
  const fileArray = Array.from(files);
  const fallbackFormData = async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`/api/orders/${orderId}/drawing-gateway-upload`, { method: 'POST', body: formData });
    const data = await res.json();
    if (!data.success || !data.file) throw new Error(file.name + ' 업로드 실패: ' + (data.message || '알 수 없는 오류'));
    return data.file;
  };

  let preparedFiles = typeof window.fomsPrepareUploadFiles === 'function'
    ? await window.fomsPrepareUploadFiles(fileArray)
    : fileArray.map((file, index) => ({ clientId: String(index), originalFile: file, file: file }));
  let sessionMap = {};
  if (window.USE_DIRECT_UPLOAD) {
      try {
          const folder = `orders/${orderId}/drawing_gateway/revisions`;
          const bRes = await fetch('/api/upload/session/batch', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                  files: preparedFiles.map(entry => ({ client_id: entry.clientId, filename: entry.file.name, size: entry.file.size })),
                  folder: folder,
                  category: 'drawing'
              })
          });
          const bData = await bRes.json();
          if (bData.success && bData.sessions) {
              for (let s of bData.sessions) s.success = true;
              for (let s of bData.sessions) {
                if (s.client_id) sessionMap[s.client_id] = s;
              }
          }
      } catch (e) { }
  }

  const uploadOne = async (entry) => {
    let file = entry.file;
    if (window.USE_DIRECT_UPLOAD) {
      const folder = `orders/${orderId}/drawing_gateway/revisions`;
      let sess = sessionMap[entry.clientId];
      if (!sess || !sess.success || !sess.upload_url) {
        const sessRes = await fetch('/api/upload/session', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ filename: file.name, size: file.size, folder: folder })
        });
        sess = await sessRes.json();
      }
      if (!sess || !sess.upload_url) return fallbackFormData(file);

      try {
        const putRes = await fetch(sess.upload_url, {
          method: 'PUT',
          headers: { 'Content-Type': file.type || 'application/octet-stream' },
          body: file
        });
        if (!putRes.ok) return fallbackFormData(file);
      } catch (_) {
        return fallbackFormData(file);
      }
      const completeRes = await fetch(`/api/orders/${orderId}/drawing-gateway/complete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key: sess.key, filename: file.name })
      });
      const data = await completeRes.json();
      if (!data.success || !data.file) throw new Error(file.name + ' 완료 실패: ' + (data.message || '알 수 없는 오류'));
      return data.file;
    }
    return fallbackFormData(file);
  };

  try {
    const uploadedFiles = [];
    const policy = typeof window.fomsGetUploadQueuePolicy === 'function'
      ? window.fomsGetUploadQueuePolicy()
      : { uploadConcurrency: 3 };
    const results = typeof window.fomsRunLimitedQueue === 'function'
      ? await window.fomsRunLimitedQueue(preparedFiles, policy.uploadConcurrency, uploadOne)
      : [];
    uploadedFiles.push(...results);
    return uploadedFiles;
  } catch (err) {
    throw err;
  }
}

// 서버 drawing_revision_files.MAX_REVISION_FILES 와 같은 값 — 올리기 전에 막아 고아 파일을 만들지 않는다.
const MAX_REVISION_FILES = 20;

async function submitDrawingRevision() {
if (!__currentRevisionOrderId) return;
const note = document.getElementById('drawing-revision-note').value.trim();
const targetSelect = document.getElementById('drawing-revision-target-key');
const targetKey = targetSelect ? String(targetSelect.value || '').trim() : '';
const filesInput = document.getElementById('drawing-revision-files');
const files = filesInput ? Array.from(filesInput.files || []) : [];
const currentFiles = getDrawingCurrentFiles(__currentRevisionOrderId);
if (!note) {
showErpToast('수정 요청 사항(메모)을 입력해주세요.', 'info');
return;
}
if (currentFiles.length > 1 && !targetKey) {
showErpToast('수정할 도면 번호를 선택해주세요.', 'info');
return;
}
if (files.length > MAX_REVISION_FILES) {
showErpToast(`참고 사진은 ${MAX_REVISION_FILES}개까지 올릴 수 있습니다. 사진을 줄여 주세요.`, 'info');
return;
}

if (!confirm('수정 요청을 보내시겠습니까? (도면팀에게 알림이 전송됩니다)')) return;

try {
let uploadedFiles = [];
if (files.length > 0) {
uploadedFiles = await uploadRevisionGatewayFiles(__currentRevisionOrderId, files);
}

const res = await fetch(`/api/orders/${__currentRevisionOrderId}/request-revision`, {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({
note: note,
files: uploadedFiles,
target_drawing_key: targetKey || null,
target_drawing_number: getDrawingTargetNumber(__currentRevisionOrderId, targetKey),
})
});
const data = await res.json();
if (data.success) {
showErpToast(data.message || '수정 요청이 전송되었습니다.', 'success');
window.location.reload();
} else {
showErpToast('요청 실패: ' + data.message, 'error');
}
} catch (e) {
console.error(e);
showErpToast('오류가 발생했습니다.', 'error');
}
}

let __currentAssignOrderId = null;
let __drawingUsersCache = null;

// P0-21: User.name/team(자기수정 가능) 을 innerHTML 대신 DOM node + textContent 로
// 렌더(cross-user stored XSS 차단). checkbox value 는 정수 id 만 허용.
function renderErpDraftsmanCheckboxList(listEl, users, checkboxName, checkedIds) {
  listEl.replaceChildren();
  (users || []).forEach(u => {
    const uid = Number(u && u.id);
    if (!Number.isInteger(uid)) return;
    const label = document.createElement('label');
    label.className = 'list-group-item d-flex gap-2';
    const input = document.createElement('input');
    input.className = 'form-check-input flex-shrink-0';
    input.type = 'checkbox';
    input.value = String(uid);
    input.name = checkboxName;
    if (checkedIds && checkedIds.includes(u.id)) input.checked = true;
    const span = document.createElement('span');
    const strong = document.createElement('strong');
    strong.textContent = (u && u.name) || '';
    const small = document.createElement('small');
    small.className = 'text-muted ms-1';
    small.textContent = '(' + ((u && u.team) || '') + ')';
    span.append(strong, document.createTextNode(' '), small);
    label.append(input, span);
    listEl.appendChild(label);
  });
}

async function openDraftsmanAssignModal(orderId) {
__currentAssignOrderId = orderId;
const modalEl = document.getElementById('erpDraftsmanAssignModal');
const listEl = document.getElementById('erp-draftsman-list');
const modal = bootstrap.Modal.getOrCreateInstance(modalEl);

modal.show();

if (!__drawingUsersCache) {
try {
const res = await fetch('/erp/api/users?team=DRAWING');
const data = await res.json();
if (data.success) {
__drawingUsersCache = data.users;
}
} catch (e) {
console.error(e);
listEl.innerHTML = '<div class="text-danger">사용자 목록 로드 실패</div>';
return;
}
}

let currentAssigneeIds = [];
try {
const infoRes = await fetch(`/api/orders/${orderId}/structured`);
if (infoRes.ok) {
const infoData = await infoRes.json();
if (infoData.success && infoData.structured_data) {
const assignments = infoData.structured_data.assignments || {};
currentAssigneeIds = assignments.drawing_assignee_user_ids || [];
}
}
} catch (e) {
console.error('Failed to fetch current assignees:', e);
}

const users = __drawingUsersCache || [];
if (users.length === 0) {
listEl.innerHTML = '<div class="text-muted text-center">도면팀 사용자가 없습니다.</div>';
} else {
renderErpDraftsmanCheckboxList(listEl, users, 'draftsman_user', currentAssigneeIds);
}
}

async function saveDraftsmanAssignment() {
if (!__currentAssignOrderId) return;

const checkboxes = document.querySelectorAll('input[name="draftsman_user"]:checked');
const userIds = Array.from(checkboxes).map(cb => parseInt(cb.value));

if (userIds.length === 0) {
alert('최소 한 명 이상의 담당자를 선택해주세요.');
return;
}

try {
const res = await fetch(`/api/orders/${__currentAssignOrderId}/assign-draftsman`, {
method: 'POST',
headers: { 'Content-Type': 'application/json' },
body: JSON.stringify({ user_ids: userIds })
});
const data = await res.json();

if (data.success) {
alert(data.message);
bootstrap.Modal.getInstance(document.getElementById('erpDraftsmanAssignModal')).hide();
window.loadOrderDetail(__currentAssignOrderId);
} else {
alert('오류: ' + data.message);
}
} catch (e) {
console.error(e);
alert('저장 중 오류가 발생했습니다.');
}
}

export function startDashboardDrawing(): void {
  offer('USE_DIRECT_UPLOAD', USE_DIRECT_UPLOAD, { forOldScripts: true });
  offer('openRevisionRequestModal', openRevisionRequestModal, { forOldScripts: true });
  offer('submitDrawingRevision', submitDrawingRevision, { forOldScripts: true });
  offer('openDraftsmanAssignModal', openDraftsmanAssignModal, { forOldScripts: true });
  offer('saveDraftsmanAssignment', saveDraftsmanAssignment, { forOldScripts: true });
}
