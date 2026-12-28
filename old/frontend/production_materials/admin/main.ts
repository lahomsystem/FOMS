/** 생산 자재 목록 관리 화면의 시작 파일. */
import { startScreen } from '../../shell/start';
import { byId } from '../lib/dom';
import { label, toast } from './api';
import { optionList } from './cells';
import { Desk } from './desk';

const input = (id: string): HTMLInputElement => byId<HTMLInputElement>(id);

function clearForm(): void {
  input('fpmNfName').value = '';
  input('fpmNfModels').value = '';
  input('fpmNfPin').checked = false;
}

function addMaterial(desk: Desk): void {
  const name = input('fpmNfName').value.trim();
  if (!name) {
    toast('자재 이름을 적어 주세요');
    return;
  }
  if (desk.state.items.some((p) => p.name === name)) {
    toast('같은 이름이 이미 있어요');
    return;
  }
  const models = input('fpmNfModels').value.split(',').map((s) => s.trim()).filter(Boolean);
  const entry = { name, category: input('fpmNfCat').value, unit: input('fpmNfUnit').value, models, pinned: input('fpmNfPin').checked };
  void desk.add(entry, clearForm);
}

function bindNewForm(desk: Desk): void {
  const add = document.getElementById('fpmNfAdd');
  if (!add) return; // 보기만 하는 사람에게는 새 자재 폼이 없다.
  const { cats, units } = desk.state;
  // 고를 목록이 비어 첫 값이 없어도 optionList 는 빈 줄 하나를 만든다.
  byId('fpmNfCat').append(...optionList(cats, cats[0] as string, label));
  byId('fpmNfUnit').append(...optionList(units, units[0] as string));
  add.addEventListener('click', () => addMaterial(desk));
}

function start(root: HTMLElement): void {
  root.setAttribute('data-fpm-bound', '1'); // 옛 스크립트가 같은 화면에 또 실려도 단추를 두 번 묶지 않게 한다.
  const desk = new Desk(root);
  bindNewForm(desk);
  void desk.load(true);
}

startScreen('[data-fpm-admin]', 'FomsMatAdminApi', start);
