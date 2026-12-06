"""图书模块：列表与检索、详情、发布、上下架、软删除、我的发布。"""

import datetime

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, current_app, session)

from app.extensions import db
from app.models import Book, User, Order, Favorite, Review
from app.utils import (login_required, current_user_id, save_cover, to_float,
                       thumbnail_name)

books_bp = Blueprint('books', __name__)


def _visible_books():
    """书市与检索只展示未删除的图书。"""
    return Book.query.filter(Book.deleted_at.is_(None))


@books_bp.route('/')
def index():
    """首页兼检索页：支持关键词、分类、成色、价格区间、排序与分页。"""
    page = request.args.get('page', 1, type=int)
    keyword = (request.args.get('q') or '').strip()
    category = (request.args.get('category') or '').strip()
    condition = (request.args.get('condition') or '').strip()
    min_price = to_float(request.args.get('min_price'))
    max_price = to_float(request.args.get('max_price'))
    sort = (request.args.get('sort') or 'new').strip()

    query = _visible_books().filter_by(status='on_sale')

    if keyword:
        like = '%%%s%%' % keyword
        query = query.filter(db.or_(Book.title.ilike(like), Book.author.ilike(like)))
    if category:
        query = query.filter(Book.category == category)
    if condition:
        query = query.filter(Book.condition == condition)
    if min_price is not None:
        query = query.filter(Book.price >= min_price)
    if max_price is not None:
        query = query.filter(Book.price <= max_price)

    if sort == 'price_asc':
        query = query.order_by(Book.price.asc())
    elif sort == 'price_desc':
        query = query.order_by(Book.price.desc())
    else:
        query = query.order_by(Book.created_at.desc())

    pagination = query.paginate(page=page, per_page=current_app.config['PER_PAGE'], error_out=False)

    total_on_sale = _visible_books().filter_by(status='on_sale').count()
    total_users = User.query.count()
    total_deals = Order.query.filter_by(status='completed').count()

    return render_template(
        'index.html',
        pagination=pagination,
        books=pagination.items,
        keyword=keyword,
        category=category,
        condition=condition,
        min_price=request.args.get('min_price', ''),
        max_price=request.args.get('max_price', ''),
        sort=sort,
        stats={'on_sale': total_on_sale, 'users': total_users, 'deals': total_deals},
    )


@books_bp.route('/book/<int:book_id>')
def detail(book_id):
    book = Book.query.get_or_404(book_id)
    if book.deleted_at is not None:
        return render_template('error.html', code=404,
                               message='页面不存在或已被移除'), 404

    book.views = (book.views or 0) + 1
    db.session.commit()

    related = (_visible_books()
               .filter(Book.status == 'on_sale',
                       Book.category == book.category,
                       Book.id != book.id)
               .order_by(Book.created_at.desc())
               .limit(4).all())

    # 当前登录用户是否已收藏本书，供详情页展示“收藏 / 取消收藏”按钮
    is_favorite = False
    user_id = session.get('user_id')
    if user_id:
        is_favorite = Favorite.query.filter_by(
            user_id=user_id, book_id=book.id).first() is not None

    # 卖家收到的评价聚合：平均分与条数
    reviews = Review.query.filter_by(to_user_id=book.seller_id).all()
    seller_rating = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None

    # 当前用户在该图书上可评价的订单：订单已完成、本人是参与方、本人还没评过
    can_review_order = None
    if user_id:
        candidate = (Order.query
                     .filter(Order.book_id == book.id,
                             Order.status == 'completed',
                             db.or_(Order.buyer_id == user_id,
                                    Order.seller_id == user_id))
                     .order_by(Order.created_at.desc()).first())
        if candidate is not None:
            done = Review.query.filter_by(order_id=candidate.id,
                                          from_user_id=user_id).first()
            if done is None:
                can_review_order = candidate

    return render_template('book_detail.html', book=book, related=related,
                           is_favorite=is_favorite, seller_rating=seller_rating,
                           review_count=len(reviews),
                           can_review_order=can_review_order,
                           thumbnail_name=thumbnail_name)


@books_bp.route('/books/new', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        title = (request.form.get('title') or '').strip()
        author = (request.form.get('author') or '').strip() or None
        category = (request.form.get('category') or '').strip()
        condition = (request.form.get('condition') or '').strip()
        price = to_float(request.form.get('price'))
        original_price = to_float(request.form.get('original_price'))
        description = (request.form.get('description') or '').strip() or None

        errors = []
        if not title or len(title) > 100:
            errors.append('书名不能为空且不超过 100 个字符')
        if category not in current_app.config['CATEGORIES']:
            errors.append('请选择有效的图书分类')
        if condition not in current_app.config['CONDITIONS']:
            errors.append('请选择有效的成色')
        if price is None or price <= 0:
            errors.append('售价必须为大于 0 的数字')
        if original_price is not None and original_price <= 0:
            errors.append('原价必须为大于 0 的数字')

        cover, cover_error = save_cover(request.files.get('cover'))
        if cover_error:
            errors.append(cover_error)

        if errors:
            for item in errors:
                flash(item, 'error')
            return render_template('publish.html', form=request.form)

        book = Book(
            title=title,
            author=author,
            category=category,
            condition=condition,
            price=price,
            original_price=original_price,
            description=description,
            cover=cover,
            seller_id=current_user_id(),
            status='on_sale',
        )
        db.session.add(book)
        db.session.commit()

        flash('图书发布成功', 'success')
        return redirect(url_for('books.detail', book_id=book.id))

    return render_template('publish.html', form={})


@books_bp.route('/books/mine')
@login_required
def mine():
    books = (_visible_books()
             .filter_by(seller_id=current_user_id())
             .order_by(Book.created_at.desc()).all())
    return render_template('my_books.html', books=books)


@books_bp.route('/book/<int:book_id>/toggle', methods=['POST'])
@login_required
def toggle_status(book_id):
    book = Book.query.get_or_404(book_id)
    if book.deleted_at is not None:
        return render_template('error.html', code=404,
                               message='页面不存在或已被移除'), 404
    if book.seller_id != current_user_id():
        flash('无权操作他人发布的图书', 'error')
        return redirect(url_for('books.detail', book_id=book.id))

    if book.status == 'reserved':
        flash('该图书已有待确认订单，暂不能修改状态', 'warning')
    elif book.status == 'on_sale':
        book.status = 'off_shelf'
        db.session.commit()
        flash('已下架', 'success')
    elif book.status in ('off_shelf', 'sold'):
        book.status = 'on_sale'
        db.session.commit()
        flash('已重新上架', 'success')

    return redirect(url_for('books.mine'))


@books_bp.route('/book/<int:book_id>/delete', methods=['POST'])
@login_required
def delete(book_id):
    """软删除：只写删除时间，不物理删除，历史订单靠快照字段继续可读。"""
    book = Book.query.get_or_404(book_id)
    if book.deleted_at is not None:
        return render_template('error.html', code=404,
                               message='页面不存在或已被移除'), 404
    if book.seller_id != current_user_id():
        flash('无权删除他人发布的图书', 'error')
        return redirect(url_for('books.mine'))
    if book.status == 'reserved':
        flash('该图书存在进行中的订单，无法删除', 'warning')
        return redirect(url_for('books.mine'))

    book.deleted_at = datetime.datetime.now()
    db.session.commit()
    flash('图书已删除，历史订单仍可查询', 'success')
    return redirect(url_for('books.mine'))
