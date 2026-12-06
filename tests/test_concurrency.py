"""并发预订：条件更新保证同一本书只有一个请求能成功占位。"""

from app.models import Book, Order


def test_first_request_reserves_book(client, login, app):
    login('buyer01')
    resp = client.post('/order/create/1', data={'remark': '周三下午图书馆门口'},
                       follow_redirects=True)
    assert '预订成功' in resp.get_data(as_text=True)
    with app.app_context():
        assert Book.query.get(1).status == 'reserved'
        order = Order.query.filter_by(book_id=1).first()
        assert order.status == 'pending'
        assert order.book_title == '数据结构（C 语言版）'


def test_second_request_is_rejected(client, login, app):
    """同一本书的第二位买家必须失败，且不能产生第二笔订单。"""
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)

    client.post('/logout')
    login('passerby01')
    resp = client.post('/order/create/1', follow_redirects=True)
    text = resp.get_data(as_text=True)
    # 状态检查与条件更新两道防线，命中任一条都算被拦截
    assert ('刚刚被其他同学预订' in text) or ('该图书当前不可购买' in text)
    with app.app_context():
        assert Order.query.filter_by(book_id=1).count() == 1


def test_cancel_brings_book_back_on_sale(client, login, app):
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)
    with app.app_context():
        order_id = Order.query.filter_by(book_id=1).first().id

    client.post('/order/%d/cancel' % order_id, follow_redirects=True)
    with app.app_context():
        assert Book.query.get(1).status == 'on_sale'
        assert Order.query.get(order_id).status == 'cancelled'
