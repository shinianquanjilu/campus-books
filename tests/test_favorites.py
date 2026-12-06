"""收藏：登录校验、切换幂等、列表展示、已删除图书不出现。"""

from app.models import Book, Favorite


def test_login_required(client):
    resp = client.post('/favorite/1/toggle')
    assert resp.status_code == 302
    assert '/login' in resp.headers['Location']


def test_toggle_adds_favorite(client, login, app):
    login('buyer01')
    resp = client.post('/favorite/1/toggle', follow_redirects=True)
    assert '已加入收藏' in resp.get_data(as_text=True)
    with app.app_context():
        assert Favorite.query.filter_by(user_id=2, book_id=1).count() == 1


def test_toggle_twice_removes_favorite(client, login, app):
    login('buyer01')
    client.post('/favorite/1/toggle', follow_redirects=True)
    resp = client.post('/favorite/1/toggle', follow_redirects=True)
    assert '已取消收藏' in resp.get_data(as_text=True)
    with app.app_context():
        assert Favorite.query.count() == 0


def test_favorite_list_shows_book(client, login):
    login('buyer01')
    client.post('/favorite/1/toggle', follow_redirects=True)
    page = client.get('/favorites').get_data(as_text=True)
    assert '数据结构（C 语言版）' in page


def test_favorite_is_unique_per_user(client, login, app):
    """重复收藏同一本书不应产生重复记录（数据库唯一约束兜底）。"""
    login('buyer01')
    client.post('/favorite/1/toggle', follow_redirects=True)
    client.post('/favorite/1/toggle', follow_redirects=True)
    client.post('/favorite/1/toggle', follow_redirects=True)
    with app.app_context():
        assert Favorite.query.filter_by(user_id=2, book_id=1).count() == 1


def test_deleted_book_not_in_favorites(client, login, app):
    login('buyer01')
    client.post('/favorite/1/toggle', follow_redirects=True)

    client.post('/logout')
    login('seller01')
    client.post('/book/1/delete', follow_redirects=True)

    client.post('/logout')
    login('buyer01')
    page = client.get('/favorites').get_data(as_text=True)
    assert '数据结构（C 语言版）' not in page
    with app.app_context():
        assert Book.query.get(1).deleted_at is not None
