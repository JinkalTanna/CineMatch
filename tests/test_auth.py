from werkzeug.security import check_password_hash

from conftest import PASSWORD, csrf, register, select_default_profile


def test_register_hash_and_duplicate(app, client):
    response = register(client, "Reader@Example.com")
    assert response.status_code == 302
    assert response.location == "/profiles"
    accounts = app.extensions["repo"].db.users
    doc = accounts.find_one()
    assert doc["email"] == "reader@example.com"
    assert doc["password_hash"] != PASSWORD and check_password_hash(doc["password_hash"], PASSWORD)
    other = app.test_client()
    assert b"Unable to register" in register(other).data
    assert accounts.count_documents({}) == 1


def test_invalid_registration_and_confirmation(client):
    response = client.post("/register", data={"csrf_token": csrf(client), "full_name": "A",
                           "email": "broken", "password": "short", "confirm": "other"})
    assert b"Invalid email address" in response.data
    assert b"Field must be equal to password" in response.data


def test_login_with_remember_redirects_to_dashboard(app, client):
    assert register(client).status_code == 302
    second = app.test_client()
    fields = dict(csrf_token=csrf(second), email="reader@example.com", password=PASSWORD, remember="y")
    assert b"Email or password is incorrect" in second.post("/login", data={**fields, "password": "wrong"}).data
    response = second.post("/login?next=/profile", data=fields)
    assert response.location == "/profiles"
    assert any("remember_token=" in header and "HttpOnly" in header
               for header in response.headers.getlist("Set-Cookie"))


def test_logout_returns_to_sign_in(client):
    register(client)
    response = client.post("/logout", data={"csrf_token": csrf(client, "/dashboard")})
    assert response.status_code == 302
    assert response.location == "/login"
    assert client.get("/").location == "/login"


def test_password_change_revokes_other_session(app, member):
    other = app.test_client()
    other.post("/login", data=dict(csrf_token=csrf(other), email="reader@example.com", password=PASSWORD))
    assert other.get("/profile").status_code == 200
    new = "a-different-test-password"
    result = member.post("/change-password", data=dict(csrf_token=csrf(member), current=PASSWORD,
                                                      password=new, confirm=new))
    assert result.location == "/login"
    assert other.get("/profile").status_code == 302
    result = other.post("/login", data=dict(csrf_token=csrf(other), email="reader@example.com",
                                           password=new))
    assert result.location == "/profiles"


def test_account_delete_cleans_personal_records(app, member):
    member.post("/onboarding", data=dict(csrf_token=csrf(member), favourite_genres="Drama"))
    assert member.post("/account/delete", data=dict(csrf_token=csrf(member),
                                                    password=PASSWORD, confirm="no")).status_code == 400
    response = member.post("/account/delete", data=dict(csrf_token=csrf(member),
                                                       password=PASSWORD, confirm="DELETE"))
    assert response.status_code == 302
    assert app.extensions["repo"].db.users.count_documents({}) == 0
    assert app.extensions["repo"].db.preferences.count_documents({}) == 0
    assert member.get("/profile").status_code == 302


def test_auth_limit(monkeypatch):
    from app import create_app

    app = create_app(dict(APP_ENV="testing", DEMO_MODE=True, RATELIMIT_ENABLED=True))
    client = app.test_client()
    token = csrf(client)
    for _ in range(8):
        assert client.post("/login", data={"csrf_token": token}).status_code == 200
    assert client.post("/login", data={"csrf_token": token}).status_code == 429
