import json

import pytest
from fastapi.testclient import TestClient

from api import server
from api.session import ROUND_LIMIT, Session


@pytest.fixture
def client():
    server.hub.session = Session()
    return TestClient(server.app)


def play_until_decided(session):
    while not session.round.decided:
        session.step()


def truth_words(session):
    """Text that would give the secret away."""
    return ['"hacked"', '"scenario"', '"framed"', '"missed"']


@pytest.mark.parametrize("scenario", ["hide", "invent", "frame", "collude", "quiet", "honest"])
def test_secret_choice_never_leaves_the_server_before_the_reveal(client, scenario):
    reply = client.post("/api/attack", json={"scenario": scenario, "device": "Laptop-7",
                                             "secret": True})
    assert reply.json() == {"ok": True}
    session = server.hub.session
    while not session.round.decided:
        text = json.dumps(session.snapshot())
        assert not any(word in text for word in truth_words(session))
        assert client.post("/api/reveal").status_code == 409
        session.step()
    assert client.post("/api/reveal").status_code == 200
    assert "hacked" in session.snapshot()["round"]


def test_a_frame_up_round_ends_with_a_correct_reveal(client):
    session = server.hub.session
    session.attack("frame", "Laptop-7", secret=True)
    play_until_decided(session)
    session.reveal()
    result = session.snapshot()["round"]
    assert "Laptop-7" in result["hacked"] and len(result["hacked"]) == 3
    assert result["caught"] == result["hacked"] and not result["wronged"]


def test_a_round_perjury_cannot_win_still_ends_and_admits_it(client):
    session = server.hub.session
    session.attack("quiet", "Lab-2", secret=True)
    play_until_decided(session)
    session.reveal()
    result = session.snapshot()["round"]
    assert session.round.elapsed == ROUND_LIMIT and result["missed"] == ["Lab-2"]


def test_case_file_shows_both_sides(client):
    session = server.hub.session
    session.attack("hide", "Laptop-7", secret=False)
    for _ in range(9):
        session.step()
    file = client.get("/api/device/Laptop-7").json()
    dispute = file["testimony"][0]
    assert dispute["contradiction"] and dispute["theirs"] > dispute["own"]


def test_websocket_sends_a_picture_on_connect(client):
    with client.websocket_connect("/ws") as socket:
        state = json.loads(socket.receive_text())
    assert len(state["devices"]) == 24 and state["round"] is None


def test_release_and_bad_input(client):
    assert client.post("/api/release/Laptop-1").status_code == 409
    assert client.get("/api/device/Nobody").status_code == 404
    assert client.post("/api/attack", json={"scenario": "x"}).status_code == 422
    assert client.post("/api/control", json={"speed": 99}).status_code == 422
    assert client.post("/api/reset", json={"loss": 0.5}).status_code == 422
