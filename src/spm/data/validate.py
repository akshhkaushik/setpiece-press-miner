"""Validate event structure without inventing optional values."""

import json
import math
import re
from typing import Any


class SchemaError(ValueError):
    """Input cannot safely be interpreted as StatsBomb event data."""


def decode_json(payload: bytes) -> Any:
    """Decode strict JSON, rejecting nonstandard NaN and duplicate object keys."""

    def pairs(items: list[tuple[str, Any]]) -> dict:
        result: dict = {}
        for key, value in items:
            if key in result:
                raise SchemaError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid(value: str) -> None:
        raise SchemaError(f"Nonstandard JSON constant: {value}")

    try:
        return json.loads(payload, object_pairs_hook=pairs, parse_constant=invalid)
    except (ValueError, UnicodeError) as exc:
        raise SchemaError(f"Malformed JSON: {exc}") from exc


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _named(value: Any, label: str) -> None:
    if not isinstance(value, dict):
        raise SchemaError(f"{label}: expected id/name object")
    if not isinstance(value.get("id"), int) or isinstance(value["id"], bool):
        raise SchemaError(f"{label}: invalid id")
    if not isinstance(value.get("name"), str) or not value["name"]:
        raise SchemaError(f"{label}: missing name")


def validate_events(events: Any) -> list[dict]:
    """Reject broken required fields and malformed present optional fields.

    New optional keys are preserved in raw JSON, not silently discarded there.
    Missing optional values are legal and receive reason codes when flattened.
    """
    if not isinstance(events, list) or not events:
        raise SchemaError("Events must be a nonempty JSON array")
    seen: set[str] = set()
    previous_index = 0
    for event in events:
        if not isinstance(event, dict):
            raise SchemaError("Event must be an object")
        event_id = event.get("id")
        if not isinstance(event_id, str) or not event_id or event_id in seen:
            raise SchemaError("Missing or duplicate event id")
        seen.add(event_id)
        index = event.get("index")
        if not isinstance(index, int) or isinstance(index, bool) or index <= previous_index:
            raise SchemaError(f"{event_id}: indices must strictly increase")
        previous_index = index
        period = event.get("period")
        if type(period) is not int or period not in range(1, 6):
            raise SchemaError(f"{event_id}: invalid period")
        stamp = event.get("timestamp")
        if not isinstance(stamp, str) or not re.fullmatch(r"\d{2}:[0-5]\d:[0-5]\d\.\d{3}", stamp):
            raise SchemaError(f"{event_id}: invalid timestamp")
        for field in ("type", "team"):
            _named(event.get(field), f"{event_id}.{field}")
        for field in ("player", "possession_team", "play_pattern", "position"):
            if field in event:
                _named(event[field], f"{event_id}.{field}")
        for field in ("minute", "second", "possession"):
            if field in event and (type(event[field]) is not int or event[field] < 0):
                raise SchemaError(f"{event_id}: invalid {field}")
        for field in ("pass", "shot"):
            if field in event and not isinstance(event[field], dict):
                raise SchemaError(f"{event_id}: {field} must be an object")
        for field in ("under_pressure", "counterpress"):
            if field in event and not isinstance(event[field], bool):
                raise SchemaError(f"{event_id}: {field} must be boolean")
        # Negative finite durations occur in the real source. Preserve raw bytes;
        # flattening flags these as invalid measurements, never as valid time.
        if "duration" in event and not _number(event["duration"]):
            raise SchemaError(f"{event_id}: invalid duration")
        for container, key, sizes in (
            (event, "location", (2,)),
            (event.get("pass", {}), "end_location", (2,)),
            (event.get("shot", {}), "end_location", (2, 3)),
        ):
            if key in container:
                coords = container[key]
                if (
                    not isinstance(coords, list)
                    or len(coords) not in sizes
                    or not all(_number(v) for v in coords)
                ):
                    raise SchemaError(f"{event_id}: malformed {key}")
        for key in ("type", "height", "body_part", "outcome"):
            if key in event.get("pass", {}):
                _named(event["pass"][key], f"{event_id}.pass.{key}")
        if "related_events" in event and (
            not isinstance(event["related_events"], list)
            or not all(isinstance(v, str) for v in event["related_events"])
        ):
            raise SchemaError(f"{event_id}: malformed related_events")
        shot = event.get("shot", {})
        if "statsbomb_xg" in shot and (
            not _number(shot["statsbomb_xg"]) or not 0 <= shot["statsbomb_xg"] <= 1
        ):
            raise SchemaError(f"{event_id}: invalid xG")
        if "freeze_frame" in shot and not isinstance(shot["freeze_frame"], list):
            raise SchemaError(f"{event_id}: freeze_frame must be a list")
    return events
