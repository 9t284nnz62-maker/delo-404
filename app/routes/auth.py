from urllib.parse import urlparse

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_user,
    logout_user,
)

from ..extensions import db
from ..models import User

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_redirect(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and parsed.path.startswith("/")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if len(username) < 3 or len(username) > 32:
            flash("Имя пользователя должно быть от 3 до 32 символов.", "info")
            return render_template("register.html", username=username)

        if len(password) < 6:
            flash("Пароль должен быть не короче 6 символов.", "info")
            return render_template("register.html", username=username)

        if password != confirm:
            flash("Пароли не совпадают.", "info")
            return render_template("register.html", username=username)

        if User.query.filter_by(username=username).first():
            flash("Такое имя уже занято.", "info")
            return render_template("register.html", username=username)

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Регистрация успешна. Добро пожаловать в архив!", "success")

        next_url = request.args.get("next")
        if _is_safe_redirect(next_url):
            return redirect(next_url)
        return redirect(url_for("main.index"))

    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash("Неверное имя пользователя или пароль.", "info")
            return render_template("login.html", username=username)

        login_user(user)
        flash("Вы вошли в систему.", "success")

        next_url = request.args.get("next")
        if _is_safe_redirect(next_url):
            return redirect(next_url)
        return redirect(url_for("main.index"))

    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("main.index"))