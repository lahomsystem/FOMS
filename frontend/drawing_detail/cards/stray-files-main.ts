/** '도면 칸에 따로 올라온 파일' 카드를 시작한다. */
import { startOnce } from './start-once';
import { startStrayFiles } from './stray-files';

startOnce('__FOMS_DRAWING_STRAY_FILES_BOUND', startStrayFiles);
