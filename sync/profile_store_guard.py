"""Safety checks for the two-database player-profile architecture."""

from __future__ import annotations

from urllib.parse import urlparse

LEGACY_PROJECT_REF = "cbsspqhjkpvzceokjdhp"
PROFILE_STORE_PROJECT_REF = "olhrzxtwpxdwsnifpnlu"
_TRUE = {"1", "true", "yes", "on"}


def supabase_project_ref(url: str | None) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        host = (urlparse(raw).hostname or "").lower()
    except ValueError:
        return ""
    suffix = ".supabase.co"
    return host[:-len(suffix)] if host.endswith(suffix) else ""


def is_profile_store_url(url: str | None) -> bool:
    return supabase_project_ref(url) == PROFILE_STORE_PROJECT_REF


def block_roster_import_into_profile_store(destination_url: str | None) -> None:
    """The new project is an overflow profile store, never a roster mirror."""
    if is_profile_store_url(destination_url):
        raise RuntimeError(
            "Full roster imports are disabled for the player-profile store. "
            "Keep canonical rosters in the legacy Supabase; only verified player-profile extras belong here."
        )


def block_canonical_player_data_writes(destination_url: str | None, operation: str) -> None:
    """The profile project is never a destination for canonical player/roster/stat imports."""
    if is_profile_store_url(destination_url):
        raise RuntimeError(
            f"{operation} is disabled for the supplementary profile store. "
            "Canonical players, squads, season stats, transfers, market history and match rows "
            "must remain in the legacy Supabase."
        )


def require_verified_legacy_scope(
    destination_url: str | None,
    source_url: str | None,
    verified: str | None,
) -> None:
    """Refuse profile writes until their IDs are verified against the legacy player table."""
    if not is_profile_store_url(destination_url):
        return
    source_ref = supabase_project_ref(source_url)
    if source_ref != LEGACY_PROJECT_REF or str(verified or "").strip().lower() not in _TRUE:
        raise RuntimeError(
            "Player-profile writes are paused: the player ID scope has not been verified against "
            "the legacy Supabase tm_players table. Set PROFILE_SCOPE_SOURCE_SUPABASE_URL to the "
            "legacy project and PROFILE_SCOPE_VERIFIED=true only after the planner reads that table."
        )


def require_local_verified_profile_scope(
    destination_url: str | None,
    enabled: str | None,
    operation: str,
) -> None:
    """Allow only the explicit profile-detail refresh path against the local profile store."""
    if not is_profile_store_url(destination_url):
        return
    if operation not in {"refresh-imported-details", "refresh-player-profile-snapshots"}:
        raise RuntimeError(
            f"{operation} is not permitted against the local player-profile store. "
            "Only the verified player-detail refresh workflow is allowed."
        )
    if str(enabled or "").strip().lower() not in _TRUE:
        raise RuntimeError(
            "Local profile-store writes require PROFILE_STORE_LOCAL_SCOPE_ONLY=true. "
            "The database trigger separately verifies every affected Transfermarkt ID."
        )
