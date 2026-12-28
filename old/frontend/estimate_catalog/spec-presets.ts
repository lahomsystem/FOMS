/** 현장 스펙 프리셋(색상 · 손잡이 · 기타) 더하기와 지우기. */
import { html, setHtml, type Html } from '../shell/html';
import { postJson, SERVER_ERROR } from './send';
import { showToast } from './toast';

const PRESETS_URL = '/api/wdcalculator/spec-field-presets';

interface Preset {
  id: number | string;
  name: string;
}

type Presets = Record<string, Preset[] | undefined>;

interface PresetAnswer {
  success: boolean;
  message?: string;
  spec_field_presets?: Presets;
}

function readPresets(): Presets {
  try {
    return JSON.parse(document.getElementById('initial-spec-presets')?.textContent || '{}') || {};
  } catch (error) {
    console.error('프리셋 자료를 읽지 못했습니다', error);
    return {};
  }
}

function drawChip({ id, name }: Preset): Html {
  return html`<span class="badge bg-light text-dark border d-inline-flex align-items-center gap-1 spec-preset-chip" data-preset-id="${id}"><span class="spec-preset-chip-name">${name}</span><button type="button" class="btn-close btn-close-sm spec-preset-del-btn" aria-label="삭제" title="삭제"></button></span>`;
}

function drawChips(group: HTMLElement, presets: Preset[] | undefined): void {
  setHtml(group.querySelector('.spec-preset-chips')!, presets?.length
    ? html`${presets.map(drawChip)}`
    : html`<span class="text-muted small">등록된 값이 없습니다. 입력 후 추가하세요.</span>`);
}

async function addPreset(group: HTMLElement): Promise<void> {
  const field = group.dataset.specField!;
  const input = group.querySelector<HTMLInputElement>('.spec-preset-input')!;
  const button = group.querySelector<HTMLButtonElement>('.spec-preset-add-btn')!;
  const name = input.value.trim();
  if (!name) {
    showToast('값을 입력해주세요.', false);
    return;
  }
  button.disabled = true;
  try {
    const answer: PresetAnswer | null = await (await postJson(PRESETS_URL, { field, name })).json();
    if (answer?.success) {
      drawChips(group, answer.spec_field_presets?.[field]);
      input.value = '';
      input.focus();
      showToast('프리셋이 추가되었습니다.');
    } else {
      showToast(answer?.message || '추가에 실패했습니다.', false);
    }
  } catch (error) {
    console.error('프리셋을 더하지 못했습니다', error);
    showToast(`${SERVER_ERROR}.`, false);
  } finally {
    button.disabled = false;
  }
}

async function deletePreset(group: HTMLElement, chip: HTMLElement): Promise<void> {
  const { presetId } = chip.dataset;
  if (!presetId) return;
  const name = chip.querySelector('.spec-preset-chip-name')!.textContent;
  if (!confirm(`"${name}" 프리셋을 삭제하시겠습니까?`)) return;
  chip.classList.add('is-deleting');
  try {
    const url = `${PRESETS_URL}/${encodeURIComponent(group.dataset.specField!)}/${encodeURIComponent(presetId)}`;
    const answer: PresetAnswer | null = await (await fetch(url, { method: 'DELETE' })).json();
    if (answer?.success) {
      chip.remove();
      if (!group.querySelector('.spec-preset-chip')) drawChips(group, []);
      showToast('프리셋이 삭제되었습니다.');
      return;
    }
    showToast(answer?.message || '삭제에 실패했습니다.', false);
  } catch (error) {
    console.error('프리셋을 지우지 못했습니다', error);
    showToast(`${SERVER_ERROR}.`, false);
  }
  chip.classList.remove('is-deleting');
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const group = target.closest<HTMLElement>('.spec-preset-group');
  if (!group) return;
  const chip = target.closest('.spec-preset-del-btn')?.closest<HTMLElement>('.spec-preset-chip');
  if (target.closest('.spec-preset-add-btn')) void addPreset(group);
  else if (chip) void deletePreset(group, chip);
}

function onKeydown(event: KeyboardEvent): void {
  const target = event.target as Element;
  if (event.key !== 'Enter' || !target.closest('.spec-preset-input')) return;
  event.preventDefault();
  void addPreset(target.closest<HTMLElement>('.spec-preset-group')!);
}

export function startSpecPresets(): void {
  const root = document.getElementById('specPresetGroups')!;
  const presets = readPresets();
  root.querySelectorAll<HTMLElement>('.spec-preset-group').forEach((group) => {
    drawChips(group, presets[group.dataset.specField!]);
  });
  root.addEventListener('click', onClick);
  root.addEventListener('keydown', onKeydown);
}
