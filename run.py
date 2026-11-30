"""项目启动入口：python run.py 后访问 http://127.0.0.1:5000。"""

import sys

from sqlalchemy.exc import OperationalError

from app import create_app


def main():
    try:
        app = create_app()
    except OperationalError as exc:
        print('[ERROR] 无法连接 MySQL：%s' % getattr(exc, 'orig', exc))
        print('        请依次确认：')
        print('        1) MySQL 已启动：powershell -ExecutionPolicy Bypass -File .\\scripts\\start_mysql.ps1')
        print('        2) config.py 或环境变量 MYSQL_USER / MYSQL_PASSWORD / MYSQL_HOST / MYSQL_PORT 正确')
        print('        3) 首次运行已执行：python scripts/init_db.py')
        sys.exit(1)

    print('校园二手书交易平台已启动：http://127.0.0.1:5000')
    # 开发阶段使用调试模式，生产部署请改用 WSGI 服务器
    app.run(host='127.0.0.1', port=5000, debug=True)


if __name__ == '__main__':
    main()
