"""발주사 로고 목록 — 출고 설정 '발주사 로고' 탭이 관리하고, 도면 마법사가 주문에 맞는 로고를 고른다.

저장은 SystemSetting ``orderer_logos``(출고 reference 목록 ``erp_shipment_settings`` 와 따로 — 그쪽의 엄격한
저장 명령을 건드리지 않는다). 설정 행이 한 번도 없으면 :data:`SEED_ENTRIES` 를 쓰고, 한 번이라도 저장하면
그 값만 쓴다. 그림은 R2(``storage_key``) 또는 ``static/images`` 안 파일(``builtin``).
도면 PNG 는 html2canvas 로 만들어지므로 그림은 앱을 거쳐 같은 출처로 내려야 한다(협력사 로고와 같은 이유).
"""
from __future__ import annotations

import copy
import os
import uuid
from pathlib import Path
from typing import Any, Iterable

from foms.services.datetime_kst import now_utc_naive
from models import SystemSetting

ORDERER_LOGOS_KEY = "orderer_logos"
LOGO_KEY_PREFIX = "orderer:"
MAX_ENTRIES = 50
MAX_NAME_LEN = 40
MAX_LOGO_BYTES = 2 * 1024 * 1024
LOGO_MIMETYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
_STATIC_IMAGES = Path(__file__).resolve().parents[3] / "static" / "images"

SEED_ENTRIES: tuple[dict[str, Any], ...] = (
    {"id": "benissimo", "name": "베니시모", "builtin": "benissimo-logo.png", "updated_at": "seed"},
    {"id": "areon", "name": "최진호", "builtin": "areon-logo.png", "updated_at": "seed"},
    {"id": "isaac", "name": "아이작", "builtin": "isaac-logo.png", "updated_at": "seed"},
)


