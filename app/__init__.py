from datetime import datetime

from flask import Flask

from .config import Config
from .extensions import db, login_manager
from .models import User


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    from .routes.auth import bp as auth_bp
    from .routes.game import bp as game_bp
    from .routes.main import bp as main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(game_bp)

    @app.context_processor
    def inject_globals():
        return {"current_year": datetime.now().year}

    with app.app_context():
        db.create_all()

    return app