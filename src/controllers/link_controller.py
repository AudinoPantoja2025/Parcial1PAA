from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from src.services.link_service import (
    DatabaseError,
    DuplicateURLError,
    ValidationError,
    create_short_link,
    get_links_with_metadata,
    get_original_url,
)


link_bp = Blueprint("links", __name__)


@link_bp.get("/")
def home():
    return render_template("home.html")


@link_bp.post("/enlaces")
def store_link():
    original_url = request.form.get("original_url", "").strip()
    image_url = request.form.get("image_url", "").strip()
    description = request.form.get("description", "").strip()

    current_app.logger.info(
        "POST /enlaces recibido (original_url=%s, image_url=%s, description_len=%s)",
        bool(original_url),
        bool(image_url),
        len(description),
    )

    try:
        short_code = create_short_link(original_url, image_url, description)
        short_url = f"{request.host_url.rstrip('/')}/{short_code}"
        flash(f"Enlace creado correctamente: {short_url}", "success")
    except ValidationError as exc:
        flash(str(exc), "danger")
    except DuplicateURLError as exc:
        flash(str(exc), "warning")
    except DatabaseError as exc:
        current_app.logger.exception("Error en persistencia durante POST /enlaces")
        flash(str(exc), "danger")

    return redirect(url_for("links.home"))


@link_bp.get("/enlaces")
def list_links():
    try:
        links = get_links_with_metadata(request.host_url)
        return render_template("links.html", links=links)
    except DatabaseError as exc:
        flash(str(exc), "danger")
        return render_template("links.html", links=[])


@link_bp.get("/<short_code>")
def redirect_to_original(short_code: str):
    try:
        original_url = get_original_url(short_code)
    except DatabaseError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("links.home"))

    if not original_url:
        flash("El enlace corto no existe.", "warning")
        return redirect(url_for("links.home"))

    return redirect(original_url)
