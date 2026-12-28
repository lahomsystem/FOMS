/** 넣어 둔 저장을 누른 차례대로 하나씩 살펴 보내거나, 알리거나, 남긴다. */

import { device } from './device';
import { tellNotSaved, type Notice, type Notices } from './not-saved';
import { isExpired, joinOldDrafts, type QueuedWrite } from './old-drafts';
import { sendInOrder, type Answer } from './send-kept';

const OLD_AUTOSAVE = '/api/orders/erp/draft/autosave';

/** 보내기 한 바퀴. */
class Round {
  failed = false;
  /** 보내지 못하고 남은 수. */
  left = 0;
  /** 이번에 저장한 수. 서버가 이미 갖고 있던 것은 세지 않는다. */
  sent = 0;
  readonly notices: Notices = new Map();
  private readonly subject = device.subject();

  constructor(private readonly only: string | undefined, private readonly deadline: number, private readonly onSent: () => void) {}

  async handle(saved: QueuedWrite): Promise<void> {
    if (!saved.subject && !saved.older) return this.dropNameless(saved);
    if (saved.subject && saved.subject !== this.subject) {
      if (isExpired(saved)) await device.remove(saved.id);
      return;
    }
    if (this.only && saved.key !== this.only) return;
    // 화면이 열려 있어 스스로 저장할 것은 건드리지 않는다.
    const expired = isExpired(saved);
    if (await device.isHeld(saved.key)) return;
    if (expired) this.notices.set(saved.id, 'old');
    else if (!saved.state) await this.sendIfStillThere(saved);
    else if (!saved.told) this.notices.set(saved.id, saved.state);
  }

  /** 누가 적었는지 모르는 것은 보내지 않는다. 옛 자동 저장은 알릴 것도 없이 지운다. */
  private async dropNameless(saved: QueuedWrite): Promise<void> {
    if (String(saved.url).includes(OLD_AUTOSAVE)) await device.remove(saved.id);
    else this.notices.set(saved.id, 'unknown');
  }

  /** 한 번 멈추면 뒤의 것은 보내지 않는다. 차례가 바뀌면 옛 내용이 새 내용을 덮는다. */
  private async sendIfStillThere(saved: QueuedWrite): Promise<void> {
    if (!await device.run('readonly', (store) => store.get(saved.id))) return;
    if (this.failed || Date.now() >= this.deadline) {
      this.left += 1;
      return;
    }
    await this.settle(saved, await sendInOrder(saved, this.deadline));
  }

  private async settle(saved: QueuedWrite, answer: Answer): Promise<void> {
    if (answer.kind === 'stop') {
      this.failed = true;
      this.left += 1;
      return;
    }
    const ids = [saved.id, ...saved.older ?? []];
    if (answer.kind === 'sent') {
      if (!answer.unchanged) this.onSent();
      await Promise.all(ids.map((id) => device.remove(id)));
      return;
    }
    const state = answer.kind === 'conflict' && saved.key ? 'conflict' : 'refused';
    const notice: Notice = saved.subject ? state : 'unknown';
    ids.forEach((id) => this.notices.set(id, notice));
    await Promise.all(ids.map((id) => device.mark(id, { state, told: false })));
  }
}

export interface Drained {
  failed: boolean;
  left: number;
}

/** `only` 를 주면 그 key 만 보내고 알림은 띄우지 않는다. 하나 저장할 때마다 `onSent` 를 부른다. */
export async function drain(only: string | undefined, deadline: number, onSent: () => void): Promise<Drained> {
  const round = new Round(only, deadline, onSent);
  for (const saved of joinOldDrafts(await device.all())) await round.handle(saved);
  if (!only) await tellNotSaved(round.notices);
  return round;
}
