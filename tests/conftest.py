import re

import pytest

from app import create_app

PASSWORD = "portfolio-demo-password"


@pytest.fixture
def app():
    return create_app({"APP_ENV": "testing", "DEMO_MODE": True, "SECRET_KEY": "test-" * 10})


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client, url="/login"):
    return re.search(rb'<meta name="csrf-token" content="([^"]+)"',
                     client.get(url, follow_redirects=True).data)[1].decode()


def register(client, email="reader@example.com", name="Demo Reader"):
    return client.post("/register", data={
        "csrf_token": csrf(client, "/register"), "full_name": name,
        "email": email, "password": PASSWORD, "confirm": PASSWORD,
    })


def select_default_profile(client):
    page = client.get("/profiles")
    ident = re.search(rb'/profiles/([0-9a-f]{24})/select', page.data)[1].decode()
    return client.post(f"/profiles/{ident}/select", data={"csrf_token": csrf(client, "/profiles")})


@pytest.fixture
def member(client):
    assert register(client).location == "/profiles"
    assert select_default_profile(client).location == "/dashboard"
    return client


def write(client, method, url, data=None):
    return client.open(url, method=method, json=data,
                       headers={"X-CSRFToken": csrf(client)})
