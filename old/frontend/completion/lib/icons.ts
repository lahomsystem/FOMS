/** 완료 화면의 아이콘. */
import { html } from '../../shell/html';

export const ICON = {
  check: html`<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M4 12.5l5 5L20 6.5"/>
  </svg>`,
  wrench: html`<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M21.7 6.3a6 6 0 0 1-7.9 7.2L6 21.3a2.4 2.4 0 0 1-3.4-3.4l7.8-7.8a6 6 0 0 1 7.2-7.9l-3.8 3.8.6 3 3 .6z"/>
  </svg>`,
  crew: html`<svg width="18" height="14" viewBox="0 0 30 22" fill="#6c6686" aria-hidden="true">
    <circle cx="15" cy="5.5" r="5"/>
    <circle cx="5.5" cy="7.5" r="3.6"/>
    <circle cx="24.5" cy="7.5" r="3.6"/>
    <path d="M6 22c0-5.5 4-9 9-9s9 3.5 9 9zM0 20c0-4 2.5-6.5 5.5-6.5 1.4 0 2.6.4 3.5 1.2C7 16 5.8 18 5.6 20zM30 20c0-4-2.5-6.5-5.5-6.5-1.4 0-2.6.4-3.5 1.2 2 1.3 3.2 3.3 3.4 5.3z"/>
  </svg>`,
  photo: html`<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true">
    <path d="M3 4h18a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm2 13h14l-4.5-6-3.5 4.5-2.5-3z"/>
    <circle cx="8" cy="8.5" r="1.8"/>
  </svg>`,
  camera: html`<svg width="17" height="16" viewBox="0 0 24 22" fill="#6c5ce7" aria-hidden="true">
    <path d="M8 1h8l2 3h4a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h4zm4 6a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z"/>
  </svg>`,
  phone: html`<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true">
    <path d="M6.6 2.2 9.4 5a1.5 1.5 0 0 1 .1 2L8 8.9a13 13 0 0 0 7.1 7.1l1.9-1.5a1.5 1.5 0 0 1 2 .1l2.8 2.8a1.5 1.5 0 0 1 0 2.1L20.3 21C18 23.2 10.5 21 6.7 17.3 3 13.5.8 6 3 3.7l1.5-1.5a1.5 1.5 0 0 1 2.1 0z"/>
  </svg>`,
  route: html`<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true">
    <path d="M22 2 2 10.5l8.6 2.9L13.5 22z"/>
  </svg>`,
  arrow: html`<svg class="foms-cmp-row__arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#6c5ce7" stroke-width="3" stroke-linecap="round" aria-hidden="true">
    <path d="M9 5l7 7-7 7"/>
  </svg>`,
};
