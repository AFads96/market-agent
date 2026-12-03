"""Format angka harga yang mudah dibaca (tanpa notasi ilmiah seperti 3.157e-3)."""
from __future__ import annotations

import math


def price(v, thousands: str = ".") -> str:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "-"
    v = float(v)
    if v >= 1000:
        return f"{v:,.0f}".replace(",", thousands)
    if v >= 100:
        return f"{v:,.1f}"
    if v >= 1:
        return f"{v:,.2f}"
    if v <= 0:
        return f"{v:g}"
    decimals = 4 - int(math.floor(math.log10(v))) - 1          # 4 angka penting
    s = f"{v:.{decimals}f}".rstrip("0").rstrip(".")
    return s


def conv_label(conv: str | None) -> str:
    """Nama tingkat sinyal untuk ditampilkan. Nilai internal 'low' = MODERATE."""
    return {"high": "HIGH", "low": "MODERATE", "skip": "SKIP"}.get(conv or "", str(conv or "").upper())


def action_label(conv: str | None, direction: str | None) -> str:
    return f"{conv_label(conv)} {'BUY' if direction == 'bullish' else 'SELL'}"
