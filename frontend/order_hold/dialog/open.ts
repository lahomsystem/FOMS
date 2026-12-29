/** 보류하기 · 더 기다리기 · 보류 풀기 창을 띄우고 저장한다. */
import { isPartner, readHold, saveHold, type Saving } from '../lib/server';
import { toast } from '../lib/toast';
import type { OrderHold } from '../lib/types';
import { putDraft, takeDraft } from './draft';
import { openFrame, type Frame } from './frame';
import { freeSheet } from './free';
import { holdSheet } from './hold';
import { moreSheet } from './more';
import type { Sheet } from './sheet';

export interface Asker {
  /** 창을 닫은 뒤 초점을 되돌릴 단추. */
  returnTo: () => HTMLElement | null;
  /** 저장했다. `before` 는 창이 보고 저장한 주문 번호 매김(version)이고, `words` 는 직원에게 알릴 글이다. */
  onSaved: (order: OrderHold, words: string, before: number) => void;
  /** 저장하지 않고 닫았거나 열지 못했다. */
  onClosed?: () => void;
}

const SHEETS: Record<Saving, Sheet> = { hold: holdSheet, more: moreSheet, free: freeSheet };

let isLoading = false;

/** 창을 띄우지 못하는 까닭. 띄울 수 있으면 빈 글이다. */
function whyNot(saving: Saving, order: OrderHold): string {
  if (saving === 'hold') return order.can_hold ? '' : order.stage ? '주문을 보류할 권한이 없습니다.' : '완료한 주문은 보류할 수 없습니다.';
  if (order.can_change) return '';
  return isPartner() ? '본사에서 확인하는 보류입니다. 본사에 말씀해 주세요.' : '보류를 바꿀 권한이 없습니다.';
}

class Dialog {
  private readonly frame: Frame;

  constructor(private saving: Saving, private order: OrderHold, private readonly asker: Asker) {
    this.frame = openFrame(asker.returnTo, () => asker.onClosed?.());
  }

  /** 그사이 다른 사람이 보류했거나 풀었으면 그 주문에 맞는 창으로 바꾸고, 열 수 없으면 까닭을 알리고 닫는다. */
  start(order: OrderHold, notice = ''): void {
    if (this.saving !== 'hold' && !order.hold) {
      this.frame.finish();
      this.asker.onSaved(order, '다른 사람이 이미 보류를 풀었습니다.', order.version);
      return;
    }
    const isTaken = this.saving === 'hold' && !!order.hold;
    const saving = isTaken ? 'free' : this.saving;
    const refusal = whyNot(saving, order);
    if (refusal) {
      this.frame.finish();
      toast(isTaken ? '다른 사람이 이미 보류했습니다.' : refusal);
      this.asker.returnTo()?.focus({ preventScroll: true });
      this.asker.onClosed?.();
      return;
    }
    const draft = saving === this.saving && notice ? takeDraft(this.frame.box) : new Map<string, string | boolean>();
    this.order = order;
    this.show(saving, draft);
    const text = isTaken ? '다른 사람이 먼저 보류했습니다.' : notice;
    if (text) this.frame.tell(text);
  }

  private show(saving: Saving, draft: ReadonlyMap<string, string | boolean> = new Map()): void {
    this.saving = saving;
    const sheet = SHEETS[saving];
    const { box } = this.frame;
    const check = (): void => sheet.check(box, this.order);
    this.frame.show({
      title: sheet.title(), about: sheet.about(this.order), body: sheet.body(this.order), foot: sheet.foot(),
      onInput: (target) => (sheet.onInput ? sheet.onInput(box, this.order, target) : check()),
      onPress: (name) => (name === 'more' ? this.show('more') : void this.save()),
    });
    putDraft(box, draft);
    check();
  }

  private async save(): Promise<void> {
    const { version, order_id: orderId } = this.order;
    const { body, words } = SHEETS[this.saving].read(this.frame.box, this.order);
    this.frame.lock(true);
    const answer = await saveHold(this.saving, orderId, { version, ...body });
    if (answer.ok) {
      this.frame.finish();
      this.asker.onSaved(answer.order, words, version);
    } else if (answer.latest) this.start(answer.latest, answer.message);
    else {
      this.frame.lock(false);
      this.frame.tell(answer.message);
    }
  }
}

/** 최신 값을 받아 창을 띄운다. 받는 동안 또 눌러도 한 번만 띄운다. */
export async function openHold(saving: 'hold' | 'free', orderId: number, asker: Asker): Promise<void> {
  if (isLoading) return;
  isLoading = true;
  const answer = await readHold(orderId);
  isLoading = false;
  if (answer.ok) {
    new Dialog(saving, answer.order, asker).start(answer.order);
    return;
  }
  toast(answer.message);
  asker.onClosed?.();
}
