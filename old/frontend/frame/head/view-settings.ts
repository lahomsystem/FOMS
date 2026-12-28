/** 직원이 고른 보기 설정(테마 · 화면 크기 · 글자 크기 · 행 높이)과 화면 자판 높이를 어느 화면에서나 적용한다. */
import { startDensity } from './density';
import { startFontScale } from './font-scale';
import { startTheme } from './theme';
import { startUiZoom } from './ui-zoom';
import { startKeyboardInset } from './visual-viewport';

startKeyboardInset();
startTheme();
startUiZoom();
startFontScale();
startDensity();
