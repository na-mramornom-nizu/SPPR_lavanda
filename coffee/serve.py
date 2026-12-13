"""Запуск на Render. Миграции выполняются только в отдельной БД lavanda_raf."""

import os

from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connection
from waitress import serve


def check_database_access():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT current_database(), rolsuper OR rolcreatedb OR rolcreaterole
            FROM pg_roles WHERE rolname = current_user
        """)
        database, admin = cursor.fetchone()
    if database != "lavanda_raf" or admin:
        raise RuntimeError("Укажите базу lavanda_raf и пользователя без прав администратора.")


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "coffee.settings")
    app = get_wsgi_application()
    check_database_access()
    call_command("migrate", interactive=False)
    connection.close()
    serve(
        app, host="0.0.0.0", port=int(os.environ["PORT"]),
        trusted_proxy="*", trusted_proxy_headers={"x-forwarded-proto"},
    )
