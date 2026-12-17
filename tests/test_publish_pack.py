"""Пункт 4 roadmap: пакет публикации и фильтр плана для спортсmena."""
import json

from core.models import (
    AnnualPlan,
    AthleteGroup,
    AthleteProfile,
    Exercise,
    Macrocycle,
    Mesocycle,
    Microcycle,
    TrainingPlan,
    Workout,
)
from core.publish_pack import build_publish_payload, filter_plan_for_athlete


def _sample_plan():
    shared = Exercise(id="ex_all", title="Разминка", assigned_to_all=True)
    for_a = Exercise(
        id="ex_a", title="Жим", assigned_to_all=False, assigned_athlete_ids=["a1"],
    )
    for_b = Exercise(
        id="ex_b", title="Бег", assigned_to_all=False, assigned_athlete_ids=["a2"],
    )
    group_only = Exercise(
        id="ex_g", title="Копье", assigned_to_all=False,
        assigned_group_ids=["g1"],
    )
    workout = Workout(id="w1", title="Утро", exercises=[shared, for_a, for_b, group_only])
    micro = Microcycle(id="mic1", workouts=[workout], duration_days=1)
    meso = Mesocycle(microcycles=[micro])
    macro = Macrocycle(mesocycles=[meso])
    plan = TrainingPlan(annual=AnnualPlan(year=2026, macrocycles=[macro]))
    plan.athletes = [
        AthleteProfile(id="a1", display_name="Иван", login="ivan", group_ids=["g1"]),
        AthleteProfile(id="a2", display_name="Мария", login="maria"),
    ]
    plan.athlete_groups = [AthleteGroup(id="g1", title="Метатели")]
    return plan


def test_build_publish_payload_roundtrip():
    plan = _sample_plan()
    payload = build_publish_payload(plan)
    assert payload["publish_format_version"] == 1
    assert payload["published_at"].endswith("+00:00") or "T" in payload["published_at"]
    assert len(payload["athletes"]) == 2
    assert payload["athlete_groups"][0]["title"] == "Метатели"
    restored = json.loads(json.dumps(payload, ensure_ascii=False))
    assert restored["plan"]["annual"]["year"] == 2026


def test_filter_plan_for_athlete_personal_and_shared():
    plan = _sample_plan()
    view_a = filter_plan_for_athlete(plan, "a1")
    titles_a = {
        ex["title"]
        for day in view_a["days"]
        for w in day["workouts"]
        for ex in w["exercises"]
    }
    assert titles_a == {"Разминка", "Жим", "Копье"}

    view_b = filter_plan_for_athlete(plan, "a2")
    titles_b = {
        ex["title"]
        for day in view_b["days"]
        for w in day["workouts"]
        for ex in w["exercises"]
    }
    assert titles_b == {"Разминка", "Бег"}


def test_filter_from_publish_payload_dict():
    plan = _sample_plan()
    payload = build_publish_payload(plan)
    view = filter_plan_for_athlete(payload, "a1")
    assert view["athlete_login"] == "ivan"
    assert view["days"]
