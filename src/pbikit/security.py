"""Power Query ve bağlantı metinlerinde gizli değer tespiti ve maskeleme.

Amaç: şifre gibi değerlerin rapora, dokümana veya Git'e sızmasını önlemek.
Tespit edilen değerler asla çıktıya yazılmaz; yalnızca anahtar adları raporlanır.
"""

from __future__ import annotations

import re

# Password=..., Pwd=..., Secret=..., Token=... gibi atamalar (M kodu ve bağlantı dizeleri).
# Değer tırnaklı ("...") ya da ; , ] ) boşluk ile bitene kadar okunur.
_SECRET = re.compile(
    r'(?i)\b(password|pwd|secret|token|api[_ ]?key|access[_ ]?key)\b(\s*=\s*)("[^"]*"|[^;,\]\)\s"]+)'
)


def find_secret_keys(text: str | None) -> list[str]:
    """Metinde geçen gizli anahtar adlarını döndürür (değerleri asla döndürmez)."""
    if not text:
        return []
    return sorted({m.group(1).lower().replace(" ", "_") for m in _SECRET.finditer(text)})


def mask_secrets(text: str | None) -> str:
    """Gizli değerleri *** ile değiştirir; anahtar adları korunur."""
    if not text:
        return text or ""
    return _SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)
