/** AS 를 접수한 뒤 고른 사진과 동영상을 올린다. */
import { uploadPhotos } from '../../shell/bridges/photos';
import type { UploadOptions } from '../../shell/bridges/photos';
import { ask } from '../../shell/hub';
import { erpSetStatus } from './notice';

type AsKind = 'drawing' | '';
type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;

export interface AsUpload {
    orderId: number;
    files: File[];
    /** 사진을 붙일 접수 기록. */
    logId: number | string;
}

const asKind = (): AsKind => ask<(boxId: string) => AsKind>('fomsAsKindValue')?.('as-receive-preview') ?? '';

function batchOptions({ orderId, files, logId }: AsUpload, kind: AsKind): UploadOptions {
    return {
        orderId,
        files,
        folder: `orders/${orderId}/attachments`,
        category: 'as',
        asLogId: logId || null,
        asKind: kind,
        sortOrders: files.map((_file, index) => index),
        useDirectUpload: window.USE_DIRECT_UPLOAD ?? false,
        onPrepareProgress: ({ done, total }) => erpSetStatus(`이미지 최적화 중... (${done}/${total})`),
        onUploadProgress: ({ done, total }) => erpSetStatus(`AS 첨부 업로드 중... (${Math.round(done)}/${total})`),
    };
}

/** 사진은 긴 변 1920px 로 줄인다. 도면은 글씨가 뭉개지지 않게 PNG 그대로 둔다. 못 줄이면 원래 파일을 올린다. */
async function shrunk(file: File, kind: AsKind): Promise<File> {
    const shrink = ask<Shrink>('compressImageFile');
    if (!shrink) return file;
    try {
        return await shrink(file, { quality: 0.8, pngToJpeg: kind !== 'drawing' });
    } catch {
        return file; // 줄이지 못한 사진도 올려야 한다
    }
}

async function uploadOne({ orderId, logId }: AsUpload, file: File, index: number, kind: AsKind): Promise<boolean> {
    const fd = new FormData();
    fd.append('file', await shrunk(file, kind));
    fd.append('category', 'as');
    if (kind === 'drawing') fd.append('as_kind', 'drawing');
    if (logId) fd.append('as_log_id', String(logId));
    fd.append('sort_order', String(index));
    const res = await fetch(`/api/orders/${orderId}/attachments`, { method: 'POST', body: fd });
    const data = await res.json() as { success?: boolean } | null;
    return !!data?.success;
}

/** 한꺼번에 올리는 스크립트가 없는 화면에서는 한 장씩 올리고, 하나라도 못 올리면 알린다. */
export async function uploadAsFiles(upload: AsUpload): Promise<void> {
    const kind = asKind();
    const { files } = upload;
    if (!files.length || await uploadPhotos(batchOptions(upload, kind)) !== null) return;
    let uploaded = 0;
    for (const [index, file] of files.entries()) {
        if (await uploadOne(upload, file, index, kind)) uploaded += 1;
        erpSetStatus(`AS 첨부 업로드 중... (${uploaded}/${files.length})`);
    }
    if (uploaded !== files.length) throw new Error('일부 AS 첨부 업로드에 실패했습니다.');
}
