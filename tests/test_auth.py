"""Integration tests; point DATABASE_URL at a disposable test database."""
import os
import re
from pathlib import Path

import psycopg
import pytest

os.environ.setdefault("TESTING", "1")
os.environ.setdefault("SECRET_KEY", "test-only-secret")

from app import app as flask_app  # noqa: E402


@pytest.fixture()
def client():
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        pytest.skip("Set DATABASE_URL to a disposable PostgreSQL test database.")
    with psycopg.connect(dsn) as connection:
        connection.execute("DROP TABLE IF EXISTS users")
        connection.execute((Path(__file__).parents[1] / "database" / "schema.sql").read_text(encoding="utf-8"))
    flask_app.config.update(TESTING=True, SECRET_KEY="test-only-secret")
    with flask_app.test_client() as test_client:
        yield test_client
    with psycopg.connect(dsn) as connection:
        connection.execute("DROP TABLE IF EXISTS users")


def post_with_csrf(client, url, data):
    page = client.get(url)
    match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
    assert match, "form should include a CSRF token"
    token = match.group(1).decode()
    return client.post(url, data={**data, "csrf_token": token}, follow_redirects=True)


def register(client, name="Avery Lane", email="avery@example.com", password="violet-morning-42"):
    return post_with_csrf(client, "/register", {
        "full_name": name, "email": email, "password": password, "confirm_password": password,
    })


def test_registration_login_dashboard_and_logout(client):
    response = register(client)
    assert b"Your account is ready" in response.data
    response = post_with_csrf(client, "/login", {"email": "avery@example.com", "password": "violet-morning-42"})
    assert response.request.path == "/dashboard"
    assert b"Avery Lane" in response.data
    dashboard = client.get("/dashboard")
    match = re.search(rb'name="csrf_token" value="([^"]+)"', dashboard.data)
    assert match, "dashboard logout form should include a CSRF token"
    response = client.post(
        "/logout",
        data={"csrf_token": match.group(1).decode()},
        follow_redirects=True,
    )
    assert response.request.path == "/login"
    assert client.get("/dashboard").status_code == 302


def test_duplicate_registration_is_rejected(client):
    register(client)
    response = register(client)
    assert b"already exists" in response.data


def test_wrong_password_is_rejected(client):
    register(client)
    response = post_with_csrf(client, "/login", {"email": "avery@example.com", "password": "incorrect-password"})
    assert b"was not recognized" in response.data
    assert client.get("/dashboard").status_code == 302


def test_post_without_csrf_token_is_rejected(client):
    assert client.post("/login", data={"email": "a@example.com", "password": "pass"}).status_code == 400
