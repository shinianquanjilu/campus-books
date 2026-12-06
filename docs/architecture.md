# 系统架构说明（v2）

## 1. 总体结构

系统采用 Flask 单体分层架构，服务端渲染，无独立前端工程：

```
浏览器
  │  HTML / CSS / 原生 JS
  ▼
Flask 应用（create_app）
  ├── 蓝图层  app/routes/    auth · books · orders · users · favorites · reviews · notifications
  ├── 模型层  app/models.py  User · Book · Favorite · Order · Review · Notification
  ├── 工具层  app/utils.py   登录校验、魔数校验、封面保存、缩略图、参数清洗
  ├── 扩展    app/extensions.py  SQLAlchemy 单例
  └── 模板    app/templates/  Jinja2
        │
        ▼
   MySQL 8（生产）/ SQLite（测试）
```

## 2. 模块职责

| 模块 | 文件 | 职责 | 不允许做的事 |
| --- | --- | --- | --- |
| 认证 | routes/auth.py | 注册、登录、退出 | 不处理图书与订单逻辑 |
| 图书 | routes/books.py | 列表检索、详情、发布、上下架、软删除 | 不直接改订单状态 |
| 订单 | routes/orders.py | 下单、确认、取消、通知写入 | 不改图书除 status 之外的字段 |
| 评价 | routes/reviews.py | 评价表单、提交、按用户聚合 | 不修改订单状态 |
| 通知 | routes/notifications.py | 列表、单条已读、全部已读 | 不主动生成通知 |
| 收藏 | routes/favorites.py | 收藏切换、收藏列表 | 不涉及交易 |
| 用户 | routes/users.py | 资料与密码 | 不改学号 |

## 3. 关键请求流程

### 3.1 下单（并发敏感）

```
POST /order/create/<book_id>
  → 登录校验（login_required）
  → 图书存在且未删除？      否 → 400/404
  → 非本人发布？            否 → 提示不能买自己的书
  → status == on_sale？     否 → 提示不可购买
  → UPDATE books SET status='reserved' WHERE id=? AND status='on_sale'
        rowcount == 0 → rollback + 提示已被预订
        rowcount == 1 → 创建 Order（含三个快照）+ 写通知 + commit
```

状态推进与订单写入处于同一事务，任一步失败整体回滚，不会出现“书被锁但没有订单”。

### 3.2 删除图书

```
POST /book/<id>/delete
  → 权限：仅发布者
  → 状态：reserved 时拒绝
  → 写 deleted_at（不删行）
  → 书市 / 检索 / 收藏 / 我的书架统一过滤 deleted_at IS NULL
  → 订单页读取 book_title / book_price 快照，不依赖图书是否可见
```

### 3.3 评价

```
POST /book/<book_id>/review
  → 订单存在且 book_id 匹配
  → 当前用户是买家或卖家
  → 订单 completed
  → rating ∈ [1,5]，content ≤ 200
  → 唯一键 (order_id, from_user_id) 兜底重复
  → 落库后跳转 /reviews/<to_user_id>
```

## 4. 数据模型关系

```
users 1 ──< books (seller_id)
users 1 ──< orders (buyer_id / seller_id)
books 1 ──< orders (book_id)
orders 1 ──< reviews (order_id)
users 1 ──< reviews (from_user_id / to_user_id)
users N ──< favorites >── N books
users 1 ──< notifications
```

订单对图书的依赖被弱化为“快照 + 弱引用”：图书软删除后订单仍可独立展示，这是 FR-07 的核心设计取舍。

## 5. 部署视图

```
┌──────────────┐      ┌──────────────┐      ┌──────────────┐
│  Nginx/浏览器 │ ───▶ │  web 容器     │ ───▶ │  db 容器      │
│  (客户端)     │      │  Flask:5000  │      │  MySQL:3306  │
└──────────────┘      └──────────────┘      └──────────────┘
                             │
                             ▼
                       volumes/uploads
```

- `deploy/docker-compose.yml` 编排 web + db，数据库健康检查通过后再启动 web；
- 上传目录挂载为卷，容器重建不丢封面；
- CI 在 push 与 PR 时执行 `pytest`，不依赖外部数据库。

## 6. 设计取舍记录

| 决策 | 备选方案 | 选择理由 |
| --- | --- | --- |
| 条件更新占位 | 行锁 / 悲观锁 | 单条 SQL 即可，MySQL 与 SQLite 行为一致，测试可覆盖 |
| 软删除 + 快照 | 物理删除 + 外键置空 | 保留交易凭证，避免历史订单展示缺字段 |
| 服务端渲染 | Vue/React SPA | 课程项目规模小，减少构建链与跨域问题 |
| 通知同步写入 | 消息队列 | 单机部署，事务内写入即可保证一致性 |
| 评价唯一键含评价人 | 仅 order_id 唯一 | 买卖双方需各评一次，仅订单号唯一会阻止第二方评价 |

## 7. 已知限制

1. 通知为拉取式（页面渲染时计数），未做 WebSocket 实时推送；
2. 未接入对象存储，封面保存在本地卷；
3. 未做验证码与登录失败次数限制，第三阶段补充；
4. 并发用例为单进程顺序请求验证，缺少多进程压测数据。
