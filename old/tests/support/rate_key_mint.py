"""PG 시험 도우미 — 새 키 재료와 봉투 만들기(복사본을 모았다)."""

from __future__ import annotations

import json


def mint_key(crypto, master_bytes):
    """새 key material + fingerprint + 암호화 봉투(JSON) + 봉투 sha 를 돌려준다."""
    material = crypto.new_key_material()
    kid = crypto.fingerprint(material)
    envelope = crypto.encrypt_key_material(material, master_bytes, key_id=kid)
    ct_json = json.dumps(envelope, sort_keys=True, separators=(",", ":"))
    art_sha = crypto.sha256_hex(ct_json.encode("utf-8"))
    return material, kid, ct_json, art_sha
