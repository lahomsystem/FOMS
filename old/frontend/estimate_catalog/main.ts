/** 제품 설정 화면의 시작 파일. 휴대폰 화면은 큰 화면의 칸과 단추를 빌려 쓰므로 맨 뒤에 켠다. */
import { startScreen } from '../shell/start';
import { startMissing } from './missing';
import { startNotes } from './notes';
import { startOptions } from './options';
import { startPhone } from './phone/phone';
import { startProducts } from './products';
import { startSpecPresets } from './spec-presets';

startScreen('#productForm', '', () => {
  startProducts();
  startOptions();
  startNotes();
  void startMissing();
  startPhone();
  startSpecPresets();
});
