"""
database.py
All work with the SQLite database happens in this file.
The ? marks keep user text separate from SQL. This stops SQL injection.
"""
import sqlite3

CATEGORIES = ["Lights", "Flowers", "Backdrops", "Lanterns", "Table decor", "Balloons and props"]
EVENTS = ["Wedding", "Mehndi", "Birthday", "Eid", "School or office", "Any event"]
CONDITIONS = ["Like new", "Good", "Used"]
MODES = ["Borrow", "Swap", "Free"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    phone         TEXT NOT NULL,
    city          TEXT NOT NULL,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT NOT NULL,
    category    TEXT NOT NULL,
    event       TEXT NOT NULL,
    condition   TEXT NOT NULL,
    mode        TEXT NOT NULL CHECK (mode IN ('Borrow', 'Swap', 'Free')),
    quantity    INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 999),
    city        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    photo       TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'Available'
                CHECK (status IN ('Available', 'Reserved', 'Gone')),
    date_added  TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);
CREATE TABLE IF NOT EXISTS requests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id         INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    requester_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    offered_item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
    mode            TEXT NOT NULL,
    start_date      TEXT NOT NULL DEFAULT '',
    end_date        TEXT NOT NULL DEFAULT '',
    message         TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN ('Pending', 'Accepted', 'Declined', 'Cancelled', 'Completed')),
    date_sent       TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);
"""

REQUEST_QUERY = """
    SELECT r.*, i.title, i.owner_id, i.category, i.photo,
           o.name AS owner_name, o.phone AS owner_phone, o.email AS owner_email,
           u.name AS requester_name, u.phone AS requester_phone,
           u.email AS requester_email, u.city AS requester_city,
           f.title AS offered_title
    FROM requests r
    JOIN items i ON i.id = r.item_id
    JOIN users o ON o.id = i.owner_id
    JOIN users u ON u.id = r.requester_id
    LEFT JOIN items f ON f.id = r.offered_item_id
