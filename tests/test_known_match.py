"""Known real-match reference, hand-enumerated from the pinned raw JSON.

No real football payload is committed as a test fixture. This integration test
requires the gitignored local cache and skips cleanly when it is unavailable.
"""

import pytest

from spm.config import DERIVED, RAW, MatchContext
from spm.data.loader import EventIndex, EventLoader
from spm.setpieces.extract import extract_setpieces

# Source: match 3825660, competition 11, season 27. Source indices were inspected
# one by one: 647, 753, 840, 875, 968, 999, 1920, 2232, 2892.
KNOWN_CORNER_IDS = {
    "7b03fc41-bd61-4fff-a7aa-0ce323586fa6",
    "a9be036b-ea8a-47f5-a206-6d79d675b09d",
    "cddd587c-8552-46f6-b40f-2dc592f6c9ea",
    "da24d01e-351d-4aeb-92bf-dc723d7a8dea",
    "5316debf-7762-4cca-9f98-5096c0d34376",
    "0d488b74-865a-4d46-b51b-c280414806e5",
    "cfd4e893-39ac-4a27-843f-b92f088bbd25",
    "976da827-1b22-45b9-93f9-e17450fcb1b7",
    "949bd4be-e88f-4483-bcf7-2ba24b83fecb",
}


@pytest.mark.integration
def test_manually_enumerated_barcelona_villarreal_corners():
    if not (RAW / "events/3825660.json.gz").exists():
        pytest.skip("Pinned real-data cache not present; synthetic tests remain runnable")
    events, _ = EventLoader(RAW, DERIVED / "provenance.sqlite").read_events(3825660)
    rows = extract_setpieces(
        EventIndex(events), MatchContext(11, 27, 3825660, "TEST_REFERENCE_ONLY")
    )
    corners = [row for row in rows if row["setpiece_type"] == "Corner"]
    assert {row["restart_event_id"] for row in corners} == KNOWN_CORNER_IDS
    assert len(corners) == 9
    assert sum(row["team_id"] == 217 for row in corners) == 7
