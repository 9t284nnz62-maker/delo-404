import pytest

from app import create_app
from app.config import Config
from app.extensions import db


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "test.db"

    class TestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret"
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_path}"

    app = create_app(TestConfig)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register_and_login(client, username="detective"):
    return client.post(
        "/auth/register",
        data={
            "username": username,
            "password": "secret123",
            "confirm": "secret123",
        },
        follow_redirects=True,
    )


def test_case_requires_login(client):
    resp = client.get("/case/404")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_full_walkthrough(client):
    resp = register_and_login(client)
    assert resp.status_code == 200

    assert client.get("/case/404").status_code == 200

    for mid in ("m1", "m2", "m3", "m4"):
        resp = client.post(f"/case/404/study/{mid}")
        assert resp.status_code == 302

    for cid in ("p1", "p2", "p3", "p4"):
        resp = client.post(f"/case/404/check/{cid}", follow_redirects=True)
        assert resp.status_code == 200

    resp = client.post(
        "/case/404/compare",
        data={"left": "m4", "right": "m2"},
        follow_redirects=True,
    )
    assert resp.status_code == 200

    resp = client.post(
        "/case/404/search",
        data={
            "zone": "backstage",
            "container": "box",
            "item": "body",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    resp = client.post(
        "/case/404/accuse",
        data={
            "suspect": "vera",
            "motive": "cover_up",
            "method": "meeting",
            "hiding": "backstage_box",
            "evidence": ["m2", "m4", "m5", "m6", "m8"],
        },
        follow_redirects=True,
    )
    assert "РАСКРЫТО".encode("utf-8") in resp.data


def test_wrong_suspect(client):
    register_and_login(client, "detective2")

    for mid in ("m1", "m2", "m3", "m4"):
        client.post(f"/case/404/study/{mid}")

    resp = client.post(
        "/case/404/accuse",
        data={
            "suspect": "maxim",
            "motive": "jealousy",
            "method": "workplace",
            "hiding": "wardrobe",
            "evidence": ["m2", "m4"],
        },
        follow_redirects=True,
    )
    assert "ОШИБКА".encode("utf-8") in resp.data


def test_insufficient_evidence(client):
    register_and_login(client, "detective3")

    for mid in ("m1", "m2", "m3", "m4"):
        client.post(f"/case/404/study/{mid}")

    resp = client.post(
        "/case/404/accuse",
        data={
            "suspect": "vera",
            "motive": "cover_up",
            "method": "meeting",
            "hiding": "backstage_box",
            "evidence": ["m2", "m4"],
        },
        follow_redirects=True,
    )
    assert "НЕДОСТАТОЧНО".encode("utf-8") in resp.data


def test_partial_reconstruction(client):
    register_and_login(client, "detective4")

    for mid in ("m1", "m2", "m3", "m4"):
        client.post(f"/case/404/study/{mid}")

    resp = client.post(
        "/case/404/accuse",
        data={
            "suspect": "vera",
            "motive": "cover_up",
            "method": "meeting",
            "hiding": "wardrobe",
            "evidence": ["m2", "m4", "m5", "m6", "m8"],
        },
        follow_redirects=True,
    )
    assert "ЧАСТИЧНО".encode("utf-8") in resp.data


def test_progress_persists_between_requests(client):
    register_and_login(client, "detective5")

    client.post("/case/404/study/m2")

    client.post("/auth/logout")
    client.post(
        "/auth/login",
        data={"username": "detective5", "password": "secret123"},
        follow_redirects=True,
    )

    resp = client.get("/case/404")
    assert resp.status_code == 200