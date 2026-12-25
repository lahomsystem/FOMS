import { startFrame } from './frame';

const root = document.querySelector<HTMLElement>('[data-ds-shell]');
if (root) startFrame(root);
