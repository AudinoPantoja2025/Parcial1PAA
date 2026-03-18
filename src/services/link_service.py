import base64
import binascii
import re
import secrets
import string
from urllib.parse import urlparse, urlunparse

import pymysql
from pymongo.errors import PyMongoError

from src.models.link_model import (
    ensure_mysql_table,
    find_mongo_by_short_codes,
    find_mysql_by_original_url,
    find_mysql_by_short_code,
    insert_mysql_link,
    list_mysql_links,
    upsert_mongo_metadata,
)


SHORT_CODE_SIZE = 6
DATA_IMAGE_BASE64_PREFIX_RE = re.compile(
    r"^data:image/[a-zA-Z0-9.+-]+;base64,",
    re.IGNORECASE,
)


class LinkServiceError(Exception):
    pass


class ValidationError(LinkServiceError):
    pass


class DuplicateURLError(LinkServiceError):
    pass


class DatabaseError(LinkServiceError):
    pass


def initialize_storage() -> None:
    try:
        ensure_mysql_table()
    except pymysql.MySQLError as exc:
        raise DatabaseError("No fue posible inicializar la tabla en MySQL.") from exc


def validate_link_payload(original_url: str, image_url: str, description: str) -> None:
    if not original_url or not image_url or not description:
        raise ValidationError("Todos los campos son obligatorios.")

    if not is_valid_url(original_url):
        raise ValidationError("La URL original no tiene un formato valido.")

    if not is_valid_image_input(image_url):
        raise ValidationError("La URL de la imagen no tiene un formato valido.")


def is_valid_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    if not parsed.netloc:
        return False
    return bool(re.match(r"^[a-zA-Z0-9.-]+(?::\d+)?$", parsed.netloc))


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()

    path = parsed.path or ""
    if path == "/":
        path = ""

    # Fragment does not affect the resource in HTTP requests, so we ignore it
    # to prevent duplicate entries with only anchor differences.
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def is_valid_image_input(value: str) -> bool:
    if is_valid_url(value):
        return True

    if not DATA_IMAGE_BASE64_PREFIX_RE.match(value):
        return False

    _, encoded_data = value.split(",", 1)

    # In form-urlencoded payloads, '+' can arrive as spaces. Restore them first.
    encoded_data = encoded_data.replace(" ", "+")
    encoded_data = re.sub(r"\s+", "", encoded_data)
    if not encoded_data:
        return False

    try:
        base64.b64decode(encoded_data, validate=True)
        return True
    except (binascii.Error, ValueError):
        return False


def _generate_short_code() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(SHORT_CODE_SIZE))


def _generate_unique_short_code(max_attempts: int = 10) -> str:
    for _ in range(max_attempts):
        candidate = _generate_short_code()
        existing = find_mysql_by_short_code(candidate)
        if not existing:
            return candidate
    raise DatabaseError("No se pudo generar un codigo corto unico. Intente de nuevo.")


def create_short_link(original_url: str, image_url: str, description: str) -> str:
    validate_link_payload(original_url, image_url, description)
    normalized_original_url = normalize_url(original_url)

    try:
        if find_mysql_by_original_url(original_url, normalized_original_url):
            raise DuplicateURLError("La URL original ya esta registrada.")

        short_code = _generate_unique_short_code()
        insert_mysql_link(original_url, short_code, normalized_original_url)
        upsert_mongo_metadata(short_code, image_url, description)
        return short_code
    except DuplicateURLError:
        raise
    except pymysql.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise DuplicateURLError("La URL original ya esta registrada.") from exc
        raise DatabaseError("Error al guardar la informacion en MySQL.") from exc
    except pymysql.MySQLError as exc:
        raise DatabaseError("Error al guardar la informacion en MySQL.") from exc
    except PyMongoError as exc:
        raise DatabaseError("Error al guardar la informacion complementaria en MongoDB.") from exc


def get_original_url(short_code: str):
    try:
        row = find_mysql_by_short_code(short_code)
        return row["original_url"] if row else None
    except pymysql.MySQLError as exc:
        raise DatabaseError("Error al consultar MySQL.") from exc


def get_links_with_metadata(base_url: str):
    try:
        mysql_rows = list_mysql_links()
        short_codes = [row["short_code"] for row in mysql_rows]
        mongo_docs = find_mongo_by_short_codes(short_codes)
        metadata_map = {doc["short_code"]: doc for doc in mongo_docs}

        links = []
        for row in mysql_rows:
            metadata = metadata_map.get(row["short_code"], {})
            links.append(
                {
                    "id": row["id"],
                    "original_url": row["original_url"],
                    "short_code": row["short_code"],
                    "short_url": f"{base_url.rstrip('/')}/{row['short_code']}",
                    "image_url": metadata.get("image_url", ""),
                    "description": metadata.get("description", ""),
                }
            )
        return links
    except pymysql.MySQLError as exc:
        raise DatabaseError("Error al leer enlaces desde MySQL.") from exc
    except PyMongoError as exc:
        raise DatabaseError("Error al leer metadatos desde MongoDB.") from exc
