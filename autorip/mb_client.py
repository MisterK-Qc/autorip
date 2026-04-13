import logging
from typing import Optional
import musicbrainzngs
import requests
from .config import MB_APP_NAME, MB_APP_VERSION, MB_APP_CONTACT, CONFIDENCE_THRESHOLD, cfg
from .state import Release

log = logging.getLogger(__name__)

musicbrainzngs.set_useragent(MB_APP_NAME, MB_APP_VERSION, MB_APP_CONTACT)
musicbrainzngs.set_rate_limit(True)


def query_disc(disc_id: str, total_tracks: int) -> tuple[list[Release], bool]:
    """Returns (releases, is_confident).
    Only includes releases whose matching disc has exactly total_tracks tracks.
    """
    try:
        result = musicbrainzngs.get_releases_by_discid(
            disc_id,
            includes=["artists", "recordings", "release-groups", "labels"],
        )
    except musicbrainzngs.ResponseError as e:
        log.warning("MusicBrainz query failed: %s", e)
        return [], False

    releases = []

    if "disc" in result:
        for r in result["disc"].get("release-list", []):
            rel = _parse_release(r, disc_id)
            if rel is None:
                continue
            if len(rel.tracks) != total_tracks:
                log.debug(
                    "Skipping '%s' — disc has %d tracks, release medium has %d",
                    rel.title, total_tracks, len(rel.tracks),
                )
                continue
            releases.append(rel)

    elif "cdstub" in result:
        stub = result["cdstub"]
        stub_tracks = [
            {"number": str(i + 1), "title": t.get("title", f"Track {i+1:02d}"), "length": t.get("length", 0)}
            for i, t in enumerate(stub.get("track-list", []))
        ]
        if len(stub_tracks) == total_tracks:
            releases.append(Release(
                id="cdstub",
                title=stub.get("title", "Unknown Album"),
                artist=stub.get("artist", "Unknown Artist"),
                year="",
                tracks=stub_tracks,
                score=50,
            ))

    if not releases:
        return [], False

    releases.sort(key=lambda r: r.score, reverse=True)

    if len(releases) == 1:
        is_confident = releases[0].score >= CONFIDENCE_THRESHOLD
    else:
        top, second = releases[0].score, releases[1].score
        is_confident = top >= CONFIDENCE_THRESHOLD and (top - second) >= 20

    return releases, is_confident


def _parse_release(r: dict, disc_id: str) -> Optional[Release]:
    try:
        credits = r.get("artist-credit", [])
        if credits:
            artist = credits[0].get("artist", {}).get("name", "Unknown Artist")
        else:
            artist = r.get("artist-credit-phrase", "Unknown Artist")

        year = r.get("date", "")[:4] if r.get("date") else ""

        medium_list = r.get("medium-list", [])
        disc_total = len(medium_list)

        # Find the medium whose disc-list contains our disc_id
        matching_medium = None
        disc_number = 1
        for medium in medium_list:
            ids_in_medium = [d.get("id", "") for d in medium.get("disc-list", [])]
            if disc_id in ids_in_medium:
                matching_medium = medium
                try:
                    disc_number = int(medium.get("position", 1))
                except (ValueError, TypeError):
                    disc_number = 1
                break

        # Fallback: use first medium
        if matching_medium is None:
            matching_medium = medium_list[0] if medium_list else {}
            disc_number = 1

        tracks = []
        for t in matching_medium.get("track-list", []):
            rec = t.get("recording", {})
            tracks.append({
                "number": t.get("number", str(len(tracks) + 1)),
                "title":  rec.get("title") or t.get("title") or f"Track {len(tracks)+1:02d}",
                "length": rec.get("length", 0),
            })

        score = 100
        if not year:
            score -= 10
        if not tracks:
            score -= 30
        if artist == "Unknown Artist":
            score -= 30

        # Country preference boost
        country = r.get("country", "")
        if cfg.preferred_country and country == cfg.preferred_country:
            score += 15

        label_list = r.get("label-info-list", [])
        label = label_list[0].get("label", {}).get("name", "") if label_list else ""

        return Release(
            id=r["id"],
            title=r.get("title", "Unknown Album"),
            artist=artist,
            year=year,
            tracks=tracks,
            score=score,
            country=country,
            label=label,
            disc_number=disc_number,
            disc_total=disc_total,
        )
    except Exception as e:
        log.warning("Could not parse release: %s", e)
        return None


def fetch_cover_art(release_id: str) -> Optional[bytes]:
    """Fetch front cover art from Cover Art Archive. Returns JPEG bytes or None."""
    headers = {"User-Agent": f"{MB_APP_NAME}/{MB_APP_VERSION}"}

    try:
        r = requests.get(
            f"https://coverartarchive.org/release/{release_id}/front",
            timeout=15, headers=headers, allow_redirects=True,
        )
        if r.status_code == 200 and "image" in r.headers.get("content-type", ""):
            return r.content
    except Exception as e:
        log.warning("Cover art fetch failed: %s", e)

    # Try release-group
    try:
        result = musicbrainzngs.get_release_by_id(release_id, includes=["release-groups"])
        rg_id = result["release"]["release-group"]["id"]
        r = requests.get(
            f"https://coverartarchive.org/release-group/{rg_id}/front",
            timeout=15, headers=headers, allow_redirects=True,
        )
        if r.status_code == 200 and "image" in r.headers.get("content-type", ""):
            return r.content
    except Exception as e:
        log.warning("Release-group cover art fetch failed: %s", e)

    return None
