"""Profile ownership, migration and cross-format recommendation coverage."""
import re

from conftest import csrf, register, select_default_profile, write


def profile_ids(client):
    return re.findall(rb'/profiles/([0-9a-f]{24})/select', client.get('/profiles').data)


def test_profiles_isolate_library_and_reject_other_account(app, member):
    assert write(member, 'POST', '/api/watchlist', {'content_type': 'movie', 'tmdb_id': 1}).status_code == 200
    first = profile_ids(member)[0]
    response = member.post('/profiles', data={'csrf_token': csrf(member, '/profiles'), 'name': 'Second viewer'})
    assert response.location == '/dashboard'
    assert member.get('/api/watchlist').json['data']['results'] == []
    assert member.post(f'/profiles/{first.decode()}/select', data={'csrf_token': csrf(member, '/profiles')}).location == '/dashboard'
    assert len(member.get('/api/watchlist').json['data']['results']) == 1

    other = app.test_client()
    register(other, 'other@example.com')
    assert other.post(f'/profiles/{first.decode()}/select', data={'csrf_token': csrf(other, '/profiles')}).status_code == 404


def test_legacy_activity_migrates_once_to_default_profile(app):
    repo = app.extensions['repo']
    uid = repo.create_user('Legacy', 'legacy@example.com', 'hash')
    repo.db.watchlist.insert_one({'user_id': uid, 'content_type': 'movie', 'tmdb_id': 1})
    first = repo.ensure_default_profile(uid)
    second = repo.ensure_default_profile(uid)
    row = repo.db.watchlist.find_one({'user_id': uid, 'content_type': 'movie'})
    assert first['_id'] == second['_id'] == row['profile_id']


def test_cross_format_feedback_keeps_similar_books_eligible(member):
    assert write(member, 'POST', '/api/watchlist', {'content_type': 'movie', 'tmdb_id': 1}).status_code == 200
    before = member.get('/api/recommendations?kind=book').json['data']
    assert any(row['content_type'] == 'book' and row['title'] == 'The Listening Planet' for row in before)
    assert member.post('/api/feedback/movie/1', json={'sentiment': 'less'},
                       headers={'X-CSRFToken': csrf(member, '/dashboard')}).status_code == 200
    after = member.get('/api/recommendations?kind=book').json['data']
    assert any(row['content_type'] == 'book' and row['title'] == 'The Listening Planet' for row in after)
