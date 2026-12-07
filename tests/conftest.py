"""Gemeinsame Fixtures für die Tests."""
import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Custom-Integrationen in allen Tests laden lassen."""
    yield
