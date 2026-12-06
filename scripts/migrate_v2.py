"""v1 → v2 数据库迁移脚本（幂等，可重复执行）。

做四件事：
1. books 补 deleted_at 列与索引；
2. orders 补 book_title / book_price / seller_nickname 三个快照列；
3. 新建 reviews、notifications 两张表（已存在则跳过）；
4. 用现有图书与用户数据回填历史订单的快照字段，让老订单在图书下架后仍可读。

用法：
    python scripts/migrate_v2.py            # 执行迁移
    python scripts/migrate_v2.py --dry-run  # 只打印将要执行的语句
"""

import os
import sys
from argparse import ArgumentParser

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app import models  # noqa: E402,F401

COLUMNS = {
    'books': [
        ('deleted_at', 'DATETIME NULL COMMENT "软删除时间，非空即已删除"'),
    ],
    'orders': [
        ('book_title', 'VARCHAR(100) NULL COMMENT "下单时书名快照"'),
        ('book_price', 'DECIMAL(8,2) NULL COMMENT "下单时售价快照"'),
        ('seller_nickname', 'VARCHAR(40) NULL COMMENT "下单时卖家昵称快照"'),
    ],
}

INDEXES = [
    ('books', 'idx_books_deleted', 'CREATE INDEX idx_books_deleted ON books (deleted_at)'),
    ('reviews', 'idx_reviews_to_user', 'CREATE INDEX idx_reviews_to_user ON reviews (to_user_id, created_at)'),
]


def has_column(inspector, table, column):
    if table not in inspector.get_table_names():
        return True
    return column in {col['name'] for col in inspector.get_columns(table)}


def has_index(inspector, table, index):
    if table not in inspector.get_table_names():
        return True
    return index in {idx['name'] for idx in inspector.get_indexes(table)}


def plan(engine):
    """返回 (待执行的 DDL 列表, 说明列表)。"""
    inspector = inspect(engine)
    ddl, notes = [], []

    for table, columns in COLUMNS.items():
        if table not in inspector.get_table_names():
            notes.append('表 %s 不存在，将整体新建，跳过加列' % table)
            continue
        for name, definition in columns:
            if has_column(inspector, table, name):
                notes.append('%s.%s 已存在，跳过' % (table, name))
            else:
                ddl.append('ALTER TABLE %s ADD COLUMN %s %s' % (table, name, definition))

    for table, name, statement in INDEXES:
        if has_index(inspector, table, name):
            notes.append('索引 %s 已存在，跳过' % name)
        else:
            ddl.append(statement)

    return ddl, notes


def backfill(engine):
    """回填历史订单快照，只处理快照为空的行。"""
    sql = text("""
        UPDATE orders o
        JOIN books b ON b.id = o.book_id
        LEFT JOIN users u ON u.id = o.seller_id
        SET o.book_title = COALESCE(o.book_title, b.title),
            o.book_price = COALESCE(o.book_price, o.amount),
            o.seller_nickname = COALESCE(o.seller_nickname, u.nickname)
        WHERE o.book_title IS NULL OR o.book_price IS NULL OR o.seller_nickname IS NULL
    """)
    with engine.begin() as conn:
        result = conn.execute(sql)
        return result.rowcount or 0


def main():
    parser = ArgumentParser(description='v1 → v2 数据库迁移')
    parser.add_argument('--dry-run', action='store_true', help='只打印 SQL，不执行')
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        engine = db.engine
        ddl, notes = plan(engine)

        for note in notes:
            print('[跳过] %s' % note)
        for statement in ddl:
            print('[执行] %s' % statement)
            if not args.dry_run:
                with engine.begin() as conn:
                    conn.execute(text(statement))

        if not args.dry_run:
            # 新表由模型元数据创建，已存在的表不会被改动
            db.create_all()
            print('[完成] 表结构已对齐 models.py')

            rows = backfill(engine)
            print('[完成] 回填历史订单快照 %d 行' % rows)
        else:
            print('[dry-run] 共 %d 条 DDL 待执行' % len(ddl))


if __name__ == '__main__':
    main()
