/** 설정에 쌓인 단가표 가운데 화면에서 고칠 것. */

import type { PriceVersion, Settings } from '../types';

const NO_VERSION: PriceVersion = { effective_date: '' };

/** 저장한 것 가운데 맨 뒤의 단가표다. 저장한 것이 없으면 빈 단가표를 준다. */
export function versionToEdit({ price_versions: versions = [] }: Settings): PriceVersion {
  return versions[versions.length - 1] ?? NO_VERSION;
}
