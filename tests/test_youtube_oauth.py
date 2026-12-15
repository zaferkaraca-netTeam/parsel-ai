import pytest

from app.services import youtube_oauth


def test_signed_state_roundtrip_and_tamper(monkeypatch):
    monkeypatch.setattr(youtube_oauth, "STATE_SECRET", "test-state-secret")
    state = youtube_oauth.sign_state("admin")
    assert youtube_oauth.verify_state(state) == "admin"
    with pytest.raises(RuntimeError):
        youtube_oauth.verify_state(state + "x")


def test_authorization_url_contains_redirect_and_offline_access(monkeypatch):
    monkeypatch.setattr(youtube_oauth, "CLIENT_ID", "client")
    monkeypatch.setattr(youtube_oauth, "CLIENT_SECRET", "secret")
    monkeypatch.setattr(youtube_oauth, "REDIRECT_URI", "https://parsel.zk.net.tr/profile/youtube/callback")
    monkeypatch.setattr(youtube_oauth, "STATE_SECRET", "state")
    url = youtube_oauth.authorization_url("signed-state")
    assert "redirect_uri=https%3A%2F%2Fparsel.zk.net.tr%2Fprofile%2Fyoutube%2Fcallback" in url
    assert "access_type=offline" in url
    assert "youtube.force-ssl" in url
