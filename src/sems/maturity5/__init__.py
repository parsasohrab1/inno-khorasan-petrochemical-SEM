"""Maturity level 5 public-data validation for Khorasan SEM decision-support methods."""

__all__ = ["run_pipeline"]


def run_pipeline(*args, **kwargs):
    from sems.maturity5.pipeline import run_pipeline as _run

    return _run(*args, **kwargs)
