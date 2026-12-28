"""Integration tests; point DATABASE_URL at a disposable test database."""
import os
import re
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
import pytest

os.environ.setdefault("TESTING", "1")
os.environ.setdefault("SECRET_KEY", "test-only-secret")

from app import app as flask_app  # noqa: E402


@pytest.fixture()
def client():
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        pytest.skip("Set DATABASE_URL to a disposable PostgreSQL test database.")
    if os.getenv("AUTHSPHERE_TEST_DB_RESET") != "1":
        pytest.fail("Set AUTHSPHERE_TEST_DB_RESET=1 only when DATABASE_URL targets a disposable test database.")
    target_database = conninfo_to_dict(dsn).get("dbname", "")
    if not re.search(r"(?:^|[_-])test(?:[_-]|$)", target_database.lower()):
        pytest.fail("Refusing to run integration tests unless DATABASE_URL targets a database with a separate 'test' name segment.")
    with psycopg.connect(dsn) as connection:
        database_name = connection.execute("SELECT current_database()").fetchone()[0]
        if not re.search(r"(?:^|[_-])test(?:[_-]|$)", database_name.lower()):
            pytest.fail("Refusing to reset a database without a separate 'test' name segment.")
        connection.execute("DROP TABLE IF EXISTS auth_accounts CASCADE")
        connection.execute((Path(__file__).parents[1] / "database" / "schema.sql").read_text(encoding="utf-8"))
    flask_app.config.update(TESTING=True, SECRET_KEY="test-only-secret")
    with flask_app.test_client() as test_client:
        yield test_client
    with psycopg.connect(dsn) as connection:
        connection.execute("DROP TABLE IF EXISTS auth_accounts CASCADE")


def post_with_csrf(client, url, data):
    page = client.get(url)
    match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
    assert match, "form should include a CSRF token"
    token = match.group(1).decode()
    return client.post(url, data={**data, "csrf_token": token}, follow_redirects=True)


def post_without_following_redirects(client, url, data=None):
    page = client.get("/dashboard")
    match = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
    assert match, "authenticated dashboard form should include a CSRF token"
    return client.post(url, data={**(data or {}), "csrf_token": match.group(1).decode()})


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


def test_powerbi_launch_code_is_authenticated_csrf_protected_and_one_use(client):
    assert client.get("/dashboard").status_code == 302
    assert client.post("/powerbi/launch").status_code == 400

    register(client)
    post_with_csrf(client, "/login", {"email": "avery@example.com", "password": "violet-morning-42"})
    response = post_without_following_redirects(client, "/powerbi/launch")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("authsphere://launch?code=")
    launch_code = response.headers["Location"].split("code=", 1)[1]

    redeemed = client.post("/api/powerbi/redeem", json={"code": launch_code})
    assert redeemed.status_code == 200
    assert redeemed.json == {"ok": True}
    replay = client.post("/api/powerbi/redeem", json={"code": launch_code})
    assert replay.status_code == 401


def test_powerbi_launch_code_rejects_missing_malformed_and_expired_codes(client):
    assert client.post("/api/powerbi/redeem", json={}).status_code == 401
    assert client.post("/api/powerbi/redeem", json={"code": "not-a-valid-code"}).status_code == 401

    register(client)
    post_with_csrf(client, "/login", {"email": "avery@example.com", "password": "violet-morning-42"})
    response = post_without_following_redirects(client, "/powerbi/launch")
    launch_code = response.headers["Location"].split("code=", 1)[1]
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        from hashlib import sha256
        digest = sha256(launch_code.encode("ascii")).hexdigest()
        connection.execute(
            "UPDATE powerbi_launch_codes SET expires_at = CURRENT_TIMESTAMP - INTERVAL '1 second' "
            "WHERE code_hash = %s", (digest,),
        )
    assert client.post("/api/powerbi/redeem", json={"code": launch_code}).status_code == 401