class OrdererLogoError(ValueError):
    """화면에 그대로 보여 줄 수 있는 한글 오류 문장."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def _clean(raw: Any) -> list[dict[str, Any]]:
    items = (raw or {}).get("items") if isinstance(raw, dict) else None
    out: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and item.get("id") and (item.get("storage_key") or item.get("builtin")):
            out.append(dict(item))
    return out


def _row(db: Any, lock: bool = False) -> SystemSetting | None:
    query = db.query(SystemSetting).filter(SystemSetting.setting_key == ORDERER_LOGOS_KEY)
    return (query.with_for_update() if lock else query).first()


def load_entries(db: Any) -> list[dict[str, Any]]:
    """저장된 목록. 설정 행이 없으면 기본 세 줄(복사본)."""
    setting = _row(db) if db is not None else None
    if setting is None:
        return copy.deepcopy(list(SEED_ENTRIES))
    return _clean(setting.setting_value)


def _save(db: Any, setting: SystemSetting | None, entries: list[dict[str, Any]]) -> None:
    value = {"items": entries}
    if setting is None:
        db.add(SystemSetting(setting_key=ORDERER_LOGOS_KEY, setting_value=value,
                             description="발주사 로고 목록(도면 마법사)"))
    else:
        setting.setting_value = value
        setting.version = int(setting.version or 0) + 1
    db.commit()


def _name_of(raw: Any) -> str:
    name = " ".join(str(raw or "").split())
    if not name:
        raise OrdererLogoError("발주사 이름을 적어 주세요.")
    if len(name) > MAX_NAME_LEN:
        raise OrdererLogoError(f"발주사 이름은 {MAX_NAME_LEN}자 안으로 적어 주세요.")
    return name


def _check_dup(entries: list[dict[str, Any]], name: str, skip_id: str | None = None) -> None:
    if any(e.get("name") == name and e["id"] != skip_id for e in entries):
        raise OrdererLogoError("이미 같은 이름이 있습니다.")


def _upload(storage: Any, file: Any) -> str:
    filename = (getattr(file, "filename", None) or "").strip()
    ext = os.path.splitext(filename)[1].lower()
    if ext not in LOGO_MIMETYPES:
        raise OrdererLogoError("로고는 png · jpg · webp 그림만 올릴 수 있습니다.")
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    if size <= 0 or size > MAX_LOGO_BYTES:
        raise OrdererLogoError("로고 파일은 2MB 이하여야 합니다.")
    result = storage.upload_file(file, filename, "orderer_logos")
    if not result.get("success") or not result.get("key"):
        raise OrdererLogoError("로고를 올리지 못했습니다. 잠시 뒤 다시 시도해 주세요.", 502)
    return result["key"]


def _stamp() -> str:
    return now_utc_naive().strftime("%Y%m%d%H%M%S")


def add_logo(db: Any, storage: Any, name: Any, file: Any) -> dict[str, Any]:
    if file is None:
        raise OrdererLogoError("로고 그림을 골라 주세요.")
    name = _name_of(name)
    setting = _row(db, lock=True)
    entries = _clean(setting.setting_value) if setting is not None else copy.deepcopy(list(SEED_ENTRIES))
    if len(entries) >= MAX_ENTRIES:
        raise OrdererLogoError(f"발주사 로고는 {MAX_ENTRIES}개까지 등록할 수 있습니다.")
    _check_dup(entries, name)
    entry = {"id": uuid.uuid4().hex[:8], "name": name, "storage_key": _upload(storage, file),
             "updated_at": _stamp()}
    entries.append(entry)
    _save(db, setting, entries)
    return entry


def update_logo(db: Any, storage: Any, logo_id: str, name: Any = None, file: Any = None) -> dict[str, Any]:
    setting = _row(db, lock=True)
    entries = _clean(setting.setting_value) if setting is not None else copy.deepcopy(list(SEED_ENTRIES))
    entry = next((e for e in entries if e["id"] == logo_id), None)
    if entry is None:
        raise OrdererLogoError("등록된 발주사 로고를 찾을 수 없습니다.", 404)
    if name is not None:
        new_name = _name_of(name)
        _check_dup(entries, new_name, skip_id=logo_id)
        entry["name"] = new_name
    if file is not None:
        entry["storage_key"] = _upload(storage, file)
        entry.pop("builtin", None)
    entry["updated_at"] = _stamp()
    _save(db, setting, entries)
    return entry


def delete_logo(db: Any, logo_id: str) -> None:
    setting = _row(db, lock=True)
    entries = _clean(setting.setting_value) if setting is not None else copy.deepcopy(list(SEED_ENTRIES))
    kept = [e for e in entries if e["id"] != logo_id]
    if len(kept) == len(entries):
        raise OrdererLogoError("등록된 발주사 로고를 찾을 수 없습니다.", 404)
    _save(db, setting, kept)


def read_logo_image(storage: Any, entry: dict[str, Any] | None) -> tuple[bytes, str] | None:
    """그림 바이트와 MIME — 없으면 None. 경로는 목록에 저장된 값만 쓴다(요청 값을 받지 않는다)."""
    if not entry:
        return None
    builtin = entry.get("builtin")
    if builtin:
        path = _STATIC_IMAGES / os.path.basename(str(builtin))
        if not path.is_file():
            return None
        return path.read_bytes(), LOGO_MIMETYPES.get(path.suffix.lower(), "application/octet-stream")
    key = entry.get("storage_key")
    data = storage.read_file_bytes(key) if key else None
    if data is None:
        return None
    return data, LOGO_MIMETYPES.get(os.path.splitext(key)[1].lower(), "application/octet-stream")


def image_url(entry: dict[str, Any]) -> str:
    return f"/api/erp/orderer-logos/{entry['id']}/image?v={entry.get('updated_at') or ''}"


def public_view(entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """화면에 내려 줄 모양 — 저장 경로는 숨긴다."""
    return [{"id": e["id"], "name": e.get("name") or "", "src": image_url(e),
             "updated_at": e.get("updated_at") or ""} for e in entries]


def logo_options(entries: Iterable[dict[str, Any]]) -> list[dict[str, str]]:
    """도면 마법사 로고 팝업이 그릴 버튼들."""
    return [{"key": LOGO_KEY_PREFIX + e["id"], "name": e.get("name") or "", "src": image_url(e)}
            for e in entries if (e.get("name") or "").strip()]


def resolve_orderer_logo_id(entries: Iterable[dict[str, Any]], orderer_name: str,
                            manager_names: Iterable[str]) -> str | None:
    """① 발주사 칸 ② 영업 담당자 이름들 순으로 등록 이름이 들어 있는 항목의 id. 없으면 None.

    이름이 긴 항목을 먼저 맞춰 본다('베니시모 오산' 이 '베니시모' 보다 먼저). 빈 이름 항목은 무시.
    """
    named = sorted((e for e in entries if (e.get("name") or "").strip()),
                   key=lambda e: len(e["name"].strip()), reverse=True)
    orderer = str(orderer_name or "")
    managers = [str(m or "") for m in manager_names]
    for text_list in ([orderer], managers):
        for e in named:
            if any(e["name"].strip() in text for text in text_list):
                return e["id"]
    return None


def manager_names_of(manager: Any) -> list[str]:
    """``parties.manager`` 의 name 과 names 목록."""
    if not isinstance(manager, dict):
        return []
    names = [str(manager.get("name") or "")]
    extra = manager.get("names")
    if isinstance(extra, list):
        names += [str(n) for n in extra if isinstance(n, str)]
    return [n for n in names if n.strip()]
