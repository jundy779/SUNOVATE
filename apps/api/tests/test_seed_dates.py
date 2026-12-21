"""Seed dates follow the calendar in a running demo (DEC-20261218-01)."""

from dataclasses import fields
from datetime import date, datetime, timedelta

from sunovate_api.context import build_runtime
from sunovate_api.modules.knowledge import review_state
from sunovate_api.store.dataset import REFERENCE_DATE, SEED_TIME, build_dataset, sid
from sunovate_api.store.records import KnowledgeEntry
from sunovate_api.testing import make_settings


def _dates(ds: object) -> list[date]:
    found: list[date] = []
    for group in fields(ds):  # type: ignore[arg-type]
        for record in getattr(ds, group.name):
            for item in getattr(record, "__dataclass_fields__", {}):
                value = getattr(record, item)
                if isinstance(value, date):
                    found.append(value)
    return found


def test_reference_anchor_keeps_the_fixed_dataset() -> None:
    assert _dates(build_dataset(REFERENCE_DATE)) == _dates(build_dataset())


def test_every_date_moves_by_the_same_number_of_days() -> None:
    anchor = date(2026, 12, 28)
    delta = anchor - REFERENCE_DATE
    base, moved = _dates(build_dataset()), _dates(build_dataset(anchor))
    assert len(base) == len(moved) > 50
    assert all(after - before == delta for before, after in zip(base, moved, strict=True))


def test_mix_of_states_is_the_same_on_any_demo_day() -> None:
    for anchor in (REFERENCE_DATE, date(2026, 12, 28), date(2027, 3, 1)):
        ds = build_dataset(anchor)
        task_due = sorted((t.due_date - anchor).days for t in ds.tasks if t.due_date)
        assert task_due == sorted(
            (t.due_date - REFERENCE_DATE).days for t in build_dataset().tasks if t.due_date
        )
        states = {k.id: review_state(k, anchor) for k in ds.knowledge}
        assert states[sid("knowledge:K2")] == "OVERDUE"
        assert states[sid("knowledge:K5")] == "DUE_SOON"
        assert states[sid("knowledge:K1")] == "OVERDUE"
        stamp = next(k for k in ds.knowledge if k.id == sid("knowledge:K1")).created_at
        assert isinstance(stamp, datetime)
        assert stamp - SEED_TIME == timedelta(days=(anchor - REFERENCE_DATE).days)


def test_running_simulated_runtime_anchors_on_its_clock() -> None:
    today = date(2026, 12, 28)
    runtime = build_runtime(make_settings(data_backend="simulated"), clock=lambda: today)
    store = runtime.backend.store  # type: ignore[attr-defined]
    k2 = store.get_governed(KnowledgeEntry, sid("knowledge:K2"))
    assert k2 is not None
    assert k2.next_review_date == date(2026, 9, 30) + (today - REFERENCE_DATE)
