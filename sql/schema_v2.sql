-- =====================================================================
-- 校园二手书交易平台 数据库脚本 v2
-- 适用：MySQL 8.0+ / utf8mb4
-- 相对 v1 的变化：
--   1. books 增加 deleted_at，删除改为软删除；
--   2. orders 增加 book_title / book_price / seller_nickname 三个快照字段；
--   3. 新增 reviews（评价）与 notifications（通知）两张表。
-- 用法：mysql -u root -p < sql/schema_v2.sql
-- 注意：脚本可重复执行（IF NOT EXISTS / 先查后加在 migrate_v2.py 中处理）。
-- =====================================================================

CREATE DATABASE IF NOT EXISTS campus_books
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE campus_books;

-- ---------------------------------------------------------------------
-- 用户
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username      VARCHAR(40)  NOT NULL,
  nickname      VARCHAR(40)  NOT NULL,
  student_id    VARCHAR(20)  DEFAULT NULL,
  campus        VARCHAR(40)  DEFAULT NULL,
  contact       VARCHAR(60)  DEFAULT NULL,
  password_hash VARCHAR(255) NOT NULL,
  created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_users_username (username),
  UNIQUE KEY uk_users_student_id (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户';

-- ---------------------------------------------------------------------
-- 图书（deleted_at 非空即视为已删除，书市按该字段为空过滤）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS books (
  id             INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  title          VARCHAR(100)  NOT NULL,
  author         VARCHAR(60)   DEFAULT NULL,
  category       VARCHAR(20)   NOT NULL,
  `condition`    VARCHAR(20)   NOT NULL,
  price          DECIMAL(8,2)  NOT NULL,
  original_price DECIMAL(8,2)  DEFAULT NULL,
  description    TEXT,
  cover          VARCHAR(200)  DEFAULT NULL,
  status         VARCHAR(20)   NOT NULL DEFAULT 'on_sale',
  views          INT UNSIGNED  NOT NULL DEFAULT 0,
  seller_id      INT UNSIGNED  NOT NULL,
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted_at     DATETIME      DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_books_title (title),
  KEY idx_books_category (category),
  KEY idx_books_status (status),
  -- 书市列表的主查询条件是 status 与 deleted_at，做联合索引避免回表过滤
  KEY idx_books_list (deleted_at, status, created_at),
  CONSTRAINT fk_books_seller FOREIGN KEY (seller_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='图书';

-- ---------------------------------------------------------------------
-- 收藏
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS favorites (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id    INT UNSIGNED NOT NULL,
  book_id    INT UNSIGNED NOT NULL,
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_favorite_user_book (user_id, book_id),
  KEY idx_favorites_book (book_id),
  CONSTRAINT fk_favorites_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
  CONSTRAINT fk_favorites_book FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='收藏';

-- ---------------------------------------------------------------------
-- 订单（含下单时刻的三个快照字段）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS orders (
  id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
  order_no        VARCHAR(32)  NOT NULL,
  book_id         INT UNSIGNED NOT NULL,
  buyer_id        INT UNSIGNED NOT NULL,
  seller_id       INT UNSIGNED NOT NULL,
  amount          DECIMAL(8,2) NOT NULL,
  status          VARCHAR(20)  NOT NULL DEFAULT 'pending',
  remark          VARCHAR(200) DEFAULT NULL,
  created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  book_title      VARCHAR(100) DEFAULT NULL COMMENT '下单时书名快照',
  book_price      DECIMAL(8,2) DEFAULT NULL COMMENT '下单时售价快照',
  seller_nickname VARCHAR(40)  DEFAULT NULL COMMENT '下单时卖家昵称快照',
  PRIMARY KEY (id),
  UNIQUE KEY uk_orders_no (order_no),
  KEY idx_orders_book (book_id),
  KEY idx_orders_buyer (buyer_id, created_at),
  KEY idx_orders_seller (seller_id, created_at),
  KEY idx_orders_status (status),
  CONSTRAINT fk_orders_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_orders_buyer FOREIGN KEY (buyer_id) REFERENCES users (id),
  CONSTRAINT fk_orders_seller FOREIGN KEY (seller_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单';

-- ---------------------------------------------------------------------
-- 评价（同一订单同一评价人唯一，供需双方各评一次）
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reviews (
  id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
  order_id     INT UNSIGNED NOT NULL,
  book_id      INT UNSIGNED NOT NULL,
  from_user_id INT UNSIGNED NOT NULL,
  to_user_id   INT UNSIGNED NOT NULL,
  rating       TINYINT      NOT NULL COMMENT '1-5 分',
  content      VARCHAR(200) DEFAULT NULL,
  created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_review_order_user (order_id, from_user_id),
  KEY idx_reviews_to_user (to_user_id, created_at),
  KEY idx_reviews_book (book_id),
  CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders (id),
  CONSTRAINT fk_reviews_book FOREIGN KEY (book_id) REFERENCES books (id),
  CONSTRAINT fk_reviews_from FOREIGN KEY (from_user_id) REFERENCES users (id),
  CONSTRAINT fk_reviews_to FOREIGN KEY (to_user_id) REFERENCES users (id),
  CONSTRAINT ck_reviews_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='交易评价';

-- ---------------------------------------------------------------------
-- 站内通知
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notifications (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id    INT UNSIGNED NOT NULL,
  kind       VARCHAR(20)  NOT NULL COMMENT 'order / review / system',
  title      VARCHAR(50)  NOT NULL,
  content    VARCHAR(200) DEFAULT NULL,
  link       VARCHAR(200) DEFAULT NULL,
  is_read    TINYINT(1)   NOT NULL DEFAULT 0,
  created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_notifications_user (user_id, is_read, created_at),
  CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='站内通知';

-- ---------------------------------------------------------------------
-- 老库补字段（v1 升级到 v2 时执行；已存在的列会报 1060，可忽略）
-- 更稳妥的方式是运行 scripts/migrate_v2.py，它会先查 information_schema。
-- ---------------------------------------------------------------------
-- ALTER TABLE books  ADD COLUMN deleted_at DATETIME DEFAULT NULL, ADD KEY idx_books_deleted (deleted_at);
-- ALTER TABLE orders ADD COLUMN book_title VARCHAR(100) DEFAULT NULL,
--                     ADD COLUMN book_price DECIMAL(8,2) DEFAULT NULL,
--                     ADD COLUMN seller_nickname VARCHAR(40) DEFAULT NULL;