"""


class Database:
    def __init__(self, path):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row             # use row["name"]
        self.conn.execute("PRAGMA foreign_keys = ON")

    def create_tables(self):
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    def one(self, sql, values=()):
        return self.conn.execute(sql, values).fetchone()

    def all(self, sql, values=()):
        return self.conn.execute(sql, values).fetchall()

    # ---------- Users ----------

    def add_user(self, name, email, phone, city, password_hash):
        with self.conn:
            return self.conn.execute(
                "INSERT INTO users (name, email, phone, city, password_hash) "
                "VALUES (?, ?, ?, ?, ?)", (name, email, phone, city, password_hash)).lastrowid

    def get_user(self, user_id):
        return self.one("SELECT * FROM users WHERE id = ?", (user_id,))

    def get_user_by_email(self, email):
        return self.one("SELECT * FROM users WHERE email = ?", (email,))

    # ---------- Items ----------

    def add_item(self, owner_id, item):
        with self.conn:
            return self.conn.execute("""
                INSERT INTO items (owner_id, title, category, event, condition, mode,
                                   quantity, city, description, photo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (owner_id, item["title"], item["category"], item["event"],
                 item["condition"], item["mode"], item["quantity"], item["city"],
                 item["description"], item["photo"])).lastrowid

    def update_item(self, old, item):
        with self.conn:
            self.conn.execute("""
                UPDATE items SET title=?, category=?, event=?, condition=?, mode=?,
                                 quantity=?, city=?, description=?, photo=? WHERE id=?""",
                (item["title"], item["category"], item["event"], item["condition"],
                 item["mode"], item["quantity"], item["city"], item["description"],
                 item["photo"], old["id"]))
            if item["mode"] != old["mode"]:     # old requests no longer make sense
                self.conn.execute("UPDATE requests SET status='Declined' "
                                  "WHERE item_id=? AND status='Pending'", (old["id"],))

    def delete_item(self, item_id):
        with self.conn:
            self.conn.execute("UPDATE requests SET status='Cancelled' "
                              "WHERE offered_item_id=? AND status='Pending'", (item_id,))
            self.conn.execute("DELETE FROM items WHERE id=?", (item_id,))

    def get_item(self, item_id):
        return self.one("""SELECT i.*, u.name AS owner_name FROM items i
                           JOIN users u ON u.id = i.owner_id WHERE i.id = ?""", (item_id,))

    def search_items(self, text="", category="", event="", mode="", city=""):
        sql = ("SELECT i.*, u.name AS owner_name FROM items i "
               "JOIN users u ON u.id = i.owner_id WHERE i.status = 'Available'")
        values = []
        if text:
            sql += " AND (i.title LIKE ? OR i.description LIKE ?)"
            values += [f"%{text}%"] * 2
        if city:
            sql += " AND i.city LIKE ?"
            values.append(f"%{city}%")
        for column, value in (("category", category), ("event", event), ("mode", mode)):
            if value:
                sql += f" AND i.{column} = ?"   # column names come from this line, not the user
                values.append(value)
        return self.all(sql + " ORDER BY i.id DESC", values)

    def items_of(self, owner_id, only_available=False):
        extra = " AND status = 'Available'" if only_available else ""
        return self.all(f"SELECT * FROM items WHERE owner_id = ?{extra} ORDER BY id DESC",
                        (owner_id,))

    # ---------- Requests ----------

    def add_request(self, item, requester_id, offered_id, start, end, message):
        with self.conn:
            return self.conn.execute("""
                INSERT INTO requests (item_id, requester_id, offered_item_id, mode,
                                      start_date, end_date, message)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (item["id"], requester_id, offered_id, item["mode"], start, end,
                 message)).lastrowid

    def get_request(self, request_id):
        return self.one(REQUEST_QUERY + " WHERE r.id = ?", (request_id,))

    def requests_received(self, user_id):
        return self.all(REQUEST_QUERY + " WHERE i.owner_id = ? ORDER BY r.id DESC", (user_id,))

    def requests_sent(self, user_id):
        return self.all(REQUEST_QUERY + " WHERE r.requester_id = ? ORDER BY r.id DESC", (user_id,))

    def count_pending(self, user_id):
        return self.one("SELECT COUNT(*) AS n FROM requests r JOIN items i ON i.id = r.item_id "
                        "WHERE i.owner_id = ? AND r.status = 'Pending'", (user_id,))["n"]

    def has_open_request(self, item_id, user_id):
        return self.one("SELECT 1 FROM requests WHERE item_id=? AND requester_id=? "
                        "AND status IN ('Pending', 'Accepted')", (item_id, user_id)) is not None

    def set_request_status(self, request_id, status):
        with self.conn:
            self.conn.execute("UPDATE requests SET status=? WHERE id=?", (status, request_id))

    def accept_request(self, req):
        """Accept one request and reserve its item(s). Returns False if not possible."""
        ids = [req["item_id"]]
        if req["mode"] == "Swap":
            if req["offered_item_id"] is None:
                return False
            ids.append(req["offered_item_id"])
        for item_id in ids:
            if self.get_item(item_id)["status"] != "Available":
                return False
        with self.conn:         # all of these changes happen together, or none of them
            self.conn.execute("UPDATE requests SET status='Accepted' WHERE id=?", (req["id"],))
            for item_id in ids:
                self.conn.execute("UPDATE items SET status='Reserved' WHERE id=?", (item_id,))
                self.conn.execute("UPDATE requests SET status='Declined' "
                                  "WHERE item_id=? AND status='Pending'", (item_id,))
                self.conn.execute("UPDATE requests SET status='Cancelled' "
                                  "WHERE offered_item_id=? AND status='Pending'", (item_id,))
        return True

    def finish_request(self, req, status):
        """End an accepted request: status is 'Completed' or 'Cancelled'.

        A borrowed item comes back and is available again. A swapped or free
        item has a new owner, so it leaves the portal.
        """
        gone = status == "Completed" and req["mode"] != "Borrow"
        with self.conn:
            self.conn.execute("UPDATE requests SET status=? WHERE id=?", (status, req["id"]))
            self.conn.execute("UPDATE items SET status=? WHERE id IN (?, ?)",
                              ("Gone" if gone else "Available",
                               req["item_id"], req["offered_item_id"]))
