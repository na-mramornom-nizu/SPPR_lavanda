"""Запуск на Render. Миграции выполняются только в отдельной БД lavanda_raf."""

import hmac
import os

import psycopg
from psycopg import sql
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from waitress import serve


def provision_login():
    """Первый запуск на общем сервере. Таблицы создаёт отдельная роль приложения."""
    app_user = "lavanda_raf_app"
    secret = os.environ["DJANGO_SECRET_KEY"].encode()
    initial = hmac.digest(secret, app_user.encode(), "sha256").hex()
    if os.environ["PGUSER"] == app_user:
        try:
            with psycopg.connect(dbname="lavanda_raf", connect_timeout=10):
                return
        except psycopg.OperationalError:
            with psycopg.connect(dbname="lavanda_raf", password=initial, connect_timeout=10) as conn:
                verifier = conn.pgconn.encrypt_password(
                    os.environ["PGPASSWORD"].encode(), app_user.encode(), b"scram-sha-256",
                )
                conn.execute(sql.SQL("ALTER ROLE lavanda_raf_app PASSWORD {}").format(
                    sql.Literal(verifier.decode()),
                ))
            return

    with psycopg.connect(dbname="postgres", autocommit=True, connect_timeout=10) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = 'lavanda_raf'")
        if not exists.fetchone():
            conn.execute("CREATE DATABASE lavanda_raf")
    with psycopg.connect(dbname="lavanda_raf", connect_timeout=10) as conn:
        role = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (app_user,))
        if not role.fetchone():
            verifier = conn.pgconn.encrypt_password(initial.encode(), app_user.encode(), b"scram-sha-256")
            conn.execute(sql.SQL("CREATE ROLE lavanda_raf_app LOGIN PASSWORD {}").format(
                sql.Literal(verifier.decode()),
            ))
            conn.execute("REVOKE ALL ON DATABASE lavanda_raf FROM PUBLIC")
            conn.execute("GRANT CONNECT ON DATABASE lavanda_raf TO lavanda_raf_app")
            conn.execute("GRANT USAGE, CREATE ON SCHEMA public TO lavanda_raf_app")
    os.environ.update(PGUSER=app_user, PGPASSWORD=initial)


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "coffee.settings")
    provision_login()
    with psycopg.connect(dbname="lavanda_raf", connect_timeout=10) as conn:
        user, admin = conn.execute(
            "SELECT rolname, rolsuper OR rolcreatedb OR rolcreaterole FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if user != "lavanda_raf_app" or admin:
            raise RuntimeError("Нужна отдельная роль PostgreSQL без прав администратора.")
    app = get_wsgi_application()
    call_command("migrate", interactive=False)
    serve(
        app, host="0.0.0.0", port=int(os.environ["PORT"]),
        trusted_proxy="*", trusted_proxy_headers={"x-forwarded-proto"},
    )
