"""评价模块：评价表单、提交评价、某用户的评价列表。"""

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash)

from app.extensions import db
from app.models import Order, Review, User
from app.utils import login_required, current_user_id

reviews_bp = Blueprint('reviews', __name__)


def _load_order(order_id):
    """取出订单并校验当前用户是参与方，否则返回 (None, 错误响应)。"""
    order = Order.query.get_or_404(order_id)
    if current_user_id() not in (order.buyer_id, order.seller_id):
        flash('无权评价该订单', 'error')
        return None, redirect(url_for('books.index'))
    return order, None


@reviews_bp.route('/review/order/<int:order_id>')
@login_required
def form(order_id):
    order, resp = _load_order(order_id)
    if resp:
        return resp
    if order.status != 'completed':
        flash('订单成交后才能评价', 'warning')
        return redirect(url_for('orders.bought'))

    exists = Review.query.filter_by(order_id=order.id,
                                    from_user_id=current_user_id()).first()
    if exists:
        flash('你已经评价过这笔订单', 'info')
        return redirect(url_for('reviews.for_user', user_id=exists.to_user_id))

    target = order.seller if current_user_id() == order.buyer_id else order.buyer
    return render_template('review_form.html', order=order, target=target)


@reviews_bp.route('/book/<int:book_id>/review', methods=['POST'])
@login_required
def create(book_id):
    order_id = request.form.get('order_id', type=int)
    rating = request.form.get('rating', type=int)
    content = (request.form.get('content') or '').strip()

    order = Order.query.get(order_id) if order_id else None
    if order is None or order.book_id != book_id:
        flash('评价对应的订单不存在', 'error')
        return redirect(url_for('books.index'))

    user_id = current_user_id()
    if user_id not in (order.buyer_id, order.seller_id):
        flash('无权评价该订单', 'error')
        return redirect(url_for('books.index'))
    if order.status != 'completed':
        flash('订单成交后才能评价', 'warning')
        return redirect(url_for('orders.bought'))
    if rating is None or rating < 1 or rating > 5:
        flash('评分必须在 1 到 5 之间', 'error')
        return redirect(url_for('reviews.form', order_id=order.id))
    if len(content) > 200:
        flash('评价内容不能超过 200 字', 'error')
        return redirect(url_for('reviews.form', order_id=order.id))

    exists = Review.query.filter_by(order_id=order.id, from_user_id=user_id).first()
    if exists:
        flash('你已经评价过这笔订单', 'info')
        return redirect(url_for('reviews.for_user', user_id=exists.to_user_id))

    to_user_id = order.seller_id if user_id == order.buyer_id else order.buyer_id
    review = Review(order_id=order.id, book_id=order.book_id,
                    from_user_id=user_id, to_user_id=to_user_id,
                    rating=rating, content=content or None)
    db.session.add(review)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash('评价提交失败，请稍后重试', 'error')
        return redirect(url_for('reviews.form', order_id=order.id))

    flash('评价已提交，感谢反馈', 'success')
    return redirect(url_for('reviews.for_user', user_id=to_user_id))


@reviews_bp.route('/reviews/<int:user_id>')
def for_user(user_id):
    user = User.query.get_or_404(user_id)
    reviews = (Review.query.filter_by(to_user_id=user_id)
               .order_by(Review.created_at.desc()).all())
    average = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None
    return render_template('reviews.html', target=user, reviews=reviews,
                           average=average)
