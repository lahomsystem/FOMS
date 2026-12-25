/** 받아 둔 초안과 화면의 값을 합친다. */
import { collectBasic, collectFlags, collectPayment, collectProducts, collectSchedule } from './collect';

function preferNonEmpty(localVal, remoteVal) {
  const local = (localVal || "").trim();
  if (local) {
    return local;
  }
  return (remoteVal || "").trim();
}

function mergeAttachmentLists(localList, remoteList) {
  const merged = [];
  const seen = {};
  [remoteList, localList].forEach(function (list) {
    if (!Array.isArray(list)) {
      return;
    }
    list.forEach(function (raw) {
      if (!raw || !raw.tmp_key || seen[raw.tmp_key]) {
        return;
      }
      seen[raw.tmp_key] = true;
      merged.push({ tmp_key: raw.tmp_key, filename: raw.filename || "" });
    });
  });
  return merged;
}

function mergeProductItem(localItem, remoteItem) {
  const local = localItem || {};
  const remote = remoteItem || {};
  const localSpec = (local.spec_rows && local.spec_rows[0]) || {};
  const remoteSpec = (remote.spec_rows && remote.spec_rows[0]) || {};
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

function mergeSchedule(localSchedule, remoteSchedule) {
  const local = localSchedule || {};
  const remote = remoteSchedule || {};
  return {
    measurement_date: preferNonEmpty(local.measurement_date, remote.measurement_date),
    measurement_time: preferNonEmpty(local.measurement_time, remote.measurement_time),
    construction_date: preferNonEmpty(local.construction_date, remote.construction_date),
    construction_time: preferNonEmpty(local.construction_time, remote.construction_time),
  };
}

export function mergeDraftPayload(localPayload, remotePayload) {
  const local = (localPayload && localPayload.data) || {};
  const remote = (remotePayload && remotePayload.data) || {};
  const mergedData = {
    customer_name: preferNonEmpty(local.customer_name, remote.customer_name),
    phone: preferNonEmpty(local.phone, remote.phone),
    orderer: preferNonEmpty(local.orderer, remote.orderer),
    address: preferNonEmpty(local.address, remote.address),
    received_date: preferNonEmpty(local.received_date, remote.received_date),
    deposit: preferNonEmpty(local.deposit, remote.deposit),
    items: [],
    schedule: mergeSchedule(local.schedule, remote.schedule),
  };
  const localItems = Array.isArray(local.items) ? local.items : [];
  const remoteItems = Array.isArray(remote.items) ? remote.items : [];
  const maxLen = Math.max(localItems.length, remoteItems.length, 1);
  for (let i = 0; i < maxLen; i += 1) {
    mergedData.items.push(mergeProductItem(localItems[i], remoteItems[i]));
  }
  return {
    schema_version: 1,
    step: Math.max(localPayload.step || 1, remotePayload.step || 1),
    data: mergedData,
  };
}

export function buildPayload(root, step) {
  const data = collectBasic(root);
  data.items = collectProducts(root);
  data.schedule = collectSchedule(root);
  data.flags = collectFlags(root);
  data.deposit = collectPayment(root).deposit;
  return {
    schema_version: 1,
    step: step,
    data: data,
  };
}
