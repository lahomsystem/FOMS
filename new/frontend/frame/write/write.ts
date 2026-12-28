/** 모든 화면이 저장을 보낼 때 쓰는 함수를 내놓고, 아직 보내지 못한 수를 머리글에 보인다. */

import { offer } from '../../shell/hub';
import { page } from './device-types';
import { mutationFetch, MUTATION_TIMEOUT_MS, writeFetch } from './mutation';
import { pendingCount } from './pending-count';
import { watchBadge } from './sync-badge';

offer('fomsSyncPendingCount', pendingCount, { forOldScripts: true });
offer('fomsWriteFetch', writeFetch, { forOldScripts: true });
offer('FOMS_MUTATION_TIMEOUT_MS', MUTATION_TIMEOUT_MS, { forOldScripts: true });
offer('fomsMutationFetch', mutationFetch, { forOldScripts: true });

if (!page.__FOMS_WRITE_BOUND) {
  page.__FOMS_WRITE_BOUND = true;
  watchBadge();
}
