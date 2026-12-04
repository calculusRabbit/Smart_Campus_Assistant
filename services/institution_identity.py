import difflib
import logging
import os
import re
import time
import unicodedata
from functools import lru_cache
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from fastapi import HTTPException

NINJAS_URL = "https://api.api-ninjas.com/v1/university"
STUDID_ENTITY_URL = "https://api.studid.io/v2/entities/"

logger = logging.getLogger(__name__)


def normalized_name(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    value = unicodedata.normalize("NFKD", value).casefold().replace("&", " and ")
    value = re.sub(r"^\s*the\s+", "", value)

    return "".join(
        character
        for character in value
        if character.isalnum() and not unicodedata.combining(character)
    )


def hostname(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""

    try:
        parsed = urlsplit(value if "://" in value else "https://" + value)
        host = (parsed.hostname or "").encode("idna").decode().lower().rstrip(".")
    except (ValueError, UnicodeError):
        return ""

    return host.removeprefix("www.")


def clean_domain(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    domain = value.strip().lower().rstrip(".")

    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", domain):
        return ""

    return domain


def domain_matches(domain: str, allowed_domains: list[str]) -> bool:
    domain = clean_domain(domain)

    if not domain:
        return False

    for value in allowed_domains:
        allowed = clean_domain(value)

        if not allowed or allowed == "edu":
            continue

        if domain == allowed or domain.endswith("." + allowed):
            return True

    return False


def institution_names(record: dict[str, Any]) -> set[str]:
    values = [record.get("name", ""), record.get("native_name", "")]

    aliases = record.get("aliases", [])

    if isinstance(aliases, list):
        values.extend(aliases)

    return {normalized_name(value) for value in values if isinstance(value, str) and value.strip()}


FUZZY_MIN_RATIO = 0.95
FUZZY_MARGIN = 0.04


def _has_domains(candidate: dict[str, Any]) -> bool:
    domains = candidate.get("domains", [])

    return isinstance(domains, list) and any(clean_domain(value) for value in domains)


def _is_active_us(candidate: dict[str, Any]) -> bool:
    return (
        candidate.get("country_code") == "US"
        and candidate.get("status", "active") == "active"
        and _has_domains(candidate)
    )


def _candidate_state(candidate: dict[str, Any]) -> str:
    return str(candidate.get("state") or candidate.get("region_code") or "").upper()


def _state_conflicts(scorecard: dict[str, Any], candidate: dict[str, Any]) -> bool:
    ours = str(scorecard.get("state") or "").upper()
    theirs = _candidate_state(candidate)

    return bool(ours and theirs and ours != theirs)


def same_institution(
    scorecard: dict[str, Any],
    candidate: dict[str, Any],
) -> bool:
    """Name-level match: normalized name/alias, active US record with domains.

    A state that is present on both sides but different is a contradiction
    (same-named schools exist in different states), so it rejects the match.
    """
    name = normalized_name(scorecard.get("name"))

    return bool(
        name
        and _is_active_us(candidate)
        and not _state_conflicts(scorecard, candidate)
        and name in institution_names(candidate)
    )


def _same_city(scorecard: dict[str, Any], candidate: dict[str, Any]) -> bool:
    city = normalized_name(scorecard.get("city"))

    return bool(city) and city == normalized_name(candidate.get("city"))


def _same_website(scorecard: dict[str, Any], candidate: dict[str, Any]) -> bool:
    host = hostname(scorecard.get("school_url"))

    return bool(host) and host == hostname(candidate.get("website"))


def _is_main_campus(_scorecard: dict[str, Any], candidate: dict[str, Any]) -> bool:
    return not candidate.get("parent_id")


def _narrow(
    scorecard: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # tie-breakers only: never reject the only name match
    for keep in (_same_city, _same_website, _is_main_campus):
        if len(candidates) <= 1:
            break

        narrowed = [item for item in candidates if keep(scorecard, item)]

        if narrowed:
            candidates = narrowed

    return candidates


def _fuzzy_match(
    scorecard: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # last resort for punctuation/abbreviation differences (needs the state to be the same)
    ours = normalized_name(scorecard.get("name"))
    state = str(scorecard.get("state") or "").upper()
    ranked = []

    for candidate in candidates:
        if not ours or not state or _candidate_state(candidate) != state:
            continue

        if not _is_active_us(candidate):
            continue

        ratio = max(
            (
                difflib.SequenceMatcher(None, ours, name).ratio()
                for name in institution_names(candidate)
            ),
            default=0.0,
        )

        if ratio >= FUZZY_MIN_RATIO:
            ranked.append((ratio, candidate))

    ranked.sort(key=lambda item: -item[0])

    if len(ranked) == 1 or (len(ranked) > 1 and ranked[0][0] - ranked[1][0] >= FUZZY_MARGIN):
        return [ranked[0][1]]

    return []


@lru_cache(maxsize=512)
def _search_universities(
    query: str,
    cache_bucket: int,
) -> tuple[dict[str, Any], ...]:
    key = os.environ.get("API_NINJAS_API_KEY", "")

    if not key:
        logger.error("API_NINJAS_API_KEY isn't set - institution lookup's disabled")
        raise HTTPException(
            503,
            "Institution lookup isn't configured.",
        )

    try:
        response = httpx.get(
            NINJAS_URL,
            params={
                "name": query,
                "country": "USA",
            },
            headers={
                "X-Api-Key": key,
                "User-Agent": "SmartCampusAssistant/1.0",
            },
            timeout=15,
            follow_redirects=False,
        )
        response.raise_for_status()
        rows = response.json()

        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Invalid university response")

        return tuple(rows)
    except httpx.HTTPStatusError as exc:
        # APINinjas returns 400 for a bad/missing key (or premium parameters) or exhausted quotas
        logger.error(
            "API Ninjas returned %s: %s",
            exc.response.status_code,
            exc.response.text[:200],
        )
        raise HTTPException(
            503,
            "Institution lookup is temporarily unavailable.",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.error("API Ninjas lookup failed: %s", exc)
        raise HTTPException(
            503,
            "Institution lookup is temporarily unavailable.",
        ) from exc


def search_universities(query: str) -> list[dict[str, Any]]:
    return list(
        _search_universities(
            query,
            int(time.time() // 600),
        )
    )


def resolve_identity(
    scorecard: dict[str, Any],
) -> dict[str, Any]:
    unique = list(
        {
            str(row["id"]): row
            for row in search_universities(scorecard["name"])
            if row.get("id") is not None
        }.values()
    )

    matches = _narrow(
        scorecard,
        [row for row in unique if same_institution(scorecard, row)],
    )

    if not matches:
        matches = _fuzzy_match(scorecard, unique)

    if len(matches) != 1:
        raise HTTPException(
            409,
            "We couldn't unambiguously match your institution's "
            "email domain(s). Plase recheck your selected institution, "
            "or use manual verification.",
        )

    return matches[0]


def require_institution_email(
    email: str,
    identity: dict[str, Any],
) -> str:
    email = email.strip().lower()

    # consistent with AccountEmail and the OTP DB constraint
    if not re.fullmatch(
        r"[a-z0-9._%+-]+@[a-z0-9.-]+\.edu",
        email,
    ):
        raise HTTPException(
            400,
            "Please use a valid .edu email address.",
        )
    # "name+tag@school.edu" is the same mailbox as "name@school.edu"
    # if allowed: one email address could verify many accounts
    if "+" in email.rsplit("@", 1)[0]:
        raise HTTPException(
            400,
            "Use your main institutional email address, without a '+' tag.",
        )

    domains = identity.get("domains", [])

    if not isinstance(domains, list) or not domain_matches(
        email.rsplit("@", 1)[1],
        domains,
    ):
        raise HTTPException(
            400,
            "This email does not match your selected institution.",
        )

    return email


@lru_cache(maxsize=512)
def _get_entity(
    entity_id: str,
    cache_bucket: int,
) -> dict[str, Any]:
    try:
        response = httpx.get(
            STUDID_ENTITY_URL + quote(entity_id, safe=""),
            headers={
                "User-Agent": "SmartCampusAssistant/1.0",
            },
            timeout=15,
            follow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()

        if not isinstance(data, dict):
            raise ValueError("Invalid entity metadata")

        return data
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            503,
            "Institutional sign-in metadata is unavailable. Please use email OTP.",
        ) from exc


def entity_matches(
    identity: dict[str, Any],
    entity_id: str,
) -> bool:
    if not isinstance(entity_id, str) or not 1 <= len(entity_id) <= 512:
        return False

    data = _get_entity(entity_id, int(time.time() // 600))

    if data.get("entityID") != entity_id or data.get("type") != "live":
        return False

    country = data.get("country")

    if not isinstance(country, str) or country.upper() not in {"US", "USA"}:
        return False

    scopes = data.get("scopes", [])
    domains = identity.get("domains", [])

    if not isinstance(scopes, list) or not isinstance(domains, list):
        return False

    # scope: the security domain the IdP asserts for its users (e.g. wichita.edu)
    # matching it to the institution's domains is better than comparing organisation names/URLs
    return any(isinstance(scope, str) and domain_matches(scope, domains) for scope in scopes)
