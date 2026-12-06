"""订单模块：下单、我买到的、我卖出的、订单详情、确认成交、取消订单。

下单是并发敏感路径：先用条件更新把图书从 on_sale 原子地推进到 reserved，
只有影响行数为 1 的那个请求才能继续创建订单；其余请求直接失败提示重选。
"""

import datetime
import random

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session)

from app.extensions import db
from app.models import Book, Order, Notification
from app.utils import login_required, current_user_id

orders_bp = Blueprint('orders', __name__)

RESERVE_SQL = "UPDATE books SET status = 'reserved' WHERE id = :book_id AND status = 'on_sale'"
RELEASE_SQL = "UPDATE books SET status = 'on_sale' WHERE id = :book_id AND status = 'reserved'"


def _generate_order_no():
    """订单号：CB + 年月日时分秒 + 3 位随机数。"""
    return 'CB%s%03d' % (datetime.datetime.now().strftime('%Y%m%d%H%M%S'),
                         random.randint(0, 999))


def _notify(user_id, kind, title, content, link=None):
    """写一条站内通知，随当前事务一起提交。"""
    db.session.add(Notification(user_id=user_id, kind=kind, title=title,
                                content=content, link=link))


@orders_bp.route('/order/create/<int:book_id>', methods=['POST'])
@login_required
def create(book_id):
    book = Book.query.get_or_404(book_id)
    user_id = current_user_id()

    if book.deleted_at is not None:
        flash('该图书已被卖家删除', 'error')
        return redirect(url_for('books.index'))
    if book.seller_id == user_id:
        flash('不能购买自己发布的图书', 'warning')
        return redirect(url_for('books.detail', book_id=book.id))
    if book.status != 'on_sale':
        flash('该图书当前不可购买', 'warning')
        return redirect(url_for('books.detail', book_id=book.id))

    # 条件更新：并发下只有一个请求能把 on_sale 改成 reserved
    result = db.session.execute(db.text(RESERVE_SQL), {'book_id': book.id})
    if result.rowcount != 1:
        db.session.rollback()
        flash('这本书刚刚被其他同学预订了，看看别的吧', 'warning')
        return redirect(url_for('books.detail', book_id=book.id))

    order = Order(
        order_no=_generate_order_no(),
        book_id=book.id,
        buyer_id=user_id,
        seller_id=book.seller_id,
        amount=book.price,
        status='pending',
        remark=(request.form.get('remark') or '').strip() or None,
        book_title=book.title,
        book_price=book.price,
        seller_nickname=book.seller.nickname,
    )
    db.session.add(order)
    _notify(book.seller_id, 'order', '收到新的预订',
            '《%s》被预订，请在“我卖出的”中联系买家' % book.title,
            url_for('orders.sold'))

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        flash('下单失败，请稍后重试', 'error')
        return redirect(url_for('books.detail', book_id=book.id))

    flash('预订成功，请尽快与卖家联系', 'success')
    return redirect(url_for('orders.bought'))


@orders_bp.route('/orders/bought')
@login_required
def bought():
    orders = (Order.query.filter_by(buyer_id=current_user_id())
              .order_by(Order.created_at.desc()).all())
    reviewed = _reviewed_order_ids(orders, current_user_id())
    return render_template('orders_bought.html', orders=orders, reviewed=reviewed)


@orders_bp.route('/orders/sold')
@login_required
def sold():
    orders = (Order.query.filter_by(seller_id=current_user_id())
              .order_by(Order.created_at.desc()).all())
    reviewed = _reviewed_order_ids(orders, current_user_id())
    return render_template('orders_sold.html', orders=orders, reviewed=reviewed)


def _reviewed_order_ids(orders, user_id):
    """本次列表里当前用户已评价过的订单 id 集合，用于隐藏“去评价”按钮。"""
    from app.models import Review
    ids = [o.id for o in orders]
    if not ids:
        return set()
    rows = Review.query.filter(Review.from_user_id == user_id,
                               Review.order_id.in_(ids)).all()
    return {r.order_id for r in rows}


@orders_bp.route('/order/<int:order_id>/confirm', methods=['POST'])
@login_required
def confirm(order_id):
    order = Order.query.get_or_404(order_id)
    if order.seller_id != current_user_id():
        flash('只有卖家可以确认成交', 'error')
        return redirect(url_for('orders.sold'))
    if order.status != 'pending':
        flash('当前订单状态不允许确认成交', 'warning')
        return redirect(url_for('orders.sold'))

    order.status = 'completed'
    order.book.status = 'sold'
    _notify(order.buyer_id, 'order', '订单已成交',
            '《%s》的交易已完成，别忘了评价卖家' % order.display_title,
            url_for('orders.bought'))
    db.session.commit()

    flash('已确认成交', 'success')
    return redirect(url_for('orders.sold'))


@orders_bp.route('/order/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel(order_id):
    order = Order.query.get_or_404(order_id)
    user_id = current_user_id()
    if user_id not in (order.buyer_id, order.seller_id):
        flash('无权操作该订单', 'error')
        return redirect(url_for('books.index'))
    if order.status != 'pending':
        flash('该订单当前状态不支持取消', 'warning')
        return redirect(url_for('orders.bought'))

    order.status = 'cancelled'
    # 释放图书：只有仍处于 reserved 时才回到 on_sale
    db.session.execute(db.text(RELEASE_SQL), {'book_id': order.book_id})

    other = order.seller_id if user_id == order.buyer_id else order.buyer_id
    _notify(other, 'order', '订单已取消',
            '《%s》的订单已被对方取消' % order.display_title,
            url_for('orders.bought') if other == order.buyer_id else url_for('orders.sold'))
    db.session.commit()

    flash('订单已取消', 'success')
    return redirect(url_for('orders.bought') if user_id == order.buyer_id
                    else url_for('orders.sold'))
