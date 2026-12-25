/** PC 의 [고치기]. 첫 화면과 작업 시트가 함께 쓴다. */

import { startEdit } from '../home/edit';
import { startOnce } from '../lib/start';

const root = document.querySelector<HTMLElement>('[data-foms-prod-home], [data-foms-prod-sheet-page]');
startOnce(root, 'edit', '__FOMS_PROD_EDIT', () => startEdit(root as HTMLElement));
