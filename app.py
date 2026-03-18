from flask import Flask
from dotenv import load_dotenv

from src.controllers.link_controller import link_bp
from src.services.link_service import DatabaseError, initialize_storage


def create_app() -> Flask:
	load_dotenv()
	app = Flask(__name__, template_folder="src/templates")
	app.config["SECRET_KEY"] = "shortener-secret-key"
	app.register_blueprint(link_bp)

	with app.app_context():
		try:
			initialize_storage()
		except DatabaseError as exc:
			print(f"[ERROR] {exc}")

	return app


app = create_app()


if __name__ == "__main__":
	app.run(debug=True)
