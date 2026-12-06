"""交易评价：成交后互评、唯一性、参与方校验、评分边界。"""

from app.models import Review


def test_buyer_can_review_completed_order(client, login, app, completed_order):
    login('buyer01')
    resp = client.post('/book/3/review',
                       data={'order_id': completed_order, 'rating': 5,
                             'content': '书和描述一致，交易很准时'},
                       follow_redirects=True)
    assert '评价已提交' in resp.get_data(as_text=True)
    with app.app_context():
        review = Review.query.filter_by(order_id=completed_order).first()
        assert review.rating == 5
        assert review.from_user_id == 2 and review.to_user_id == 1


def test_duplicate_review_is_rejected(client, login, app, completed_order):
    login('buyer01')
    data = {'order_id': completed_order, 'rating': 4, 'content': '不错'}
    client.post('/book/3/review', data=data, follow_redirects=True)
    resp = client.post('/book/3/review', data=data, follow_redirects=True)
    assert '已经评价过' in resp.get_data(as_text=True)
    with app.app_context():
        assert Review.query.filter_by(order_id=completed_order).count() == 1


def test_non_participant_cannot_review(client, login, app, completed_order):
    login('passerby01')
    resp = client.post('/book/3/review',
                       data={'order_id': completed_order, 'rating': 5},
                       follow_redirects=True)
    assert '无权评价' in resp.get_data(as_text=True)
    with app.app_context():
        assert Review.query.count() == 0


def test_pending_order_cannot_be_reviewed(client, login, app, make_order):
    order_id = make_order(book_id=2, status='pending')
    login('buyer01')
    resp = client.post('/book/2/review',
                       data={'order_id': order_id, 'rating': 5},
                       follow_redirects=True)
    assert '订单成交后才能评价' in resp.get_data(as_text=True)


def test_rating_out_of_range_is_rejected(client, login, app, completed_order):
    login('buyer01')
    resp = client.post('/book/3/review',
                       data={'order_id': completed_order, 'rating': 6},
                       follow_redirects=True)
    assert '评分必须在 1 到 5 之间' in resp.get_data(as_text=True)
    with app.app_context():
        assert Review.query.count() == 0
