/** 받아 둔 초안과 화면의 값을 합친다. */
import { collectBasic, collectFlags, collectPayment, collectProducts, collectSchedule } from './collect';
import type {
  DraftAttachment, DraftItem, DraftPayload, DraftVisits, MergedPayload, SavedItem, SavedPayload,
} from './types';

function preferNonEmpty(localVal?: string | null, remoteVal?: string | null): string {
  return (localVal || "").trim() || (remoteVal || "").trim();
}

/** 받아 둔 것을 앞에 두고, 같은 파일은 한 번만 넣는다. */
function mergeAttachmentLists(localList: SavedItem['attachments'], remoteList: SavedItem['attachments']): DraftAttachment[] {
  const merged: DraftAttachment[] = [];
  const seen: Record<string, boolean> = {};
  for (const list of [remoteList, localList]) {
    if (!Array.isArray(list)) continue;
    for (const raw of list) {
      if (!raw?.tmp_key || seen[raw.tmp_key]) continue;
      seen[raw.tmp_key] = true;
      merged.push({ tmp_key: raw.tmp_key, filename: raw.filename || "" });
    }
  }
  return merged;
}

/** 규격은 첫 줄만 합친다. */
function mergeProductItem(localItem?: SavedItem | null, remoteItem?: SavedItem | null): DraftItem {
  const local = localItem || {};
  const remote = remoteItem || {};
  const localSpec = local.spec_rows?.[0] || {};
  const remoteSpec = remote.spec_rows?.[0] || {};
  return {
    product_name: preferNonEmpty(local.product_name, remote.product_name),
    spec_rows: [
      {
        spec_width: preferNonEmpty(localSpec.spec_width, remoteSpec.spec_width),
        spec_depth: preferNonEmpty(localSpec.spec_depth, remoteSpec.spec_depth),
        spec_height: preferNonEmpty(localSpec.spec_height, remoteSpec.spec_height),
      },
    ],
    internal: preferNonEmpty(local.internal, remote.internal),
    color: preferNonEmpty(local.color, remote.color),
    option_detail: preferNonEmpty(local.option_detail, remote.option_detail),
    handle: preferNonEmpty(local.handle, remote.handle),
    misc: preferNonEmpty(local.misc, remote.misc),
    price: preferNonEmpty(local.price, remote.price),
    measurement_date: preferNonEmpty(local.measurement_date, remote.measurement_date),
    construction_date: preferNonEmpty(local.construction_date, remote.construction_date),
    extra_input: preferNonEmpty(local.extra_input, remote.extra_input),
    attachments: mergeAttachmentLists(local.attachments, remote.attachments),
  };
}

function mergeSchedule(localSchedule?: Partial<DraftVisits> | null, remoteSchedule?: Partial<DraftVisits> | null): DraftVisits {
  const local = localSchedule || {};
  const remote = remoteSchedule || {};
  return {
    measurement_date: preferNonEmpty(local.measurement_date, remote.measurement_date),
    measurement_time: preferNonEmpty(local.measurement_time, remote.measurement_time),
    construction_date: preferNonEmpty(local.construction_date, remote.construction_date),
    construction_time: preferNonEmpty(local.construction_time, remote.construction_time),
  };
}

/** 제품은 차례가 같은 것끼리 합치고, 적어도 하나는 만든다. */
function mergeItems(localItems?: SavedItem[] | null, remoteItems?: SavedItem[] | null): DraftItem[] {
  const local = Array.isArray(localItems) ? localItems : [];
  const remote = Array.isArray(remoteItems) ? remoteItems : [];
  const count = Math.max(local.length, remote.length, 1);
  return Array.from({ length: count }, (_, at) => mergeProductItem(local[at], remote[at]));
}

/** 화면의 값을 먼저 쓰고, 비어 있는 칸만 받아 둔 초안으로 채운다. */
export function mergeDraftPayload(localPayload: SavedPayload, remotePayload: SavedPayload): MergedPayload {
  const local = localPayload.data || {};
  const remote = remotePayload.data || {};
  return {
    schema_version: 1,
    step: Math.max(localPayload.step || 1, remotePayload.step || 1),
    data: {
      customer_name: preferNonEmpty(local.customer_name, remote.customer_name),
      phone: preferNonEmpty(local.phone, remote.phone),
      orderer: preferNonEmpty(local.orderer, remote.orderer),
      address: preferNonEmpty(local.address, remote.address),
      received_date: preferNonEmpty(local.received_date, remote.received_date),
      deposit: preferNonEmpty(local.deposit, remote.deposit),
      items: mergeItems(local.items, remote.items),
      schedule: mergeSchedule(local.schedule, remote.schedule),
    },
  };
}

export function buildPayload(root: Element, step: number): DraftPayload {
  return {
    schema_version: 1,
    step,
    data: {
      ...collectBasic(root),
      items: collectProducts(root),
      schedule: collectSchedule(root),
      flags: collectFlags(root),
      deposit: collectPayment(root).deposit,
    },
  };
}
