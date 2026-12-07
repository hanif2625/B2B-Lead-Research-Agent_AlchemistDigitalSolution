"""Runs the static frontend/backend contract checker as a test."""
from scripts import check_contract


def test_frontend_backend_contract():
    assert check_contract.main() == 0, "\n".join(check_contract.failures)
