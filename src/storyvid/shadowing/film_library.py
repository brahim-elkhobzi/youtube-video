from __future__ import annotations

from storyvid.shadowing.models import PublicDomainFilm

# Curated starter list of US public-domain SOUND films hosted on archive.org, located via web
# search in 2026-08. "Public domain" for a pre-1964 US film almost always comes down to a specific,
# documented legal event (copyright not renewed, or notice omitted/defective on release) - being
# "old" is not sufficient on its own. Every entry's `verification_note` states the claimed
# mechanism, and `source_url`/`archive_id` are given so the claim and the specific uploaded
# derivative (not a colorized fan edit, not a bundle with non-PD extras) can both be re-checked
# before this list is relied on for a real publish. Archive.org frequently hosts several
# different uploads of the same title (varying quality, some fan-recolorized) - identifiers below
# were chosen to be the plainest/most canonical-looking of the available uploads, not necessarily
# the highest resolution; re-verify against archive.org directly, they can also disappear/change.
#
# To add more films: search archive.org for the title, open the item page, confirm the primary
# video file is the actual unaltered film (not a trailer/extras bundle), confirm the PD claim
# against a documented source (e.g. Library of Congress copyright renewal records, a catalog like
# the Film Superlist), then add an entry here with that evidence in `verification_note`.
PD_FILMS: list[PublicDomainFilm] = [
    PublicDomainFilm(
        archive_id="HisGirlFriday-1940",
        title="His Girl Friday",
        year=1940,
        source_url="https://archive.org/details/HisGirlFriday-1940",
        verification_note="Columbia Pictures did not renew the copyright; widely documented as PD in the US.",
    ),
    PublicDomainFilm(
        archive_id="night-of-the-living-dead_1968",
        title="Night of the Living Dead",
        year=1968,
        source_url="https://archive.org/details/night-of-the-living-dead_1968",
        verification_note=(
            "Distributor (Walter Reade) dropped the copyright notice when the title card was "
            "changed shortly before release; entered PD immediately under pre-1978 US law."
        ),
    ),
    # Charade (1963, archive_id "1963-charade") was removed 2026-08-07: the item went dark
    # (archive.org's metadata API now returns "is_dark": true, no files exposed) sometime after
    # it was added here - a forum post found during the original search already showed someone
    # getting a takedown strike for uploading it, despite the PD claim being commonly cited, so
    # this specific title looks like an elevated takedown-dispute risk generally, not just a
    # dead link. If re-adding, prefer a different upload and expect it may also get contested.
    PublicDomainFilm(
        archive_id="d.-o.-a.-with-edmond-o-brien-1950-1080p-hd-film",
        title="D.O.A.",
        year=1950,
        source_url="https://archive.org/details/d.-o.-a.-with-edmond-o-brien-1950-1080p-hd-film",
        verification_note="Copyright was not renewed; commonly cited film-noir PD title.",
    ),
    PublicDomainFilm(
        archive_id="Hitch_Hiker",
        title="The Hitch-Hiker",
        year=1953,
        source_url="https://archive.org/details/Hitch_Hiker",
        verification_note=(
            "Copyright was not renewed. A Library of Congress preservation upload also exists "
            "(archive_id 'service-mbrs-ntscrm-00047382-00047382') as a higher-provenance backup."
        ),
    ),
    PublicDomainFilm(
        archive_id="plan-9-from-outer-space",
        title="Plan 9 from Outer Space",
        year=1959,
        source_url="https://archive.org/details/plan-9-from-outer-space",
        verification_note="Copyright was not renewed; one of the most commonly cited PD sound films.",
    ),
]


def find_film(query: str) -> PublicDomainFilm:
    """Look up a library film by exact archive_id or by (partial, case-insensitive) title."""
    q = query.strip().lower()

    for film in PD_FILMS:
        if film.archive_id.lower() == q:
            return film

    title_matches = [f for f in PD_FILMS if q in f.title.lower()]
    if len(title_matches) == 1:
        return title_matches[0]
    if len(title_matches) > 1:
        options = ", ".join(f"{f.title} ({f.year})" for f in title_matches)
        raise ValueError(f"'{query}' matches multiple films: {options}. Be more specific.")

    available = ", ".join(f"{f.title} ({f.year})" for f in PD_FILMS)
    raise ValueError(f"No film matching '{query}' in the library. Available: {available}")
