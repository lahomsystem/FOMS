/** AS 도면 카드의 파일 올리기와 빼기를 시작한다. */
import { startAsFiles } from './as-files';
import { startOnce } from './start-once';

startOnce('__FOMS_DRAWING_AS_FILES_BOUND', startAsFiles);
