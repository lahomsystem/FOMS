/** 단계를 강제로 바꾸는 창의 시작 파일. 다시 돌면 새 화면의 단추와 창만 잇고, 문서 듣기는 처음 한 번만 묶는다. */
import { oldScriptRan } from '../shell/hub';
import { STAGE_OVERRIDE, startStageOverride } from './override/wire';

// 스위치를 켜기 전에 연 탭에는 옛 스크립트가 남아 새 창의 단추를 먼저 잡는다. 한 번 새로 읽어 걷어 낸다.
if (oldScriptRan(STAGE_OVERRIDE)) window.location.reload();
else startStageOverride();
