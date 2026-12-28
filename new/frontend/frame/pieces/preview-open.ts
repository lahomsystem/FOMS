/** 붙임 파일 미리 보기. 화면이 바뀔 때마다 새로 온 사진 묶음을 찾아 묶고, 다른 화면이 부를 이름을 내놓는다. */
import { ask, offer } from '../../shell/hub';
import { whenRead } from '../head/ready';
import { mountGalleries, openErpAttachmentPreview } from './preview-gallery';
import { openErpAttachmentPreviewModal } from './preview-window';

const BOUND = '__FOMS_ERP_ATTACHMENT_PREVIEW_OPEN_BOUND';
const forOldScripts = { forOldScripts: true };

const mountWholePage = (): void => mountGalleries(document);

// 옛 스크립트가 이미 듣고 있으면 그것이 하게 둔다.
if (ask(BOUND) !== '1') {
  offer(BOUND, '1', forOldScripts);
  whenRead(mountWholePage);
  document.body.addEventListener('htmx:afterSwap', mountWholePage);
  document.addEventListener('foms:main-content-swapped', mountWholePage);
  offer('fomsOpenErpAttachmentPreview', openErpAttachmentPreview, forOldScripts);
  offer('fomsOpenErpAttachmentPreviewModal', openErpAttachmentPreviewModal, forOldScripts);
  offer('fomsMountErpAttachmentPreviewGalleries', mountGalleries, forOldScripts);
}
