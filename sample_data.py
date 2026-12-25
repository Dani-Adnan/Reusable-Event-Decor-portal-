"""
sample_data.py  (optional, only for a demo)
Adds three invented users, eight items and a few requests.
Run once:   python sample_data.py
"""
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

from database import Database

PASSWORD = "Sample123"
USERS = [("Ayesha Sample", "ayesha@example.com", "0300 0000001", "Lahore"),
         ("Bilal Sample", "bilal@example.com", "0300 0000002", "Lahore"),
         ("Hina Sample", "hina@example.com", "0300 0000003", "Karachi")]
ITEMS = [  # owner, title, category, event, condition, mode, quantity, description
    (2, "Pink mehndi stage curtain", "Backdrops", "Mehndi", "Good", "Swap", 1, "Wide enough for a home stage. Ironed once, no stains."),
    (1, "Paper lantern set, mixed sizes", "Lanterns", "Eid", "Good", "Free", 12, "They fold flat. Two have small creases."),
    (0, "Balloon arch frame with pump", "Balloons and props", "Birthday", "Like new", "Borrow", 1, "The frame opens to 2 metres. Please bring your own balloons."),
    (1, "Glass bud vases for tables", "Table decor", "Wedding", "Like new", "Borrow", 20, "Used for one dinner. Comes in its box with dividers."),
    (2, "Fabric marigold strings", "Flowers", "Mehndi", "Used", "Free", 25, "Colour is still bright. Best for walls and stairs."),
    (0, "Warm white fairy lights, 10 m each", "Lights", "Any event", "Good", "Borrow", 8, "All strings tested. Extension wire is included."),
    (1, "Gold sequin photo backdrop", "Backdrops", "Birthday", "Good", "Swap", 1, "Would like to swap for lights or lanterns."),
    (0, "Moroccan style metal lanterns", "Lanterns", "Wedding", "Like new", "Swap", 6, "Take LED candles. Would like to swap for table decor."),
]


def load(db):
    if db.get_user_by_email(USERS[0][1]):
        return False
    people = [db.add_user(*user, generate_password_hash(PASSWORD)) for user in USERS]
    ids = []
    for owner, title, category, event, condition, mode, quantity, text in ITEMS:
        ids.append(db.add_item(people[owner], dict(
            title=title, category=category, event=event, condition=condition, mode=mode,
            quantity=quantity, city=USERS[owner][3], description=text, photo="")))
    day = lambda n: (date.today() + timedelta(days=n)).isoformat()
    db.add_request(db.get_item(ids[5]), people[1], None, day(5), day(7),
                   "For my sister's mehndi at home. I can pick them up myself.")
    db.add_request(db.get_item(ids[7]), people[1], ids[6], "", "", "Would you swap for this backdrop?")
    vases = db.add_request(db.get_item(ids[3]), people[0], None, day(2), day(4), "")
    db.accept_request(db.get_request(vases))
    return True


if __name__ == "__main__":
    folder = Path(__file__).parent / "data"
    folder.mkdir(exist_ok=True)
    database = Database(folder / "portal.db")
    database.create_tables()
    if load(database):
        print(f"Sample data added. Log in with {USERS[0][1]} and password {PASSWORD}")
    else:
        print("Sample data is already there.")
    database.close()
