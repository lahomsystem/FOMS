/**
 * PC 종의 시작 파일. 현황판 스크립트 묶음이 문서마다 한 번 싣는다.
 * 종과 목록의 단추는 `onclick` 으로, 화면 틀은 `window` 에서 이 이름들을 찾아 부르므로 이름을 바꾸면 안 된다.
 */
import {
  handleNotificationClick, loadNotificationBadge, loadNotifications, markAllNotificationsRead, onItemClick, onOutsideClick,
  subscribeBadge, toggleNotificationPanel,
} from './pc_bell';

Object.assign(window, {
  notificationPanelOpen: false,
  loadNotificationBadge, loadNotifications, toggleNotificationPanel, handleNotificationClick, markAllNotificationsRead,
});
document.body.addEventListener('click', onItemClick); // perf-ok: 문서마다 한 번만 실린다
document.addEventListener('DOMContentLoaded', subscribeBadge); // perf-ok: 문서마다 한 번만 실린다
document.addEventListener('click', onOutsideClick); // perf-ok: 문서마다 한 번만 실린다
