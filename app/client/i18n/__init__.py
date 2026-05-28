"""UI internationalisation — call ``tr("key")`` to translate.

Flat re-exports so callers write::

    from app.client.i18n import tr, set_active_language
"""

from app.client.i18n.labels import LABELS, UI_LANGUAGES
from app.client.i18n.tr import (
    get_active_language,
    set_active_language,
    tr,
)

__all__ = [
    "LABELS",
    "UI_LANGUAGES",
    "tr",
    "set_active_language",
    "get_active_language",
]
