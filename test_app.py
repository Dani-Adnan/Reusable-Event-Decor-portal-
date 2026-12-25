"""
test_app.py
Automatic tests. Run:   python -m unittest -v
They use a temporary folder, so your real data is safe.
"""
import io
import re
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from app import create_app
from database import Database

TODAY = date.today().isoformat()
LATER = (date.today() + timedelta(days=3)).isoformat()


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.app = create_app(self.folder)
        self.db = Database(self.folder / "portal.db")
        self.ali, self.sara = self.new_user("ali"), self.new_user("sara")

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    # ---------- helpers ----------

    def post(self, client, url, **data):
        page = client.get("/login").get_data(as_text=True)
        data["csrf"] = re.search(r'name="csrf" value="(\w+)"', page).group(1)
        reply = client.post(url, data=data, follow_redirects=True,
                            content_type="multipart/form-data")
        return reply.get_data(as_text=True)

    def new_user(self, name):
        client = self.app.test_client()
        page = self.post(client, "/register", name=name, email=f"{name}@example.com",
                         phone=f"0300 11122{len(name)}{len(name)}", city="Lahore",
                         password="password1", confirm="password1")
        self.assertIn("Welcome", page)
        return client

    def new_item(self, client, mode="Borrow", title="Fairy lights", **extra):
        data = dict(title=title, category="Lights", event="Wedding", condition="Good",
                    mode=mode, quantity="5", city="Lahore", description="")
        page = self.post(client, "/item/add", **{**data, **extra})
        row = self.db.one("SELECT MAX(id) AS id FROM items")
        return row["id"], page

    def status(self, table, row_id):
        return self.db.one(f"SELECT status FROM {table} WHERE id=?", (row_id,))["status"]

    # ---------- account ----------

    def test_passwords_are_hashed(self):
        self.assertNotIn("password1", self.db.get_user_by_email("ali@example.com")["password_hash"])

    def test_wrong_login_is_blocked_after_five_tries(self):
        client = self.app.test_client()
        for _ in range(5):
            self.assertIn("is wrong", self.post(client, "/login", email="ali@example.com", password="x"))
        page = self.post(client, "/login", email="ali@example.com", password="password1")
        self.assertIn("Too many wrong tries", page)

    def test_duplicate_email_is_refused(self):
        page = self.post(self.app.test_client(), "/register", name="Copy", email="ALI@example.com",
                         phone="0300 1112233", city="Lahore", password="password1", confirm="password1")
        self.assertIn("already exists", page)

    def test_pages_need_login(self):
        for url in ("/my-items", "/requests", "/item/add"):
            self.assertEqual(self.app.test_client().get(url).status_code, 302)

    def test_login_returns_to_the_page_you_wanted(self):
        client = self.app.test_client()
        client.get("/item/add")
        page = self.post(client, "/login", email="ali@example.com", password="password1")
        self.assertIn("<h1>List a decoration</h1>", page)

    # ---------- security ----------

    def test_form_without_csrf_is_refused(self):
        self.assertEqual(self.ali.post("/item/add", data={"title": "x"}).status_code, 400)

    def test_other_users_cannot_change_my_item(self):
        item, _ = self.new_item(self.ali)
        for url in (f"/item/{item}/edit", f"/item/{item}/delete"):
            self.assertIn("not allowed", self.post(self.sara, url, title="hacked"))
        self.assertEqual(self.db.get_item(item)["title"], "Fairy lights")

    def test_html_in_text_is_not_run(self):
        item, page = self.new_item(self.ali, title="<script>alert(1)</script>")
        self.assertNotIn("<script>", page)

    def test_search_is_safe_from_sql_injection(self):
        self.new_item(self.ali)
        page = self.ali.get("/", query_string={"text": "' OR 1=1 --"}).get_data(as_text=True)
        self.assertIn("0 available", page)

    # ---------- items ----------

    def test_search_and_filters(self):
        self.new_item(self.ali, title="Fairy lights")
        self.new_item(self.ali, mode="Free", title="Old curtain", category="Backdrops")
        for query, count in ((dict(text="fairy"), 1), (dict(mode="Free"), 1),
                             (dict(category="Lights", mode="Free"), 0), (dict(city="lahore"), 2)):
            page = self.ali.get("/", query_string=query).get_data(as_text=True)
            self.assertIn(f"{count} available", page)

    def test_bad_item_is_refused(self):
        _, page = self.new_item(self.ali, mode="Steal", quantity="0")
        self.assertIn("Choose a mode", page)
        self.assertIn("Quantity must be", page)

    def test_photo_is_cleaned_and_fake_photo_is_refused(self):
        picture = io.BytesIO()
        exif = Image.Exif()
        exif[0x010F] = "SecretPhone"
        Image.new("RGB", (2000, 1000), "red").save(picture, "JPEG", exif=exif)
        picture.seek(0)
        item, _ = self.new_item(self.ali, photo=(picture, "../../evil.jpg"))
        name = self.db.get_item(item)["photo"]
        saved = Image.open(self.folder / "uploads" / name)
        self.assertEqual((saved.size, len(saved.getexif())), ((1200, 600), 0))
        saved.close()
        with self.ali.get(f"/photo/{name}") as reply:
            self.assertEqual(reply.status_code, 200)
        _, page = self.new_item(self.ali, photo=(io.BytesIO(b"not a picture"), "a.jpg"))
        self.assertIn("The photo must be", page)

    # ---------- requests ----------

    def test_borrow_from_start_to_end(self):
        item, _ = self.new_item(self.ali)
        page = self.post(self.sara, f"/item/{item}/request", start_date=TODAY, end_date=LATER)
        self.assertIn("Request sent", page)
        self.assertNotIn("ali@example.com", page)               # contact is still hidden
        self.assertIn("not allowed", self.post(self.sara, "/request/1/accept"))
        self.assertIn("sara@example.com", self.post(self.ali, "/request/1/accept"))
        self.assertIn("ali@example.com", self.sara.get("/requests").get_data(as_text=True))
        self.assertEqual(self.status("items", item), "Reserved")
        self.assertIn("accepted request", self.post(self.ali, f"/item/{item}/delete"))
        self.post(self.ali, "/request/1/complete")
        self.assertEqual(self.status("items", item), "Available")

    def test_wrong_dates_are_refused(self):
        item, _ = self.new_item(self.ali)
        for start, end in (("", ""), (LATER, TODAY), ("2020-01-01", LATER)):
            self.post(self.sara, f"/item/{item}/request", start_date=start, end_date=end)
        self.assertEqual(self.db.all("SELECT * FROM requests"), [])

    def test_cannot_ask_twice_or_for_own_item(self):
        item, _ = self.new_item(self.ali, mode="Free")
        self.assertIn("your own item", self.post(self.ali, f"/item/{item}/request"))
        self.post(self.sara, f"/item/{item}/request")
        self.assertIn("already asked", self.post(self.sara, f"/item/{item}/request"))

    def test_swap_reserves_and_removes_both_items(self):
        a, _ = self.new_item(self.ali, mode="Swap")
        b, _ = self.new_item(self.sara, mode="Free", title="Vases")
        self.assertIn("one of your own", self.post(self.sara, f"/item/{a}/request", offered=str(a)))
        self.post(self.sara, f"/item/{a}/request", offered=str(b))
        self.post(self.ali, f"/item/{b}/request")                 # someone also wants the vases
        self.post(self.ali, "/request/1/accept")
        self.assertEqual((self.status("items", a), self.status("items", b)), ("Reserved",) * 2)
        self.assertEqual(self.status("requests", 2), "Declined")
        self.post(self.ali, "/request/1/complete")
        self.assertEqual((self.status("items", a), self.status("items", b)), ("Gone",) * 2)

    def test_only_one_request_can_be_accepted(self):
        item, _ = self.new_item(self.ali, mode="Free")
        self.post(self.sara, f"/item/{item}/request")
        self.post(self.new_user("omar"), f"/item/{item}/request")
        self.post(self.ali, "/request/1/accept")
        self.assertIn("already changed", self.post(self.ali, "/request/2/accept"))

    def test_cancel_makes_item_available_again(self):
        item, _ = self.new_item(self.ali, mode="Free")
        self.post(self.sara, f"/item/{item}/request")
        self.post(self.ali, "/request/1/accept")
        self.post(self.sara, "/request/1/cancel")
        self.assertEqual(self.status("items", item), "Available")

    def test_strangers_cannot_touch_a_request(self):
        item, _ = self.new_item(self.ali, mode="Free")
        self.post(self.sara, f"/item/{item}/request")
        self.assertIn("not allowed", self.post(self.new_user("omar"), "/request/1/cancel"))


if __name__ == "__main__":
    unittest.main()
