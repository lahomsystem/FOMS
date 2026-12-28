/** 주문을 지울 때 까닭을 묻는 듣기의 시작 파일. 어느 화면에서나 쓰므로 바깥 틀이 한 번만 싣는다. */
import { ask, offer } from '../shell/hub';
import { startDeleteReason } from './page/delete-reason';

const STARTED = 'order-delete-reason';

if (!ask(STARTED)) {
  offer(STARTED, true);
  startDeleteReason();
}
