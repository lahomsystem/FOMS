/** 받은 요청과 알림을 모아 보는 서랍. 도면 작업실의 목록과 상세가 함께 쓴다. */
import { offer } from '../../shell/hub';
import { startOnce } from '../customer/dom';
import { listenToDismiss } from './dismiss';
import { boot, requestDrawer } from './drawer';
import { followRequests } from './live';

offer('FOMSRequestDrawer', requestDrawer, { forOldScripts: true });
boot();
startOnce('__FOMS_REQUEST_DRAWER_LIVE_BOUND', followRequests);
startOnce('__FOMS_REQUEST_DRAWER_DISMISS_BOUND', listenToDismiss);
