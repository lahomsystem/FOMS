/** 휴대폰 작업실 상세의 단추를 시작한다. 짚어 준 수정 요청으로 옮기는 일은 화면이 들어올 때마다 한다. */
import { scrollToHighlighted, startHandoff } from './handoff';
import { startOnce } from './start-once';

startOnce('__FOMS_DRAWING_HANDOFF_BOUND', startHandoff);
scrollToHighlighted();
