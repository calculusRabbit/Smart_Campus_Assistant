"""Refresh the ShockerSync event recommendation dataset."""

import argparse
import json
import shutil
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import faiss
import numpy as np
import requests
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer

from services.event_recommender import (
    EventRecommender,
    list_upcoming_events,
)
from services.rag.config import (
    ALL_EVENTS_PATH,
    EVENTS_EMBEDDING_MODEL,
    EVENTS_INDEX_PATH,
)

BASE_URL = "https://wichita.campuslabs.com/engage/api/discovery/event/search"

WICHITA = ZoneInfo("America/Chicago")
PAGE_SIZE = 100


def clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())


def fetch_events(now: datetime) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}

    for skip in range(0, 5000, PAGE_SIZE):
        params: dict[str, str | int] = {
            "endsAfter": now.isoformat(timespec="seconds"),
            "orderByField": "endsOn",
            "orderByDirection": "ascending",
            "take": PAGE_SIZE,
            "skip": skip,
        }

        response = requests.get(
            BASE_URL,
            params=params,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )

        response.raise_for_status()
        page = response.json().get("value")

        if not isinstance(page, list):
            raise RuntimeError("Unexpected ShockerSync response.")

        for raw in page:
            event_id = str(raw.get("id") or "")

            if event_id:
                records[event_id] = raw

        print(
            f"HTTP {response.status_code}: {len(page)} records at offset {skip}",
            flush=True,
        )

        if len(page) < PAGE_SIZE:
            return list(records.values())

    raise RuntimeError("Pagination limit reached.")


def parse_datetime(value: str) -> datetime:
    result = datetime.fromisoformat(value)

    if result.tzinfo is None:
        raise ValueError("Missing event timezone.")

    return result.astimezone(WICHITA)


def normalize_event(
    raw: dict[str, Any],
    now: datetime,
) -> dict[str, Any] | None:
    event_id = str(raw.get("id") or "")
    title = clean_text(raw.get("name"))

    if not event_id.isdigit() or not title:
        return None

    categories = [clean_text(item) for item in (raw.get("categoryNames") or [])]

    if "Student Organization Closed Event" in categories:
        return None

    visibility = clean_text(raw.get("visibility")).casefold()

    if visibility not in {"public", "everyone"}:
        return None

    status = clean_text(raw.get("status")).casefold()

    if status in {"cancelled", "canceled", "deleted"}:
        return None

    start = parse_datetime(raw["startsOn"])
    end = parse_datetime(raw["endsOn"])

    if end <= now or end < start:
        return None

    organization = clean_text(raw.get("organizationName"))
    location = clean_text(raw.get("location"))

    description = clean_text(
        BeautifulSoup(
            str(raw.get("description") or ""),
            "html.parser",
        ).get_text(" ", strip=True)
    )

    chunk = (
        f"{title}. Hosted by {organization}. "
        f"Categories: {', '.join(categories)}. "
        f"Description: {description}. "
        f"Location: {location}."
    )

    return {
        "id": event_id,
        "source": "shockersync",
        "title": title,
        "organization": organization,
        "description": description,
        "categories": categories,
        "dates": [start.date().isoformat()],
        "start_date": start.date().isoformat(),
        "end_date": end.date().isoformat(),
        "end_datetime": end.isoformat(),
        "time": start.strftime("%I:%M %p").lstrip("0"),
        "location": location,
        "url": (f"https://wichita.campuslabs.com/engage/event/{event_id}"),
        "chunk_text": chunk,
    }


def build_dataset(
    raw_events: list[dict[str, Any]],
    now: datetime,
) -> list[dict[str, Any]]:
    events = []

    for raw in raw_events:
        event = normalize_event(raw, now)

        if event is not None:
            events.append(event)

    events.sort(
        key=lambda event: (
            event["start_date"],
            event["id"],
        )
    )

    return events


def save_dataset(
    events: list[dict[str, Any]],
    index: Any,
) -> None:
    data_dir = ALL_EVENTS_PATH.parent

    with tempfile.TemporaryDirectory(dir=data_dir) as temp:
        staging = Path(temp)

        json_file = staging / ALL_EVENTS_PATH.name
        index_file = staging / EVENTS_INDEX_PATH.name

        json_file.write_text(
            json.dumps(
                events,
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        faiss.write_index(index, str(index_file))

        verified = faiss.read_index(str(index_file))

        if verified.ntotal != len(events) or verified.d != 384:
            raise RuntimeError("Staged index validation failed.")

        targets = [
            (json_file, ALL_EVENTS_PATH),
            (index_file, EVENTS_INDEX_PATH),
        ]

        for _, target in targets:
            shutil.copy2(
                target,
                staging / (target.name + ".backup"),
            )

        try:
            for staged, target in targets:
                staged.replace(target)
        except Exception:
            for _, target in targets:
                shutil.copy2(
                    staging / (target.name + ".backup"),
                    target,
                )
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    now = datetime.now(WICHITA)

    print("Wichita time:", now.isoformat(), flush=True)

    raw_events = fetch_events(now)

    print("Raw events:", len(raw_events))
    print(
        "Visibility values:",
        dict(Counter(str(event.get("visibility")) for event in raw_events)),
    )
    print(
        "Status values:",
        dict(Counter(str(event.get("status")) for event in raw_events)),
    )

    events = build_dataset(raw_events, now)

    if not events:
        raise RuntimeError("No validated public events. Existing data preserved.")

    print("Validated public events:", len(events))

    model = SentenceTransformer(EVENTS_EMBEDDING_MODEL)

    vectors = np.ascontiguousarray(
        model.encode(
            [event["chunk_text"] for event in events],
            show_progress_bar=True,
        ),
        dtype=np.float32,
    )

    if vectors.shape != (len(events), 384):
        raise RuntimeError("Unexpected embedding dimensions.")

    if not np.isfinite(vectors).all():
        raise RuntimeError("Invalid embedding values.")

    faiss.normalize_L2(vectors)

    index = faiss.IndexFlatIP(384)
    index.add(vectors)

    def embed(text: str) -> np.ndarray:
        vector = model.encode([text]).astype(np.float32)
        faiss.normalize_L2(vector)
        return vector

    recommender = EventRecommender(events, index, embed)

    upcoming = list_upcoming_events(
        events,
        today=now.date(),
        now=now,
        limit=len(events),
    )

    print("\nUpcoming eligible events:", len(upcoming))
    print("FAISS vectors:", index.ntotal)
    print("FAISS dimensions:", index.d)

    for query in (
        "campus activities",
        "coding and programming",
        "cybersecurity",
        "robotics",
        "artificial intelligence",
        "career and internship",
    ):
        results = recommender.recommend(
            query,
            top_k=5,
            today=now.date(),
            now=now,
        )

        print(f"\nInterest: {query}")
        print("Recommendations:", len(results))

        for event in results:
            print(
                event["event_date"],
                event["event_name"],
                event["score"],
                event["url"],
            )

    if not args.apply:
        print("\nPREVIEW ONLY: Existing files unchanged.")
        return

    save_dataset(events, index)

    print("\nSUCCESS: Event dataset and index refreshed.")


if __name__ == "__main__":
    main()
