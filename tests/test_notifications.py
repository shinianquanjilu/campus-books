"""站内通知：下单、成交、取消三个事件的落库与已读状态。"""

from app.models import Notification, Order


def test_seller_gets_notice_after_order(client, login, app):
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)
    with app.app_context():
        notice = Notification.query.filter_by(user_id=1, kind='order').first()
        assert notice is not None
        assert '收到新的预订' in notice.title
        assert notice.is_read is False


def test_buyer_gets_notice_after_confirm(client, login, app):
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)

    client.post('/logout')
    login('seller01')
    with app.app_context():
        order_id = Order.query.filter_by(book_id=1).first().id
    client.post('/order/%d/confirm' % order_id, follow_redirects=True)

    with app.app_context():
        notice = Notification.query.filter_by(user_id=2, title='订单已成交').first()
        assert notice is not None
        assert '别忘了评价' in notice.content


def test_notice_goes_to_the_other_side_on_cancel(client, login, app):
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)

    client.post('/logout')
    login('seller01')
    with app.app_context():
        order_id = Order.query.filter_by(book_id=1).first().id
    client.post('/order/%d/cancel' % order_id, follow_redirects=True)

    with app.app_context():
        notice = Notification.query.filter_by(user_id=2, title='订单已取消').first()
        assert notice is not None


def test_mark_all_read(client, login, app):
    login('buyer01')
    client.post('/order/create/1', follow_redirects=True)

    client.post('/logout')
    login('seller01')
    resp = client.post('/notifications/read-all', follow_redirects=True)
    assert '已全部标记为已读' in resp.get_data(as_text=True)
    with app.app_context():
        assert Notification.query.filter_by(user_id=1, is_read=False).count() == 0
