/** 주문 상세 화면. 고칠 수 있는 칸과 단추는 서버가 그린 것만 있으므로, 있는 것만 묶는다. */
import { bindOptions } from '../items/options';
import { bindRail } from '../items/rail';
import { bindFields } from '../order_entry/fields';
import { bindPhotos } from '../upload/photos';
import { bindChannelPush } from './channel-push';
import { bindDelete } from './delete';
import { bindApprove, bindJsonForm, bindMoreFiles, bindPostForm } from './forms';
import { bindReceivePick } from './receive-pick';
import { bindAttachmentLinks, bindInfoSave, bindItemsSave } from './save';
import { bindTabs } from './tabs';

function each<T extends HTMLElement>(selector: string, bind: (element: T) => void): void {
  document.querySelectorAll<T>(selector).forEach(bind);
}

bindOptions(); // 옵션이 저장과 승인을 먼저 가로채야 빠뜨린 옵션을 묻는다
each('[data-pp-approve-url]', bindApprove);
each('form[data-pp-json-url]', bindJsonForm);
each('form[data-pp-post-url]', bindPostForm);
each('#ppMoreFiles', bindMoreFiles);
bindPhotos();
bindFields();
bindRail();
bindTabs();
bindAttachmentLinks();
each('[data-pp-info]', bindInfoSave);
each('[data-pp-items-url]', bindItemsSave);
bindChannelPush();
bindReceivePick();
each('[data-pp-delete]', bindDelete);
