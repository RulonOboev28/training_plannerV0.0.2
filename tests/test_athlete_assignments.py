"""Пункт 1 roadmap: спортсмены группы и назначение упражнений в .tplan."""
import json
from pathlib import Path

from core.models import (
    AnnualPlan,
    AthleteProfile,
    Exercise,
    Macrocycle,
    Mesocycle,
    Microcycle,
    TrainingPlan,
    Workout,
    exercises_for_athlete,
)


def _plan_with_exercises(*exercises: Exercise) -> TrainingPlan:
    workout = Workout(title="W1", exercises=list(exercises))
    micro = Microcycle(workouts=[workout])
    meso = Mesocycle(microcycles=[micro])
    macro = Macrocycle(mesocycles=[meso])
    return TrainingPlan(annual=AnnualPlan(macrocycles=[macro]))


def test_athletes_and_assignments_roundtrip():
    a1 = AthleteProfile(id="a1", display_name="Иван", login="ivan")
    a2 = AthleteProfile(id="a2", display_name="Мария", login="maria")
    shared = Exercise(title="Разминка", assigned_to_all=True)
    personal = Exercise(
        title="Жим",
        assigned_to_all=False,
        assigned_athlete_ids=["a1"],
    )
    plan = _plan_with_exercises(shared, personal)
    plan.athletes = [a1, a2]

    data = plan.to_dict()
    restored = TrainingPlan.from_dict(data)

    assert len(restored.athletes) == 2
    assert restored.athlete_by_login("ivan").display_name == "Иван"
    exs = list(restored.annual.macrocycles[0].mesocycles[0]
               .microcycles[0].workouts[0].exercises)
    assert exs[0].assigned_to_all is True
    assert exs[1].assigned_athlete_ids == ["a1"]


def test_filter_exercises_for_two_athletes():
    a1 = AthleteProfile(id="a1", display_name="A", login="a")
    a2 = AthleteProfile(id="a2", display_name="B", login="b")
    plan = _plan_with_exercises(
        Exercise(title="Для всех"),
        Exercise(title="Только A", assigned_to_all=False, assigned_athlete_ids=["a1"]),
        Exercise(title="Только B", assigned_to_all=False, assigned_athlete_ids=["a2"]),
    )
    plan.athletes = [a1, a2]

    titles_a = {ex.title for ex in exercises_for_athlete(plan, "a1")}
    titles_b = {ex.title for ex in exercises_for_athlete(plan, "a2")}

    assert titles_a == {"Для всех", "Только A"}
    assert titles_b == {"Для всех", "Только B"}


def test_legacy_tplan_without_athlete_fields():
    demo = Path(__file__).resolve().parents[1] / "demo" / "personal_recomp_july2026.tplan"
    if not demo.exists():
        return
    data = json.loads(demo.read_text(encoding="utf-8"))
    plan = TrainingPlan.from_dict(data)
    assert plan.athletes == []
    for ex in exercises_for_athlete(plan, "any"):
        assert ex.assigned_to_all is True


def test_plan_add_update_remove_athlete():
    plan = _plan_with_exercises(
        Exercise(title="X", assigned_to_all=False, assigned_athlete_ids=[]),
    )
    a = plan.add_athlete("Иван", "ivan")
    assert a is not None
    assert plan.add_athlete("Пётр", "ivan") is None
    assert plan.update_athlete(a.id, "Иван Петров", "ivan_p")
    assert plan.athlete_by_login("ivan_p").display_name == "Иван Петров"
    ex = plan.annual.macrocycles[0].mesocycles[0].microcycles[0].workouts[0].exercises[0]
    ex.assigned_athlete_ids = [a.id]
    assert plan.remove_athlete(a.id) is True
    assert ex.assigned_athlete_ids == []


def test_workout_assignment_serializes():
    w = Workout(title="W", assigned_to_all=False, assigned_athlete_ids=["x"])
    d = w.to_dict()
    w2 = Workout.from_dict(d)
    assert w2.assigned_to_all is False
    assert w2.assigned_athlete_ids == ["x"]
    plan = TrainingPlan()
    plan.athletes = [AthleteProfile(id="x", login="x")]
    assert w2.visible_to_athlete(plan, "x") is True
    assert w2.visible_to_athlete(plan, "y") is False


def test_add_athlete_to_group_keeps_other_groups():
    plan = _plan_with_exercises()
    g1 = plan.add_athlete_group("Бегуны")
    g2 = plan.add_athlete_group("Метатели")
    a = plan.add_athlete("Ярик", "yarik", group_ids=[g1.id])
    assert plan.add_athlete_to_group(a.id, g2.id)
    assert set(a.group_ids) == {g1.id, g2.id}


def test_exercise_visible_via_athlete_group():
    from core.models import AthleteGroup

    g_long = AthleteGroup(id="g1", title="Длинные")
    g_short = AthleteGroup(id="g2", title="Короткие")
    a1 = AthleteProfile(id="a1", login="a1", group_ids=["g1"])
    a2 = AthleteProfile(id="a2", login="a2", group_ids=["g2"])
    plan = _plan_with_exercises(
        Exercise(title="Общая", assigned_to_all=True),
        Exercise(title="Длинная", assigned_to_all=False, assigned_group_ids=["g1"]),
        Exercise(title="Короткая", assigned_to_all=False, assigned_group_ids=["g2"]),
    )
    plan.athletes = [a1, a2]
    plan.athlete_groups = [g_long, g_short]

    assert {e.title for e in exercises_for_athlete(plan, "a1")} == {"Общая", "Длинная"}
    assert {e.title for e in exercises_for_athlete(plan, "a2")} == {"Общая", "Короткая"}
