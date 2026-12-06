"""数据模型定义。

以 users / books / orders / favorites / reviews / notifications 六张表
支撑“发布—浏览—预订—成交—评价—通知”的完整闭环。

第二阶段相对第一阶段的三处结构性变化：
1. 图书改为软删除（deleted_at），历史订单不再依赖图书行存在；
2. 订单在下单时写入书名、售价、卖家昵称三个快照字段，卖家改价或下架不影响历史订单；
3. 新增评价与通知两张表，评价以“同一订单同一评价人唯一”约束保证幂等。
"""

from datetime import datetime

from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    nickname = db.Column(db.String(40), nullable=False)
    student_id = db.Column(db.String(20), unique=True, nullable=True)
    campus = db.Column(db.String(40), nullable=True)
    contact = db.Column(db.String(60), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    books = db.relationship('Book', back_populates='seller', lazy='dynamic')

    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self):
        return '<User %s>' % self.username


class Book(db.Model):
    __tablename__ = 'books'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False, index=True)
    author = db.Column(db.String(60), nullable=True)
    category = db.Column(db.String(20), nullable=False, index=True)
    condition = db.Column(db.String(20), nullable=False)
    price = db.Column(db.Numeric(8, 2), nullable=False)
    original_price = db.Column(db.Numeric(8, 2), nullable=True)
    description = db.Column(db.Text, nullable=True)
    cover = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), default='on_sale', nullable=False, index=True)
    views = db.Column(db.Integer, default=0)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)
    # 软删除标记：非空即视为已删除，书市与检索按该字段为空过滤
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    seller = db.relationship('User', back_populates='books')
    orders = db.relationship('Order', back_populates='book', lazy='dynamic')

    @property
    def status_text(self):
        from flask import current_app
        return current_app.config['BOOK_STATUS'].get(self.status, self.status)

    @property
    def discount_text(self):
        if not self.original_price or self.original_price <= 0:
            return ''
        ratio = self.price / self.original_price * 10
        return '%.1f 折' % ratio

    @property
    def is_deleted(self):
        return self.deleted_at is not None


class Favorite(db.Model):
    """用户对图书的收藏记录。"""

    __tablename__ = 'favorites'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    user = db.relationship('User', backref=db.backref('favorites', lazy='dynamic'))
    book = db.relationship('Book', backref=db.backref('favorites', lazy='dynamic'))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'book_id', name='uk_favorite_user_book'),
    )


class Order(db.Model):
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    order_no = db.Column(db.String(32), unique=True, nullable=False, index=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    buyer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Numeric(8, 2), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False, index=True)
    remark = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    # 下单时刻的快照，图书被删除或改价后历史订单仍可完整展示
    book_title = db.Column(db.String(100), nullable=True)
    book_price = db.Column(db.Numeric(8, 2), nullable=True)
    seller_nickname = db.Column(db.String(40), nullable=True)

    book = db.relationship('Book', back_populates='orders')
    buyer = db.relationship('User', foreign_keys=[buyer_id])
    seller = db.relationship('User', foreign_keys=[seller_id])

    @property
    def status_text(self):
        from flask import current_app
        return current_app.config['ORDER_STATUS'].get(self.status, self.status)

    @property
    def display_title(self):
        return self.book_title or (self.book.title if self.book else '图书已删除')

    @property
    def display_price(self):
        return self.book_price if self.book_price is not None else self.amount

    @property
    def display_seller(self):
        return self.seller_nickname or (self.seller.nickname if self.seller else '已注销用户')


class Review(db.Model):
    """交易评价：同一订单、同一评价人只能提交一次。"""

    __tablename__ = 'reviews'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, index=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False, index=True)
    from_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    to_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    content = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)

    order = db.relationship('Order', backref=db.backref('reviews', lazy='dynamic'))
    book = db.relationship('Book')
    from_user = db.relationship('User', foreign_keys=[from_user_id])
    to_user = db.relationship('User', foreign_keys=[to_user_id])

    __table_args__ = (
        db.UniqueConstraint('order_id', 'from_user_id', name='uk_review_order_user'),
    )

    @property
    def stars(self):
        value = int(self.rating or 0)
        return '★' * value + '☆' * (5 - value)


class Notification(db.Model):
    """站内通知：下单、确认成交、取消订单三类事件。"""

    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False, index=True)
    title = db.Column(db.String(50), nullable=False)
    content = db.Column(db.String(200), nullable=True)
    link = db.Column(db.String(200), nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.now, index=True)

    user = db.relationship('User', backref=db.backref('notifications', lazy='dynamic'))
