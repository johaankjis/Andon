import json

import pytest

from andon.models import InspectionResult, Metrics, Verdict
from andon.receipt import write_receipt


def test_receipt_paths_include_all_metrics_orders_and_uncovered_lines(tmp_path):
    result = InspectionResult(
        run_id="r_test",
        verdict=Verdict.CORD,
        inference_mode="mock",
        metrics=Metrics(attacks=7, killed=3, survived=4, phase_ms={"coverage": 25.5}),
        orders=["Test the refund boundary."],
        uncovered=["refunds.py:8"],
    )
    markdown, structured = write_receipt(tmp_path, result)
    assert markdown == tmp_path / "receipts" / "r_test.md"
    assert structured.with_suffix(".md") == markdown
    assert json.loads(structured.read_text()) == result.model_dump(mode="json")
    text = markdown.read_text()
    assert "| attacks | 7 |" in text
    assert "| cost_usd | Unavailable |" in text
    assert "| coverage | 25.50 |" in text
    assert "Test the refund boundary." in text
    assert "refunds.py:8" in text
    with pytest.raises(ValueError):
        write_receipt(tmp_path, result.model_copy(update={"run_id": "../out"}))
