import pymysql
from pymongo.errors import PyMongoError

from src.config.mongo_connection import get_mongo_connection
from src.config.mysql_connection import get_mysql_connection


MYSQL_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS links (
    id INT AUTO_INCREMENT PRIMARY KEY,
    original_url VARCHAR(2048) NOT NULL,
    original_url_hash CHAR(64) NOT NULL UNIQUE,
    short_code VARCHAR(20) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""


def ensure_mysql_table() -> None:
    connection = get_mysql_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(MYSQL_TABLE_SQL)
        connection.commit()
    finally:
        connection.close()


def find_mysql_by_original_url(original_url: str, normalized_original_url: str):
    connection = get_mysql_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, original_url, short_code
                FROM links
                WHERE original_url = %s
                   OR original_url_hash = SHA2(%s, 256)
                """,
                (original_url, normalized_original_url),
            )
            return cursor.fetchone()
    finally:
        connection.close()


def find_mysql_by_short_code(short_code: str):
    connection = get_mysql_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, original_url, short_code FROM links WHERE short_code = %s",
                (short_code,),
            )
            return cursor.fetchone()
    finally:
        connection.close()


def insert_mysql_link(original_url: str, short_code: str, normalized_original_url: str) -> None:
    connection = get_mysql_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO links (original_url, original_url_hash, short_code)
                VALUES (%s, SHA2(%s, 256), %s)
                """,
                (original_url, normalized_original_url, short_code),
            )
        connection.commit()
    finally:
        connection.close()


def list_mysql_links():
    connection = get_mysql_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, original_url, short_code FROM links ORDER BY id DESC"
            )
            return cursor.fetchall()
    finally:
        connection.close()


def upsert_mongo_metadata(short_code: str, image_url: str, description: str) -> None:
    db = get_mongo_connection()
    try:
        db.link_metadata.update_one(
            {"short_code": short_code},
            {
                "$set": {
                    "short_code": short_code,
                    "image_url": image_url,
                    "description": description,
                }
            },
            upsert=True,
        )
    except PyMongoError:
        raise


def find_mongo_by_short_codes(short_codes: list[str]):
    if not short_codes:
        return []

    db = get_mongo_connection()
    try:
        return list(db.link_metadata.find({"short_code": {"$in": short_codes}}, {"_id": 0}))
    except PyMongoError:
        raise
