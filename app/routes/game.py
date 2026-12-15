from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from ..data import get_case
from ..extensions import db
from ..models import CaseProgress

bp = Blueprint("game", __name__, url_prefix="/case")


def _get_progress(case_id: str) -> CaseProgress:
    prog = CaseProgress.query.filter_by(
        user_id=current_user.id,
        case_id=case_id,
    ).first()

    if prog is None:
        prog = CaseProgress(
            user_id=current_user.id,
            case_id=case_id,
            studied=[],
            checks=[],
            comparisons=[],
            search_done=False,
        )
        db.session.add(prog)
        db.session.commit()

    return prog


def _get_state(prog: CaseProgress) -> dict:
    return {
        "studied": set(prog.studied or []),
        "checks": set(prog.checks or []),
        "comparisons": set(prog.comparisons or []),
        "search_done": bool(prog.search_done),
        "search_found": prog.search_found,
    }


def _add(prog: CaseProgress, attr: str, item: str) -> bool:
    values = list(getattr(prog, attr) or [])
    if item in values:
        return False
    values.append(item)
    setattr(prog, attr, values)
    db.session.commit()
    return True


def _reset_progress(prog: CaseProgress) -> None:
    prog.studied = []
    prog.checks = []
    prog.comparisons = []
    prog.search_done = False
    prog.search_found = None
    prog.last_accusation = None
    prog.result_data = None
    db.session.commit()


def _unlocked_materials(case: dict, state: dict) -> set[str]:
    available = {
        mid for mid, mat in case["materials"].items()
        if mat.get("available")
    }

    for ch in case.get("checks", []):
        if ch["id"] in state["checks"] and ch.get("gives"):
            available.add(ch["gives"])

    search = case.get("search")
    if search and state["search_done"] and search.get("gives"):
        available.add(search["gives"])

    return available


@bp.route("/<case_id>")
@login_required
def case_view(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    prog = _get_progress(case_id)
    state = _get_state(prog)
    available = _unlocked_materials(case, state)

    studied_available = sum(1 for mid in available if mid in state["studied"])
    total_available = len(available)
    progress_pct = (
        int(studied_available / total_available * 100)
        if total_available else 0
    )

    materials = []
    for mid, mat in case["materials"].items():
        m = dict(mat)
        m["available_now"] = mid in available
        materials.append(m)

    checks = []
    for ch in case.get("checks", []):
        c = dict(ch)
        c["done"] = ch["id"] in state["checks"]
        c["can_run"] = (
            not c["done"]
            and all(req in state["studied"] for req in ch.get("requires", []))
        )
        checks.append(c)

    comparisons = []
    for comp in case.get("comparisons", []):
        c = dict(comp)
        c["done"] = comp["id"] in state["comparisons"]
        c["can_compare"] = all(m in state["studied"] for m in comp["pair"])
        comparisons.append(c)

    search = None
    if case.get("search"):
        search = dict(case["search"])
        search["done"] = state["search_done"]
        search["found"] = state["search_found"]
        search["can_run"] = (
            not state["search_done"]
            and all(
                req in state["studied"]
                for req in search.get("requires", [])
            )
        )

    studied_list = [
        case["materials"][mid]
        for mid in state["studied"]
        if mid in case["materials"]
    ]

    return render_template(
        "case.html",
        case=case,
        studied=state["studied"],
        studied_list=studied_list,
        available=available,
        materials=materials,
        checks=checks,
        comparisons=comparisons,
        search=search,
        progress={
            "pct": progress_pct,
            "studied": studied_available,
            "total": total_available,
        },
    )


@bp.route("/<case_id>/study/<material_id>", methods=["POST"])
@login_required
def study_material(case_id: str, material_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    if material_id not in case["materials"]:
        abort(404)

    prog = _get_progress(case_id)
    state = _get_state(prog)
    available = _unlocked_materials(case, state)

    if material_id not in available:
        abort(404)

    _add(prog, "studied", material_id)

    return redirect(
        url_for("game.case_view", case_id=case_id, tab="evidence")
        + f"#m-{material_id}"
    )


@bp.route("/<case_id>/check/<check_id>", methods=["POST"])
@login_required
def run_check(case_id: str, check_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    check = next(
        (c for c in case.get("checks", []) if c["id"] == check_id),
        None,
    )
    if not check:
        abort(404)

    prog = _get_progress(case_id)
    state = _get_state(prog)

    if check_id in state["checks"]:
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="checks")
        )

    if not all(req in state["studied"] for req in check.get("requires", [])):
        flash("Сначала изучите необходимые улики для этой проверки.", "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="checks")
        )

    _add(prog, "checks", check_id)
    if check.get("gives"):
        _add(prog, "studied", check["gives"])

    flash(check.get("result_text", "Проверка выполнена."), "success")
    return redirect(
        url_for("game.case_view", case_id=case_id, tab="checks")
    )


@bp.route("/<case_id>/compare", methods=["POST"])
@login_required
def compare(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    left = request.form.get("left", "")
    right = request.form.get("right", "")

    prog = _get_progress(case_id)
    state = _get_state(prog)

    if not left or not right or left == right:
        flash("Выберите две разные улики.", "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="compare")
        )

    if left not in state["studied"] or right not in state["studied"]:
        flash("Можно сравнивать только изученные улики.", "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="compare")
        )

    pair_set = {left, right}
    matched = None
    for comp in case.get("comparisons", []):
        if set(comp["pair"]) == pair_set:
            matched = comp
            break

    if not matched:
        flash("Прямой связи между этими уликами не установлено.", "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="compare")
        )

    if matched["id"] in state["comparisons"]:
        flash("Это сопоставление уже выполнено.", "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="compare")
        )

    _add(prog, "comparisons", matched["id"])
    flash(
        f"Сопоставление выполнено: {matched['conclusion']}",
        "success",
    )
    return redirect(
        url_for("game.case_view", case_id=case_id, tab="compare")
    )


@bp.route("/<case_id>/search", methods=["POST"])
@login_required
def run_search(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    search = case.get("search")
    if not search:
        abort(404)

    prog = _get_progress(case_id)
    state = _get_state(prog)

    if state["search_done"]:
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="search")
        )

    if not all(req in state["studied"] for req in search.get("requires", [])):
        flash(search.get("not_enough", "Осмотр пока невозможен."), "info")
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="search")
        )

    zone = request.form.get("zone", "")
    container = request.form.get("container", "")
    item = request.form.get("item", "")

    if zone != search["correct_zone"]:
        flash(
            search.get("wrong_zone", "В этой зоне ничего не обнаружено."),
            "info",
        )
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="search")
        )

    if container != search["correct_container"]:
        flash(
            search.get("wrong_container", "В этом контейнере ничего нет."),
            "info",
        )
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="search")
        )

    if item != search["correct_item"]:
        flash(
            search.get("wrong_item", "Этот предмет не относится к делу."),
            "info",
        )
        return redirect(
            url_for("game.case_view", case_id=case_id, tab="search")
        )

    prog.search_done = True
    prog.search_found = search["gives"]
    db.session.commit()

    if search.get("gives"):
        _add(prog, "studied", search["gives"])

    flash(search.get("success_text", "Осмотр выполнен."), "success")
    return redirect(
        url_for("game.case_view", case_id=case_id, tab="search")
    )


