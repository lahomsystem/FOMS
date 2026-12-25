/** 프리랜서 수수료 설정 화면의 시작 파일. 목록은 회계와 관리자가 보고, 고치는 칸은 서버가 관리자에게만 그려 준다. */

import { startScreen } from '../shell/start';
import { find, need } from './lib/dom';
import { PersonForm } from './settings/person-form';
import { readRates } from './settings/rates';
import { type Freelancer, loadSettings, saveSettings, type Settings } from './settings/server';
import { drawHistory, drawList } from './settings/tables';

const SAVING = '저장하는 중…';

class SettingsScreen {
  private readonly url: string;
  private readonly person: PersonForm | null;
  private readonly rateForm: HTMLFormElement | null;
  private settings: Settings = { version: 0, freelancers: [], candidates: [], tax_types: [] };
  private selected: number | null = null;

  constructor(private readonly root: HTMLElement) {
    this.url = root.dataset.apiUrl ?? '';
    this.person = root.dataset.canEdit === '1' ? new PersonForm(root) : null;
    this.rateForm = find<HTMLFormElement>(root, '[data-sf-rate-form]');
  }

  start(): void {
    this.person?.form.addEventListener('submit', (event) => { event.preventDefault(); void this.savePerson(); });
    this.rateForm?.addEventListener('submit', (event) => { event.preventDefault(); void this.saveRate(); });
    find(this.root, '[data-sf-cancel]')?.addEventListener('click', () => this.person?.startNew(this.settings));
    void this.reload(true);
  }

  private say(text: string, isError = false): void {
    const box = need(this.root, '[data-sf-status]');
    box.textContent = text;
    box.classList.toggle('is-error', isError);
  }

  private personOf(userId: number | null): Freelancer | undefined {
    return this.settings.freelancers.find((one) => one.user_id === userId);
  }

  private draw(): void {
    const { freelancers } = this.settings;
    need(this.root, '[data-sf-empty]').hidden = freelancers.length > 0;
    drawList(need(this.root, '[data-sf-list]'), freelancers, this.selected, {
      onPick: (userId) => this.select(userId),
      onEdit: this.person ? (userId) => this.edit(userId) : undefined,
    });
    const chosen = this.personOf(this.selected);
    need(this.root, '[data-sf-detail]').hidden = !chosen;
    if (!chosen) return;
    need(this.root, '[data-sf-detail-name]').textContent = chosen.match_name;
    drawHistory(need(this.root, '[data-sf-history]'), chosen.rates);
  }

  private take(settings: Settings): void {
    this.settings = settings;
    if (!this.personOf(this.selected)) this.selected = null;
    this.draw();
  }

  private select(userId: number): void {
    this.selected = userId;
    this.draw();
  }

  private edit(userId: number): void {
    const chosen = this.personOf(userId);
    if (!chosen || !this.person) return;
    this.person.startEdit(chosen, this.settings);
    this.select(userId);
    this.person.form.scrollIntoView({ block: 'nearest' });
  }

  /** 목록을 다시 받는다. 다른 사람이 먼저 저장해서 다시 받을 때는 적던 칸을 그대로 둔다. */
  private async reload(isFirst: boolean): Promise<void> {
    const answer = await loadSettings(this.url);
    if (!answer.ok) {
      this.say(answer.message, true);
      return;
    }
    this.take(answer.settings);
    if (isFirst) this.person?.startNew(this.settings);
  }

  /** 저장하고 받은 목록을 돌려준다. 저장하지 못했으면 까닭을 보이고 null 을 돌려준다. */
  private async save(url: string, payload: object): Promise<Settings | null> {
    this.say(SAVING);
    const answer = await saveSettings(url, payload);
    if (answer.ok) return answer.settings;
    this.say(answer.message, true);
    if (answer.stale) void this.reload(false);
    return null;
  }

  private async savePerson(): Promise<void> {
    const profile = this.person?.read(this.settings.version) ?? '';
    if (typeof profile === 'string') {
      this.say(profile, true);
      return;
    }
    const saved = await this.save(this.url, profile);
    if (!saved) return;
    this.selected = profile.user_id;
    this.take(saved);
    this.person?.startNew(this.settings);
    this.say('저장했어요.');
  }

  private async saveRate(): Promise<void> {
    const form = this.rateForm;
    if (!form || this.selected === null) return;
    const month = need<HTMLInputElement>(form, '[name="effective_month"]').value;
    const rates = month ? readRates(form) : '적용 달을 골라 주세요.';
    if (typeof rates === 'string') {
      this.say(rates, true);
      return;
    }
    const saved = await this.save(`${this.url}/${this.selected}/rates`, {
      ...rates, effective_month: month, version: this.settings.version,
    });
    if (!saved) return;
    form.reset();
    this.take(saved);
    this.say(`요율을 바꿨어요. ${month}부터 적용돼요.`);
  }
}

// 옛 스크립트는 window 에 이름을 남기지 않아 둘째 칸이 비었다. 화면 뿌리 안에만 귀를 달아 화면이 바뀌면 함께 사라지므로 새로 읽지 않아도 된다.
startScreen('[data-sf-root]', '', (root) => new SettingsScreen(root).start());
