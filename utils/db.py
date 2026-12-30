"""Shared MySQL connection and transaction handling."""

import os
from contextlib import contextmanager

import pymysql
from dotenv import load_dotenv
from pymysql.constants import CLIENT
from pymysql.cursors import DictCursor

from utils.path_tool import get_abs_path

load_dotenv(get_abs_path(".env"))


def get_db_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "diet_nutrition"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        client_flag=CLIENT.FOUND_ROWS,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
    )


@contextmanager
def db_cursor(*, write=False):
    with get_db_connection() as connection:
        try:
            with connection.cursor() as cursor:
                yield cursor
            if write:
                connection.commit()
        except Exception:
            if write:
                connection.rollback()
            raise


def query_db(sql, params=None, fetch_one=False):
    with db_cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone() if fetch_one else cursor.fetchall()


def execute_db(sql, params=None):
    with db_cursor(write=True) as cursor:
        return cursor.execute(sql, params)
