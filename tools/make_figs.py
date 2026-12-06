"""生成第二阶段三张 UML 图（用例图 / 状态图 / 顺序图）。

不依赖 graphviz，全部用 Pillow 基础图元绘制，保证任何机器上都能复现。
用法：python tools/make_figs.py
输出：docs/figures/图6_用例图_三角色.png
      docs/figures/图7_状态图_订单与图书联动.png
      docs/figures/图8_顺序图_并发预订.png
"""

import os

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'docs', 'figures')
FONT = r'C:\Windows\Fonts\msyh.ttc'
BOLD = r'C:\Windows\Fonts\msyhbd.ttc'

INK = (32, 38, 46)
SOFT = (110, 120, 132)
LINE = (150, 160, 172)
BRAND = (196, 62, 60)
FILL = (255, 247, 246)
BLUE = (58, 110, 168)
BLUE_FILL = (240, 246, 253)
GREEN = (56, 130, 96)
GREEN_FILL = (240, 250, 245)


def font(size, bold=False):
    path = BOLD if bold and os.path.exists(BOLD) else FONT
    return ImageFont.truetype(path, size)


def text_size(draw, txt, fnt):
    box = draw.textbbox((0, 0), txt, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def center_text(draw, cx, cy, txt, fnt, fill=INK):
    w, h = text_size(draw, txt, fnt)
    draw.text((cx - w / 2, cy - h / 2 - 2), txt, font=fnt, fill=fill)


def wrap(draw, txt, fnt, max_width):
    """按像素宽度折行，中文按字符切。"""
    lines, current = [], ''
    for ch in txt:
        if ch == '\n':
            lines.append(current)
            current = ''
            continue
        trial = current + ch
        if text_size(draw, trial, fnt)[0] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = ch
    if current:
        lines.append(current)
    return lines


def rounded(draw, box, radius=14, fill=(255, 255, 255), outline=LINE, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def arrow(draw, p1, p2, color=LINE, width=2, head=11, dash=False):
    import math
    x1, y1 = p1
    x2, y2 = p2
    if dash:
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist // 14))
        for i in range(0, steps, 2):
            t1, t2 = i / steps, min((i + 1) / steps, 1)
            draw.line([(x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1),
                       (x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2)], fill=color, width=width)
    else:
        draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42))
    right = (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))
    draw.polygon([p2, left, right], fill=color)


def actor(draw, cx, cy, label, color=INK):
    """火柴人：头 + 躯干 + 四肢，标注在下方。"""
    r = 13
    draw.ellipse([cx - r, cy - 52, cx + r, cy - 26], outline=color, width=3)
    draw.line([(cx, cy - 26), (cx, cy + 12)], fill=color, width=3)
    draw.line([(cx - 26, cy - 10), (cx + 26, cy - 10)], fill=color, width=3)
    draw.line([(cx, cy + 12), (cx - 20, cy + 44)], fill=color, width=3)
    draw.line([(cx, cy + 12), (cx + 20, cy + 44)], fill=color, width=3)
    center_text(draw, cx, cy + 64, label, font(20, True), color)


