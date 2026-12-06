"""软删除：书市隐藏、详情 404、历史订单仍可读。"""

import datetime

from app.models import Book, Order


def test_deleted_book_disappears_from_market(client, login, app):
    login('seller01')
    resp = client.post('/book/1/delete', follow_redirects=True)
    assert '图书已删除' in resp.get_data(as_text=True)

    page = client.get('/').get_data(as_text=True)
    assert '数据结构（C 语言版）' not in page
    with app.app_context():
        book = Book.query.get(1)
        assert book is not None
        assert book.deleted_at is not None


def test_deleted_book_detail_returns_404(client, login):
    login('seller01')
    client.post('/book/1/delete', follow_redirects=True)
    client.post('/logout')
    resp = client.get('/book/1')
    assert resp.status_code == 404


def test_history_order_survives_delete(client, login, app, completed_order):
    """图书删除后，买卖双方在订单列表里仍能看到书名与金额。"""
    login('seller01')
    client.post('/book/3/delete', follow_redirects=True)

    client.post('/logout')
    login('buyer01')
    page = client.get('/orders/bought').get_data(as_text=True)
    assert '活着' in page
    assert '15.00' in page
    with app.app_context():
        order = Order.query.get(completed_order)
        assert order.book_title == '活着'
        assert order.book_price == 15.0
