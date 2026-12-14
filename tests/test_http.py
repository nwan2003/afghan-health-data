import pytest

from afghan_health_data._http import DownloadError
from conftest import FakeResponse, Seq, make_client


def test_cache_means_one_network_request(tmp_path):
    client, session = make_client([("x.test", {"a": 1})], tmp_path)
    assert client.get_json("https://x.test/a") == {"a": 1}
    assert client.get_json("https://x.test/a") == {"a": 1}
    assert len(session.calls) == 1


def test_retries_on_503_then_succeeds(tmp_path):
    routes = [("x.test", Seq([FakeResponse(503), {"ok": True}]))]
    client, session = make_client(routes, tmp_path)
    assert client.get_json("https://x.test/a") == {"ok": True}
    assert len(session.calls) == 2


def test_404_is_not_retried(tmp_path):
    client, session = make_client([("x.test", FakeResponse(404))], tmp_path)
    with pytest.raises(DownloadError, match="404"):
        client.get_bytes("https://x.test/a")
    assert len(session.calls) == 1


def test_gives_up_after_max_retries(tmp_path):
    client, session = make_client([("x.test", FakeResponse(500))], tmp_path, max_retries=2)
    with pytest.raises(DownloadError, match="Giving up"):
        client.get_bytes("https://x.test/a")
    assert len(session.calls) == 3
