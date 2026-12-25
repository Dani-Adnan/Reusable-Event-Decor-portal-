"""
app.py
Start the portal from this file:   python app.py
Each function with @app.route is one page or one button of the website.
"""
import secrets
import threading
import time
import webbrowser
from datetime import date
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import validation
from database import CATEGORIES, CONDITIONS, EVENTS, MODES, Database
from photos import delete_photo, save_photo

PORT = 5000
MAX_TRIES, WAIT_SECONDS = 5, 300         # login: 5 wrong tries, then wait 5 minutes


def load_secret_key(folder):
    """The key that signs login cookies. Made once and kept out of GitHub."""
    file = folder / "secret.key"
    if not file.exists():
        file.write_text(secrets.token_hex(32))
    return file.read_text().strip()


def create_app(data_folder=None):
    app = Flask(__name__)
    data = Path(data_folder or Path(__file__).parent / "data")
    uploads = data / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    app.config.update(SECRET_KEY=load_secret_key(data),
                      MAX_CONTENT_LENGTH=6 * 1024 * 1024,       # 6 MB per form
                      SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax")
    failed_logins = {}                   # email -> list of times
    dummy_hash = generate_password_hash("not a real password")

    first = Database(data / "portal.db")
    first.create_tables()
    first.close()

    # ---------- Things that happen on every page ----------

    @app.before_request
    def before():
        if request.endpoint == "static":
            return
        g.db = Database(data / "portal.db")
        g.user = g.db.get_user(session["user_id"]) if "user_id" in session else None
        if request.method == "POST":     # stop forged forms from other websites (CSRF)
            sent, real = request.form.get("csrf", ""), session.get("csrf", "")
            if not real or not secrets.compare_digest(sent.encode(), real.encode()):
                abort(400, "This form has expired. Go back, refresh the page and try again.")

    @app.teardown_request
    def after(error):
        if "db" in g:
            g.pop("db").close()

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        return response

    @app.context_processor
    def shared():
        """Values that every HTML page can use."""
        def csrf_token():
            return session.setdefault("csrf", secrets.token_hex(16))
        user = g.get("user")
        pending = g.db.count_pending(user["id"]) if user and "db" in g else 0
        return dict(user=user, pending=pending, csrf_token=csrf_token, CATEGORIES=CATEGORIES,
                    EVENTS=EVENTS, CONDITIONS=CONDITIONS, MODES=MODES,
                    today=date.today().isoformat())

    def login_required(page):
        @wraps(page)
        def check(*args, **kwargs):
            if g.user is None:
                flash("Please log in first.", "info")
                if request.method == "GET":
                    session["next"] = request.path
                return redirect(url_for("login"))
            return page(*args, **kwargs)
        return check

    def field(name):
        return request.form.get(name, "").strip()

    def show_errors(errors):
        for message in errors:
            flash(message, "error")

    # ---------- Account ----------

    def start_session(user_id, message):
        next_page = session.get("next")
        session.clear()                  # new session after login
        session["user_id"] = user_id
        flash(message, "success")
        return redirect(next_page or url_for("home"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            values = [field(n) for n in ("name", "email", "phone", "city")]
            password = request.form.get("password", "")
            errors = validation.check_user(*values, password, request.form.get("confirm", ""))
            if not errors and g.db.get_user_by_email(values[1]):
                errors = ["An account with this email already exists."]
            if not errors:
                user_id = g.db.add_user(*values, generate_password_hash(password))
                return start_session(user_id, f"Welcome, {values[0]}! Your account is ready.")
            show_errors(errors)
        return render_template("register.html", form=request.form)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = field("email").lower()[:120]
            now = time.time()
            tries = [t for t in failed_logins.get(email, []) if now - t < WAIT_SECONDS]
            if len(tries) >= MAX_TRIES:
                flash("Too many wrong tries. Please wait 5 minutes.", "error")
                return render_template("login.html", form=request.form), 429
            user = g.db.get_user_by_email(email)
            # The password is checked even for unknown emails, so both take the same time
            correct = check_password_hash(user["password_hash"] if user else dummy_hash,
                                          request.form.get("password", ""))
            if user and correct:
                failed_logins.pop(email, None)
                return start_session(user["id"], f"Welcome back, {user['name']}!")
            failed_logins[email] = tries + [now]
            flash("Email or password is wrong.", "error")
        return render_template("login.html", form=request.form)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("home"))

    # ---------- Items ----------

    @app.get("/")
    def home():
        names = ("text", "category", "event", "mode", "city")
        filters = {n: request.args.get(n, "").strip()[:80] for n in names}
        return render_template("home.html", items=g.db.search_items(**filters), filters=filters)

    @app.get("/photo/<name>")
    def photo(name):
        return send_from_directory(uploads, name, max_age=86400)

    @app.get("/item/<int:item_id>")
    def item_page(item_id):
        item = g.db.get_item(item_id) or abort(404)
        mine = g.user is not None and g.user["id"] == item["owner_id"]
        offers, asked = [], False
        if g.user and not mine:
            offers = g.db.items_of(g.user["id"], only_available=True)
            asked = g.db.has_open_request(item_id, g.user["id"])
        return render_template("item.html", item=item, mine=mine, offers=offers, asked=asked)

    def read_item_form():
        names = ("title", "category", "event", "condition", "mode", "quantity", "city",
                 "description")
        return {n: field(n) for n in names}

    def my_item(item_id):
        """Return the item only if the logged-in user owns it."""
        item = g.db.get_item(item_id) or abort(404)
        if item["owner_id"] != g.user["id"]:
            abort(403)
        return item

    def save_form(old=None):
        """Used by Add and Edit. Returns the item id, or None if there are errors."""
        item = read_item_form()
        errors = validation.check_item(item)
        item["photo"] = old["photo"] if old else ""
        upload = request.files.get("photo")
        if not errors and upload and upload.filename:
            new_photo = save_photo(upload, uploads)
            if new_photo is None:
                errors = ["The photo must be a JPG, PNG or WebP picture."]
            else:
                item["photo"] = new_photo
        if errors:
            show_errors(errors)
            return None
        item["quantity"] = int(item["quantity"])
        if old is None:
            return g.db.add_item(g.user["id"], item)
        g.db.update_item(old, item)
        if old["photo"] != item["photo"]:
            delete_photo(old["photo"], uploads)
        return old["id"]

    @app.route("/item/add", methods=["GET", "POST"])
    @login_required
    def add_item():
        if request.method == "POST":
            item_id = save_form()
            if item_id:
                flash("Your decoration is now listed.", "success")
                return redirect(url_for("item_page", item_id=item_id))
        form = request.form or {"city": g.user["city"], "quantity": "1"}
        return render_template("item_form.html", form=form, item=None)

    @app.route("/item/<int:item_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_item(item_id):
        item = my_item(item_id)
        if item["status"] != "Available":
            flash("You can only edit an item while it is available.", "error")
            return redirect(url_for("my_items"))
        if request.method == "POST" and save_form(item):
            flash("Changes saved.", "success")
            return redirect(url_for("item_page", item_id=item_id))
        return render_template("item_form.html", form=request.form or item, item=item)

    @app.post("/item/<int:item_id>/delete")
    @login_required
    def delete_item(item_id):
        item = my_item(item_id)
        if item["status"] == "Reserved":
            flash("This item has an accepted request. Finish or cancel it first.", "error")
        else:
            g.db.delete_item(item_id)
            delete_photo(item["photo"], uploads)
            flash("Item deleted.", "success")
        return redirect(url_for("my_items"))

    @app.get("/my-items")
    @login_required
    def my_items():
        return render_template("my_items.html", items=g.db.items_of(g.user["id"]))

    # ---------- Requests ----------

    @app.post("/item/<int:item_id>/request")
    @login_required
    def send_request(item_id):
        item = g.db.get_item(item_id) or abort(404)
        message, start, end, offered = field("message"), "", "", None
        errors = []
        if item["owner_id"] == g.user["id"]:
            errors.append("This is your own item.")
        elif item["status"] != "Available":
            errors.append("This item is no longer available.")
        elif g.db.has_open_request(item_id, g.user["id"]):
            errors.append("You have already asked for this item.")
        elif len(message) > 300:
            errors.append("Message must be 300 characters or less.")
        elif item["mode"] == "Borrow":
            start, end = field("start_date"), field("end_date")
            errors = validation.check_dates(start, end)
        elif item["mode"] == "Swap":
            mine = {str(i["id"]) for i in g.db.items_of(g.user["id"], only_available=True)}
            if field("offered") in mine:
                offered = int(field("offered"))
            else:
                errors.append("Choose one of your own items to offer.")
        if errors:
            show_errors(errors)
            return redirect(url_for("item_page", item_id=item_id))
        g.db.add_request(item, g.user["id"], offered, start, end, message)
        flash("Request sent. You will see the answer on this page.", "success")
        return redirect(url_for("requests_page") + "#sent")

    @app.get("/requests")
    @login_required
    def requests_page():
        return render_template("requests.html", received=g.db.requests_received(g.user["id"]),
                               sent=g.db.requests_sent(g.user["id"]))

    @app.post("/request/<int:request_id>/<action>")
    @login_required
    def answer_request(request_id, action):
        req = g.db.get_request(request_id) or abort(404)
        is_owner = req["owner_id"] == g.user["id"]
        is_requester = req["requester_id"] == g.user["id"]
        if not (is_owner or is_requester):
            abort(403)
        # (who may do it, what the status must be now)
        rules = {"accept": (is_owner, ["Pending"]),
                 "decline": (is_owner, ["Pending"]),
                 "complete": (is_owner, ["Accepted"]),
                 "cancel": (is_requester or req["status"] == "Accepted",
                            ["Pending", "Accepted"])}
        allowed, statuses = rules.get(action) or abort(404)
        if not allowed:
            abort(403)
        if req["status"] not in statuses:
            flash("This request has already changed.", "error")
        elif action == "accept":
            if g.db.accept_request(req):
                flash("Accepted. You can now see each other's phone number and email.", "success")
            else:
                flash("One of the items is no longer available.", "error")
        elif action == "decline":
            g.db.set_request_status(request_id, "Declined")
            flash("Request declined.", "success")
        elif action == "complete":
            g.db.finish_request(req, "Completed")
            flash("Done. Thank you for reusing!", "success")
        elif req["status"] == "Accepted":
            g.db.finish_request(req, "Cancelled")
            flash("Exchange cancelled. The item is available again.", "success")
        else:
            g.db.set_request_status(request_id, "Cancelled")
            flash("Request cancelled.", "success")
        return redirect(url_for("requests_page"))

    # ---------- Error pages ----------

    def error_page(error):
        texts = {403: "You are not allowed to do this.", 404: "This page does not exist.",
                 413: "The photo is too big. The limit is 6 MB."}
        return render_template("error.html", code=error.code,
                               text=texts.get(error.code, error.description)), error.code

    for code in (400, 403, 404, 405, 413):
        app.register_error_handler(code, error_page)

    return app


if __name__ == "__main__":
    address = f"http://127.0.0.1:{PORT}"
    print(f"\nPortal is running at {address}\nKeep this window open. Press Ctrl+C to stop.\n")
    threading.Timer(1.5, webbrowser.open, [address]).start()
    create_app().run(host="127.0.0.1", port=PORT)      # only this computer can open it
