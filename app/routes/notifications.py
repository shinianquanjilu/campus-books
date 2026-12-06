"""通知模块：通知列表、单条已读、全部已读。"""

from flask import (Blueprint, render_template, redirect, url_for, flash,
                   request)

from app.extensions import db
from app.models import Notification
from app.utils import login_required, current_user_id

notifications_bp = Blueprint('notifications', __name__)


@notifications_bp.route('/notifications')
@login_required
def index():
    items = (Notification.query.filter_by(user_id=current_user_id())
             .order_by(Notification.created_at.desc()).limit(50).all())
    unread = Notification.query.filter_by(user_id=current_user_id(),
                                          is_read=False).count()
    return render_template('messages.html', items=items, unread=unread)


@notifications_bp.route('/notification/<int:notice_id>/read', methods=['POST'])
@login_required
def mark_read(notice_id):
    notice = Notification.query.get_or_404(notice_id)
    if notice.user_id != current_user_id():
        flash('无权操作该通知', 'error')
        return redirect(url_for('notifications.index'))

    notice.is_read = True
    db.session.commit()

    target = request.form.get('next') or notice.link or url_for('notifications.index')
    # 只允许站内跳转
    if not target.startswith('/'):
        target = url_for('notifications.index')
    return redirect(target)


@notifications_bp.route('/notifications/read-all', methods=['POST'])
@login_required
def mark_all_read():
    (Notification.query
     .filter_by(user_id=current_user_id(), is_read=False)
     .update({'is_read': True}, synchronize_session=False))
    db.session.commit()
    flash('已全部标记为已读', 'success')
    return redirect(url_for('notifications.index'))
