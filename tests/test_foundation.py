import pytest
from pydantic import ValidationError

from andon.config import Settings
from andon.models import Event, Hunk


def test_mock_defaults_and_environment(monkeypatch):
    monkeypatch.setenv("ANDON_POPULATION", "17")
    settings = Settings(_env_file=None)
    assert settings.inference_mode == "mock"
    assert settings.generations == 3
    assert settings.population == 17


def test_event_round_trip():
    event = Event(ts="2026-12-15T01:00:00Z", run_id="r_01", seq=1, type="run.started")
    assert Event.model_validate_json(event.model_dump_json()) == event


def test_invalid_hunk_range():
    with pytest.raises(ValidationError):
        Hunk(file="example.py", start=3, end=2, text="")
