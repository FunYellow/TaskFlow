import pytest
from fastapi.testclient import TestClient

from main import create_app

URL = "/api/tasks"
DATA = {"title": "  Проба  ", "category_id": 1}


@pytest.fixture
def client(tmp_path):
    """Каждый случай получает собственную базу на диске."""
    with TestClient(create_app(tmp_path / "unit.db")) as session:
        yield session


def add(client):
    response = client.post(URL, json=DATA)
    assert response.status_code == 201
    return URL + "/" + str(response.json()["id"])


def test_create_read(client):
    item = client.get(add(client)).json()
    assert item["title"] == "Проба" and item["status"] == "План"
    assert item["due"] is None and item["priority"] == "Средний"


def test_replace(client):
    path = add(client)
    data = dict(title="Макет", category_id=2, priority="Высокий", due="2028-02-29")
    assert client.put(path, json=data).status_code == 200
    assert client.get(path).json() == dict(data, id=int(path.split("/")[-1]), status="План")


def test_status(client):
    path = add(client)
    old = client.get(path).json()
    assert client.patch(path, json={"status": "Готово"}).status_code == 200
    assert client.get(path).json() == dict(old, status="Готово")


def test_delete(client):
    path = add(client)
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_filter(client):
    add(client)
    params = dict(q="ПРОБ", category_id=1, priority="Средний", status="План")
    assert len(client.get(URL, params=params).json()) == 1
    for name, value in dict(q="абв", category_id=2, priority="Низкий", status="Готово").items():
        assert client.get(URL, params={**params, name: value}).json() == []


@pytest.mark.parametrize("bad", [
    {"title": "   "}, {"title": "а" * 101}, {"category_id": 999},
    {"category_id": 0}, {"due": "2025-02-29"}, {"priority": "!"}, {"status": "?"}, {"id": 1}
])
def test_invalid(client, bad):
    before = client.get(URL).json()
    assert client.post(URL, json={**DATA, **bad}).status_code == 422
    assert client.get(URL).json() == before


@pytest.mark.parametrize("method,body", [
    ("GET", None), ("PUT", DATA), ("PATCH", {"status": "План"}), ("DELETE", None)
])
def test_missing(client, method, body):
    assert client.request(method, URL + "/999", json=body).status_code == 404


def test_literal(client):
    text = "'; DROP TABLE tasks; -- %_"
    client.post(URL, json=dict(DATA, title=text))
    assert [t["title"] for t in client.get(URL, params={"q": "%_"}).json()] == [text]


def test_restart(tmp_path):
    path = tmp_path / "restart.db"
    with TestClient(create_app(path)) as first:
        url = add(first)
        rows = first.get(URL).json()
    with TestClient(create_app(path)) as second:
        assert second.get(url).json()["title"] == "Проба"
        assert second.get(URL).json() == rows
