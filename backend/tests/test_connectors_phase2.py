import pytest

from app.connectors.base import PlatformConnector, get_connector, registered_platforms


@pytest.mark.parametrize("platform", ["instagram", "twitter", "reddit"])
def test_registered(platform):
    import app.connectors  # noqa: F401

    assert platform in registered_platforms()
    conn = get_connector(platform)
    assert isinstance(conn, PlatformConnector)
    assert conn.platform == platform
