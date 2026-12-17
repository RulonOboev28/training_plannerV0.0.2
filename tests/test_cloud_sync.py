import json
from unittest.mock import MagicMock, patch

from core.cloud_sync import coach_login, fetch_roster_sync, normalize_server_url


def test_normalize_server_url():
    assert normalize_server_url("http://127.0.0.1:8000/") == "http://127.0.0.1:8000"


@patch("core.cloud_sync.urllib.request.urlopen")
def test_coach_login(mock_urlopen):
    body = json.dumps({"access_token": "tok123"}).encode()
    mock_urlopen.return_value.__enter__ = MagicMock(
        return_value=MagicMock(read=MagicMock(return_value=body))
    )
    mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
    assert coach_login("http://localhost:8000", "coach_a", "secret") == "tok123"


@patch("core.cloud_sync.urllib.request.urlopen")
def test_fetch_roster_sync(mock_urlopen):
    payload = {"roster_version": 3, "members": []}
    body = json.dumps(payload).encode()
    mock_urlopen.return_value.__enter__ = MagicMock(
        return_value=MagicMock(read=MagicMock(return_value=body))
    )
    mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
    data = fetch_roster_sync("http://localhost:8000", "tok")
    assert data["roster_version"] == 3
