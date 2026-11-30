"""订单模块：下单、我买到的、我卖出的、确认成交、取消订单。"""

import datetime
import random

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session)

from app.extensions import db
from app.models import Book, Order, User
from app.utils import login_required, current_user_id

orders_bp = Blueprint('orders', __name__)


def _generate_order_no():
    stamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    return 'CB%s%03d' % (stamp, random.randint(0, 999))


@orders_bp.route('/order/create/<int:book_id>', methods=['POST'])
@login_required
def create(book_id):
    book = Book.query.get_or_404(book_id)
    buyer_id = current_user_id()

    if book.seller_id == buyer_id:
        flash('不能购买自己发布的图书', 'error')
        return redirect(url_for('books.detail', book_id=book.id))
    if book.status != 'on_sale':
        flash('该图书当前不可购买', 'warning')
        return redirect(url_for('books.detail', book_id=book.id))

    remark = (request.form.get('remark') or '').strip() or None
    order = Order(
        order_no=_generate_order_no(),
        book_id=book.id,
        buyer_id=buyer_id,
        seller_id=book.seller_id,
        amount=book.price,
        status='pending',
        remark=remark,
    )
    book.status = 'reserved'
    db.session.add(order)
    db.session.commit()

    flash('下单成功，请与卖家约定线下交易时间与地点', 'success')
    return redirect(url_for('orders.bought'))


@orders_bp.route('/orders/bought')
@login_required
def bought():
    orders = (Order.query.filter_by(buyer_id=current_user_id())
              .order_by(Order.created_at.desc()).all())
    return render_template('orders_bought.html', orders=orders)


@orders_bp.route('/orders/sold')
@login_required
def sold():
    orders = (Order.query.filter_by(seller_id=current_user_id())
              .order_by(Order.created_at.desc()).all())
    return render_template('orders_sold.html', orders=orders)


@orders_bp.route('/order/<int:order_id>/confirm', methods=['POST'])
@login_required
def confirm(order_id):
    """卖家确认成交：订单置为已完成，图书置为已售出。"""
    order = Order.query.get_or_404(order_id)
    if order.seller_id != current_user_id():
        flash('只有卖家可以确认成交', 'error')
        return redirect(url_for('orders.sold'))
    if order.status != 'pending':
        flash('该订单当前状态不支持确认成交', 'warning')
        return redirect(url_for('orders.sold'))

    order.status = 'completed'
    order.book.status = 'sold'
    db.session.commit()

    flash('订单已确认成交', 'success')
    return redirect(url_for('orders.sold'))


@orders_bp.route('/order/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel(order_id):
    """买卖任一方在待确认状态下均可取消，图书回到在售。"""
    order = Order.query.get_or_404(order_id)
    user_id = current_user_id()

    if user_id not in (order.buyer_id, order.seller_id):
        flash('无权操作该订单', 'error')
        return redirect(url_for('books.index'))
    if order.status != 'pending':
        flash('该订单当前状态不支持取消', 'warning')
        return redirect(url_for('orders.bought') if user_id == order.buyer_id
                        else url_for('orders.sold'))

    order.status = 'cancelled'
    if order.book.status == 'reserved':
        order.book.status = 'on_sale'
    db.session.commit()

    flash('订单已取消，图书恢复在售', 'success')
    if user_id == order.buyer_id:
        return redirect(url_for('orders.bought'))
    return redirect(url_for('orders.sold'))
