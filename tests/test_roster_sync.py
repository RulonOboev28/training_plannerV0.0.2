from core.models import TrainingPlan
from core.roster_sync import ROSTER_SYNC_FORMAT_VERSION, build_roster_sync_payload, merge_roster_into_plan


def test_merge_roster_adds_and_updates():
    plan = TrainingPlan()
    plan.add_athlete("Иван", "ivan")

    payload = build_roster_sync_payload(
        coach_id="c1",
        roster_version=2,
        members=[
            {"login": "ivan", "display_name": "Иван П.", "server_athlete_id": "a1"},
            {"login": "maria", "display_name": "Мария", "server_athlete_id": "a2"},
        ],
    )
    result = merge_roster_into_plan(plan, payload)
    assert result.added_logins == ["maria"]
    assert result.updated_logins == ["ivan"]
    assert plan.athlete_by_login("maria") is not None
    assert plan.athlete_by_login("ivan").display_name == "Иван П."


def test_build_payload_version():
    body = build_roster_sync_payload(coach_id="x", roster_version=1, members=[])
    assert body["roster_sync_format_version"] == ROSTER_SYNC_FORMAT_VERSION
