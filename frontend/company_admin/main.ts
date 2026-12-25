/** 회사 관리 화면들의 시작 파일. 화면마다 문서를 새로 열므로 한 번만 돈다. */
import { startChannelStats } from './home';
import { startTeamMenus } from './team-menus';
import { askBeforeSubmit } from './users/confirm';
import { startMenuChoice } from './users/menu-choice';

askBeforeSubmit(document);
document.querySelectorAll<HTMLElement>('[data-menu-choice]').forEach(startMenuChoice);
document.querySelectorAll<HTMLElement>('[data-team-menus-root]').forEach(startTeamMenus);
document.querySelectorAll<HTMLElement>('[data-channel-stats]').forEach(startChannelStats);
