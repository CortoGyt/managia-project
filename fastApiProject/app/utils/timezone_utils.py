from datetime import datetime
from zoneinfo import ZoneInfo

PARIS_TZ = ZoneInfo("Europe/Paris")

def heure_actuelle_paris() -> datetime:
    """Heure actuelle en Europe/Paris (gère automatiquement CET/CEST)."""
    return datetime.now(PARIS_TZ)
