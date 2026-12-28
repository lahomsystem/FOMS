"""Regression tests for SQLite local-startup compatibility."""

from sqlalchemy import create_engine, inspect

from wdcalculator_models import Estimate, EstimateHistory, WDCalculatorBase


def test_wdcalculator_estimate_tables_create_on_sqlite() -> None:
    """WDCalculator tables should create on SQLite without JSONB compiler errors."""
    engine = create_engine("sqlite:///:memory:")

    WDCalculatorBase.metadata.create_all(
        bind=engine,
        tables=[Estimate.__table__, EstimateHistory.__table__],
    )

    inspector = inspect(engine)
    estimate_columns = {column["name"] for column in inspector.get_columns("estimates")}
    history_columns = {
        column["name"] for column in inspector.get_columns("estimate_histories")
    }

    assert "estimate_data" in estimate_columns
    assert "estimate_data" in history_columns
