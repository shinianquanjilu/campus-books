"""通用工具：登录校验、文件上传、参数清洗。"""

import os
import uuid
from functools import wraps

from flask import session, redirect, url_for, flash, current_app, request
from werkzeug.utils import secure_filename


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


def save_cover(file_storage):
    """保存封面图片，返回写入 static/uploads 的相对文件名；失败返回 None。"""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None
    ext = file_storage.filename.rsplit('.', 1)[1].lower()
    name = '%s.%s' % (uuid.uuid4().hex, ext)
    # secure_filename 仅用于去除危险字符，最终文件名由 uuid 生成
    safe_name = secure_filename(name)
    target = os.path.join(current_app.config['UPLOAD_FOLDER'], safe_name)
    file_storage.save(target)
    return safe_name


def to_float(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
