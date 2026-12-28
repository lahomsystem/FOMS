"""``scripts/ops`` 에 있는 고급 주소 처리기를 앱에서 쓰게 불러온다."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_ops_module(unique_name: str, filename: str):
    """Load a module from ``scripts/ops/<filename>`` relative to repo root."""
    root = Path(__file__).resolve().parents[3]
    impl = root / "scripts" / "ops" / filename
    spec = importlib.util.spec_from_file_location(unique_name, impl)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {unique_name} from {impl}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_processor = _load_ops_module("foms_advanced_address_processor_impl", "foms_advanced_address_processor.py")

FOMSAdvancedAddressProcessor = _processor.FOMSAdvancedAddressProcessor

__all__ = ("FOMSAdvancedAddressProcessor",)
