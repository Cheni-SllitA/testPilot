"""Persist (webpage, report) pairs as training data for the GRU score predictor.

Every completed /api/ai/generate run is saved here so apps/GRU/train.py has a
growing dataset to learn from: the raw HTML that was tested, and the score/
report that testing produced for it. This is a best-effort side effect — a
disk error here must never break the main request.
"""

import logging
from pathlib import Path

from app.schemas.report_schema import RunTestsResponse

logger = logging.getLogger(__name__)

# apps/backend/app/services/gru_data_service.py -> apps/GRU
GRU_DIR = Path(__file__).resolve().parents[3] / "GRU"
WEBPAGES_DIR = GRU_DIR / "webpages"
RESULTS_DIR = GRU_DIR / "testresults"


def save_gru_sample(html: str, report: RunTestsResponse) -> None:
    """Save the tested page's HTML and its final report, keyed by report_id."""
    try:
        WEBPAGES_DIR.mkdir(parents=True, exist_ok=True)
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)

        (WEBPAGES_DIR / f"{report.report_id}.html").write_text(html, encoding="utf-8")
        (RESULTS_DIR / f"{report.report_id}.json").write_text(
            report.model_dump_json(indent=2), encoding="utf-8"
        )
    except OSError:
        logger.exception("Failed to save GRU training sample for report %s", report.report_id)
