"""Запуск на Render. Миграции выполняются только в отдельной БД lavanda_raf."""

import os

import psycopg
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from waitress import serve


def ensure_database():
    with psycopg.connect(dbname="postgres", autocommit=True, connect_timeout=10) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = 'lavanda_raf'")
        if not exists.fetchone():
            conn.execute("CREATE DATABASE lavanda_raf")


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "coffee.settings")
    ensure_database()
    app = get_wsgi_application()
    call_command("migrate", interactive=False)
    serve(
        app, host="0.0.0.0", port=int(os.environ["PORT"]),
        trusted_proxy="*", trusted_proxy_headers={"x-forwarded-proto"},
    )
