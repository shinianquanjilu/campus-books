"""封面图片上传：扩展名白名单、魔数校验、体积上限。"""

import base64
import io

from app.models import Book

PNG_1PX = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
)

FORM = {
    'title': '操作系统概念',
    'author': '西尔伯查茨',
    'category': '计算机技术',
    'condition': '九成新',
    'price': '30',
    'original_price': '89',
    'description': '封面有轻微折痕',
}


def _post(client, cover):
    data = dict(FORM)
    data['cover'] = cover
    return client.post('/books/new', data=data, content_type='multipart/form-data',
                       follow_redirects=True)


def test_reject_text_disguised_as_jpg(client, login, app):
    """把文本文件改成 .jpg 上传，应按文件头识别并拒绝。"""
    login()
    resp = _post(client, (io.BytesIO(b'this is not an image at all'), 'fake.jpg'))
    assert '文件内容不是有效的图片' in resp.get_data(as_text=True)
    with app.app_context():
        assert Book.query.filter_by(title=FORM['title']).first() is None


def test_accept_real_png(client, login, app):
    """真实 PNG 应通过校验，并以 uuid 重命名保存。"""
    login()
    resp = _post(client, (io.BytesIO(PNG_1PX), 'cover.png'))
    assert '图书发布成功' in resp.get_data(as_text=True)
    with app.app_context():
        book = Book.query.filter_by(title=FORM['title']).first()
        assert book is not None
        assert book.cover.endswith('.png')
        assert len(book.cover.split('.')[0]) == 32


def test_reject_oversize_file(client, login):
    """超过 5MB 的上传由 MAX_CONTENT_LENGTH 拦截，返回 413 页面。"""
    login()
    big = b'\x89PNG\r\n\x1a\n' + b'0' * (6 * 1024 * 1024)
    resp = _post(client, (io.BytesIO(big), 'big.png'))
    assert resp.status_code == 413
    assert '5MB' in resp.get_data(as_text=True)
