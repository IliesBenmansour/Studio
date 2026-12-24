"""Toutes les dates sont stockées en UTC ; la conversion passe toujours par ici."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc


class BadLocalTime(ValueError):
    pass


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def local_to_utc(local: str, tz: str) -> datetime:
    """« 2026-03-29T02:30 » à Paris n'existe pas (passage à l'heure d'été) : on refuse
    plutôt que de choisir une autre heure en silence. Heure doublée en octobre : la première."""
    try:
        naive = datetime.fromisoformat(local)
    except ValueError:
        raise BadLocalTime("Date ou heure invalide.")
    if naive.tzinfo:
        raise BadLocalTime("Heure locale attendue, sans fuseau.")
    aware = naive.replace(tzinfo=ZoneInfo(tz), fold=0)
    utc = aware.astimezone(UTC)
    if utc.astimezone(ZoneInfo(tz)).replace(tzinfo=None) != naive:
        raise BadLocalTime("Cette heure n'existe pas ce jour-là (passage à l'heure d'été). Choisissez une autre heure.")
    return utc


def to_local(dt: datetime, tz: str) -> datetime:
    return dt.astimezone(ZoneInfo(tz))


def day_bounds(day, tz: str):
    z = ZoneInfo(tz)
    a = datetime(day.year, day.month, day.day, tzinfo=z)
    n = day + timedelta(days=1)
    return a.astimezone(UTC), datetime(n.year, n.month, n.day, tzinfo=z).astimezone(UTC)