def use_case(draw, cx, cy, w, h, label, fnt=None, fill=FILL, outline=BRAND):
    draw.ellipse([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                 fill=fill, outline=outline, width=2)
    fnt = fnt or font(19)
    lines = wrap(draw, label, fnt, w - 26)
    lh = text_size(draw, '国', fnt)[1] + 6
    top = cy - (len(lines) - 1) * lh / 2
    for i, line in enumerate(lines):
        center_text(draw, cx, top + i * lh, line, fnt)


def title(draw, txt, sub=None):
    center_text(draw, 800, 42, txt, font(30, True))
    if sub:
        center_text(draw, 800, 78, sub, font(17), SOFT)


# ---------------------------------------------------------------- 图6 用例图
def fig6():
    img = Image.new('RGB', (1600, 1000), 'white')
    d = ImageDraw.Draw(img)
    title(d, '图 6  校园二手书交易平台用例图（游客 / 学生 / 卖家）',
          '同一账号在不同订单中可同时是买家与卖家，角色按订单判定')

    # 系统边界
    d.rounded_rectangle([255, 110, 1560, 880], radius=18, outline=LINE, width=2, fill=(252, 253, 255))
    center_text(d, 900, 138, '校园二手书交易平台', font(19, True), SOFT)

    W, H = 250, 60

    def case(cx, cy, label, fnt_size=17, fill=FILL, outline=BRAND):
        use_case(d, cx, cy, W, H, label, font(fnt_size), fill=fill, outline=outline)
        return cx, cy

    def column(ax, ay, cx, titles, start, step, h=60):
        actor(d, ax, ay, titles[0])
        pts = []
        for i, label in enumerate(titles[1]):
            cy = start + i * step
            case(cx, cy, label)
            d.line([(ax + 30, ay), (cx - W / 2, cy)], fill=LINE, width=2)
            pts.append((cx, cy))

    # 左侧上半：游客
    column(120, 300, 470,
           ('游客', ['浏览与检索图书', '查看图书详情', '查看卖家评价', '注册 / 登录']),
           185, 78)

    # 左侧下半：卖家
    column(120, 700, 470,
           ('卖家', ['上下架图书', '删除图书（软删除）', '确认成交', '查看我卖出的']),
           585, 78)

    # 右侧：学生用户（含 include 的上传封面）
    student = ['发布图书', '上传封面（魔数校验）', '收藏图书', '预订图书', '取消订单',
               '评价交易', '查看与处理通知', '修改个人资料', '查看我买到的', '查看历史订单']
    actor(d, 880, 500, '学生用户')
    for i, label in enumerate(student):
        cy = 168 + i * 72
        if label.startswith('上传封面'):
            case(1210, cy, label, fnt_size=15, fill=(255, 253, 235), outline=(214, 196, 120))
            arrow(d, (1210, 198), (1210, 209),
                  color=(200, 160, 80), width=2, dash=True, head=8)
            d.text((1222, 192), '«include»', font=font(13), fill=(160, 130, 60))
        else:
            case(1210, cy, label)
        if not label.startswith('上传封面'):
            d.line([(910, 500), (1210 - W / 2, cy)], fill=LINE, width=2)

    # 泛化：卖家继承学生用户
    d.line([(120, 640), (120, 560)], fill=LINE, width=2)
    d.polygon([(120, 550), (114, 562), (126, 562)], fill=LINE)
    center_text(d, 162, 600, '«扩展»', font(14), SOFT)

    # 注释
    d.rectangle([1080, 900, 1560, 975], fill=(255, 253, 235), outline=(214, 196, 120), width=2)
    d.text((1094, 912), '卖家是学生用户的扩展角色，仅对自己发布的图书拥有', font=font(14), fill=(120, 100, 40))
    d.text((1094, 936), '上下架、软删除与确认成交的权限；游客只能只读浏览。', font=font(14), fill=(120, 100, 40))

    img.save(os.path.join(OUT, '图6_用例图_三角色.png'))


# ---------------------------------------------------------------- 图7 状态图
def fig7():
    img = Image.new('RGB', (1600, 1000), 'white')
    d = ImageDraw.Draw(img)
    title(d, '图 7  图书状态与订单状态联动图',
          '图书状态由订单事件驱动；已售出 / 已完成 / 已取消均为终态')

    def state(cx, cy, label, w=214, h=82, fill=(255, 255, 255), outline=LINE):
        rounded(d, [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 16, fill, outline, 2)
        center_text(d, cx, cy, label, font(19, True))

    # ---- 图书状态
    d.text((140, 190), '图书状态', font=font(22, True), fill=BRAND)
    on_sale = (300, 290)
    reserved = (640, 290)
    sold = (980, 290)
    off_shelf = (300, 470)
    deleted = (300, 660)

    state(*on_sale, '在售 on_sale', fill=FILL, outline=BRAND)
    state(*reserved, '已预订 reserved', fill=(255, 249, 235), outline=(200, 150, 60))
    state(*sold, '已售出 sold', fill=GREEN_FILL, outline=GREEN)
    state(*off_shelf, '已下架 off_shelf')
    state(*deleted, '已删除 deleted_at 非空', w=238, fill=(244, 244, 246), outline=SOFT)

    # 初始伪状态
    d.ellipse([72, 274, 102, 304], fill=INK)
    arrow(d, (104, 290), (190, 290), color=INK, width=2)

    # 在售 → 已预订
    arrow(d, (409, 290), (531, 290), color=BRAND, width=2)
    d.text((416, 262), '买家预订', font=font(15), fill=BRAND)
    # 已预订 → 已售出
    arrow(d, (749, 290), (871, 290), color=GREEN, width=2)
    d.text((760, 262), '卖家确认', font=font(15), fill=GREEN)

    # 取消订单：已预订 → 在售（走上方折线，避开文字）
    d.line([(640, 249), (640, 222)], fill=(200, 150, 60), width=2)
    d.line([(640, 222), (300, 222)], fill=(200, 150, 60), width=2)
    d.line([(300, 222), (300, 249)], fill=(200, 150, 60), width=2)
    d.polygon([(300, 253), (294, 241), (306, 241)], fill=(200, 150, 60))
    d.text((420, 196), '取消订单（仅限 pending）', font=font(15), fill=(200, 150, 60))

    # 上下架：在售 ↔ 已下架
    arrow(d, (288, 332), (288, 428), color=LINE, width=2)
    d.text((300, 356), '卖家下架', font=font(15), fill=SOFT)
    arrow(d, (316, 428), (316, 332), color=LINE, width=2)
    d.text((330, 392), '重新上架', font=font(15), fill=SOFT)

    # 已下架 → 已删除（软删除）
    arrow(d, (300, 512), (300, 618), color=SOFT, width=2, dash=True)
    d.text((312, 548), '软删除', font=font(15), fill=SOFT)
    d.text((60, 760), '删除只写 deleted_at：书市隐藏、订单保留；reserved 状态禁止删除。', font=font(14), fill=SOFT)

    # ---- 订单状态
    d.text((1200, 246), '订单状态', font=font(22, True), fill=BLUE)
    pending = (1250, 400)
    completed = (1250, 570)
    cancelled = (1250, 740)

    state(*pending, '待确认 pending', fill=BLUE_FILL, outline=BLUE)
    state(*completed, '已完成 completed', fill=GREEN_FILL, outline=GREEN)
    state(*cancelled, '已取消 cancelled', fill=(244, 244, 246), outline=SOFT)

    d.ellipse([1237, 302, 1263, 328], fill=INK)
    arrow(d, (1250, 330), (1250, 356), color=INK, width=2)
    arrow(d, (1250, 442), (1250, 527), color=GREEN, width=2)
    d.text((1262, 466), '卖家确认成交', font=font(15), fill=GREEN)
    # 取消：从左侧绕行，避免穿过“已完成”
    d.line([(1143, 420), (1100, 420)], fill=SOFT, width=2)
    d.line([(1100, 420), (1100, 740)], fill=SOFT, width=2)
    arrow(d, (1100, 740), (1141, 740), color=SOFT, width=2)
    d.text((1002, 466), '买卖任一方取消', font=font(15), fill=SOFT)

    # 联动虚线：下单 → 订单；成交 → 图书
    arrow(d, (640, 332), (640, 378), color=(200, 150, 60), width=2, dash=True)
    arrow(d, (640, 378), (1140, 378), color=(200, 150, 60), width=2, dash=True)
    d.text((700, 352), '下单生成 pending 订单', font=font(15), fill=(200, 150, 60))

    arrow(d, (1141, 600), (980, 600), color=GREEN, width=2, dash=True)
    arrow(d, (980, 600), (980, 334), color=GREEN, width=2, dash=True)
    d.text((860, 574), '成交后图书置为 sold', font=font(15), fill=GREEN)

    # 注释
    d.rectangle([1080, 800, 1560, 940], fill=(255, 253, 235), outline=(214, 196, 120), width=2)
    lines = wrap(d, '约束：从 on_sale 推进到 reserved 使用条件更新，影响行数为 0 即视为被他人抢先；取消订单时只有 reserved 才回到 on_sale；已售出、已完成、已取消不再变更。',
                 font(15), 450)
    for i, line in enumerate(lines):
        d.text((1096, 816 + i * 24), line, font=font(15), fill=(120, 100, 40))

    img.save(os.path.join(OUT, '图7_状态图_订单与图书联动.png'))


# ---------------------------------------------------------------- 图8 顺序图
def fig8():
    img = Image.new('RGB', (1600, 1000), 'white')
    d = ImageDraw.Draw(img)
    title(d, '图 8  并发预订顺序图（条件更新占位）',
          '两个买家同时点“立即预订”，只有一个能拿到 reserved')

    lanes = [(250, '买家 A'), (560, '买家 B'), (880, 'Flask 应用'), (1200, 'MySQL')]
    top = 170
    bottom = 900
    for cx, label in lanes:
        rounded(d, [cx - 95, top - 46, cx + 95, top - 6], 10, FILL, BRAND, 2)
        center_text(d, cx, top - 26, label, font(19, True))
        d.line([(cx, top - 4), (cx, bottom)], fill=(206, 212, 220), width=2)

    def act(cx, y1, y2):
        d.rectangle([cx - 9, y1, cx + 9, y2], fill=(236, 240, 246), outline=(180, 190, 200), width=1)

    def msg(x1, x2, y, label, color=INK, dash=False, align='center'):
        arrow(d, (x1, y), (x2, y), color=color, width=2, dash=dash)
        fnt = font(15)
        w, _ = text_size(d, label, fnt)
        if align == 'left':
            tx = min(x1, x2) + 8
        else:
            tx = (x1 + x2) / 2 - w / 2
        d.text((tx, y - 22), label, font=fnt, fill=color)

    # A 请求
    msg(250, 880, 210, 'POST /order/create/5')
    act(880, 200, 400)
    msg(880, 1200, 250, "UPDATE books SET status='reserved'\nWHERE id=5 AND status='on_sale'")
    act(1200, 240, 300)
    msg(1200, 880, 310, 'affected rows = 1', color=GREEN, dash=True)
    msg(880, 1200, 350, "INSERT INTO orders (…快照字段) ＋ 通知")
    act(1200, 345, 400)
    msg(1200, 880, 410, 'OK / commit', color=GREEN, dash=True)
    msg(880, 250, 450, '302 /orders/bought  “预订成功”', color=GREEN)

    # B 请求
    msg(560, 880, 510, 'POST /order/create/5')
    act(880, 500, 700)
    msg(880, 1200, 550, "UPDATE books SET status='reserved'\nWHERE id=5 AND status='on_sale'")
    act(1200, 540, 620)
    msg(1200, 880, 630, 'affected rows = 0', color=BRAND, dash=True)
    msg(880, 1200, 660, 'ROLLBACK（不写订单）', color=BRAND)
    msg(880, 560, 700, '302 /book/5  “刚刚被其他同学预订”', color=BRAND)

    # 说明
    d.rectangle([110, 760, 1000, 880], fill=(255, 253, 235), outline=(214, 196, 120), width=2)
    lines = wrap(d, '要点：状态推进与订单写入在同一事务内；A 的影响行数为 1 才会继续插入订单，B 的影响行数为 0 立即回滚，因此不会出现“书被锁定但没有订单”或“一本书两笔待确认订单”。',
                 font(15), 860)
    for i, line in enumerate(lines):
        d.text((126, 776 + i * 24), line, font=font(15), fill=(120, 100, 40))

    img.save(os.path.join(OUT, '图8_顺序图_并发预订.png'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    fig6()
    fig7()
    fig8()
    print('已生成：图6 / 图7 / 图8')
