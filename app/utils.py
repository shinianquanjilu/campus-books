"""通用工具：登录校验、文件上传与校验、参数清洗。"""

import os
import uuid
from functools import wraps

from flask import session, redirect, url_for, flash, current_app, request
from werkzeug.utils import secure_filename

# 图片文件的魔数（文件头）签名。只认这四种，改扩展名绕不过去。
IMAGE_SIGNATURES = (
    ('png', lambda h: h.startswith(b'\x89PNG\r\n\x1a\n')),
    ('jpg', lambda h: h.startswith(b'\xff\xd8\xff')),
    ('gif', lambda h: h[:6] in (b'GIF87a', b'GIF89a')),
    ('webp', lambda h: h[:4] == b'RIFF' and h[8:12] == b'WEBP'),
)

MAX_COVER_BYTES = 5 * 1024 * 1024
THUMB_WIDTH = 320


def login_required(view):
    """未登录时跳转登录页，并保留来源地址。"""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('请先登录后再进行操作', 'warning')
            return redirect(url_for('auth.login', next=request.path))
        return view(*args, **kwargs)

    return wrapper


def current_user_id():
    return session.get('user_id')


def allowed_file(filename):
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config['ALLOWED_EXTENSIONS']


def sniff_image_type(file_storage):
    """按文件头判断真实图片类型，返回 png/jpg/gif/webp 或 None。

    只读前 16 个字节，读完立即回到开头，不影响后续保存。
    """
    if not file_storage or not file_storage.filename:
        return None
    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    for name, probe in IMAGE_SIGNATURES:
        if probe(head):
            return name
    return None


def _make_thumbnail(path, name):
    """生成 320 像素宽的缩略图，写入 thumbs 子目录。

    Pillow 未安装时静默跳过，不影响主流程（requirements.txt 已声明依赖）。
    """
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        thumb_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'thumbs')
        os.makedirs(thumb_dir, exist_ok=True)
        with Image.open(path) as img:
            img = img.convert('RGB')
            ratio = THUMB_WIDTH / float(img.width)
            img = img.resize((THUMB_WIDTH, max(1, int(img.height * ratio))),
                             Image.LANCZOS)
            target = os.path.join(thumb_dir, name)
            img.save(target, 'JPEG', quality=85)
        return 'thumbs/%s' % name
    except Exception:
        return None


def save_cover(file_storage):
    """保存封面图片。

    返回 (相对路径, 错误信息)。成功时错误信息为 None；没有上传时返回 (None, None)。
    校验顺序：扩展名白名单、真实类型魔数、体积上限，最后以 uuid 重命名保存。
    """
    if not file_storage or not file_storage.filename:
        return None, None

    if not allowed_file(file_storage.filename):
        return None, '封面仅支持 png、jpg、gif、webp 四种格式'

    real_type = sniff_image_type(file_storage)
    if real_type is None:
        return None, '文件内容不是有效的图片，请重新选择'

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > MAX_COVER_BYTES:
        return None, '封面图片不能超过 5MB'

    name = '%s.%s' % (uuid.uuid4().hex, real_type)
    # secure_filename 仅用于去除危险字符，最终文件名由 uuid 生成
    safe_name = secure_filename(name)
    target = os.path.join(current_app.config['UPLOAD_FOLDER'], safe_name)
    file_storage.save(target)

    _make_thumbnail(target, '%s.jpg' % safe_name.rsplit('.', 1)[0])
    return safe_name, None


def thumbnail_name(cover_name):
    """由封面文件名推导缩略图相对路径，供模板 srcset 使用。"""
    if not cover_name:
        return None
    return 'uploads/thumbs/%s.jpg' % cover_name.rsplit('.', 1)[0]


def to_float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