@bp.route("/<case_id>/reset", methods=["POST"])
@login_required
def reset_case(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    prog = _get_progress(case_id)
    _reset_progress(prog)

    return redirect(url_for("game.case_view", case_id=case_id))


@bp.route("/<case_id>/accuse", methods=["GET", "POST"])
@login_required
def accuse(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    prog = _get_progress(case_id)
    state = _get_state(prog)

    if request.method == "POST":
        accused_id = request.form.get("suspect", "")
        motive = request.form.get("motive", "")
        method = request.form.get("method", "")
        hiding = request.form.get("hiding", "")
        evidence = request.form.getlist("evidence")

        prog.last_accusation = {
            "suspect": accused_id,
            "motive": motive,
            "method": method,
            "hiding": hiding,
            "evidence": evidence,
        }

        sol = case["solution"]
        required = set(sol.get("required_evidence", []))
        submitted_evidence = set(evidence)

        if accused_id != sol["accused"]:
            result_type = "wrong"
        elif not required.issubset(submitted_evidence):
            result_type = "insufficient"
        elif not (
            motive == sol["motive"]
            and method == sol["method"]
            and hiding == sol["hiding"]
        ):
            result_type = "partial"
        else:
            result_type = "full"

        errors = []
        if result_type == "partial":
            if motive != sol["motive"]:
                errors.append({
                    "label": "Мотив",
                    "hint": sol.get("partial_hints", {}).get("motive", ""),
                })
            if method != sol["method"]:
                errors.append({
                    "label": "Способ",
                    "hint": sol.get("partial_hints", {}).get("method", ""),
                })
            if hiding != sol["hiding"]:
                errors.append({
                    "label": "Место сокрытия",
                    "hint": sol.get("partial_hints", {}).get("hiding", ""),
                })

        missing = []
        if result_type == "insufficient":
            for mid in sol.get("required_evidence", []):
                if mid not in submitted_evidence:
                    mat = case["materials"].get(mid, {})
                    missing.append({
                        "label": f"{mid.upper()} · {mat.get('title', mid)}",
                        "hint": sol.get("evidence_hints", {}).get(mid, ""),
                    })

        prog.result_data = {
            "type": result_type,
            "errors": errors,
            "missing": missing,
        }
        db.session.commit()

        return redirect(url_for("game.result", case_id=case_id))

    prev = prog.last_accusation or {}
    studied_list = [
        case["materials"][mid]
        for mid in state["studied"]
        if mid in case["materials"]
    ]

    return render_template(
        "accuse.html",
        case=case,
        studied=state["studied"],
        studied_materials=studied_list,
        options=case.get("solution_options", {}),
        prev=prev,
    )


@bp.route("/<case_id>/result")
@login_required
def result(case_id: str):
    case = get_case(case_id)
    if not case:
        abort(404)

    prog = _get_progress(case_id)
    result_data = prog.result_data

    if not result_data:
        return redirect(url_for("game.case_view", case_id=case_id))

    return render_template(
        "result.html",
        case=case,
        result_type=result_data.get("type", "wrong"),
        errors=result_data.get("errors", []),
        missing=result_data.get("missing", []),
    )