"""
validation.py
Checks what the user typed BEFORE it is saved.
Each function returns a list of error messages. An empty list means all is fine.
"""
import re
from datetime import date

from database import CATEGORIES, CONDITIONS, EVENTS, MODES


def check_user(name, email, phone, city, password, confirm):
    errors = []
    if not 2 <= len(name) <= 60:
        errors.append("Name must be 2 to 60 characters.")
    if len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("Enter a valid email address.")
    if not re.fullmatch(r"\+?[0-9][0-9 -]{8,16}", phone):
        errors.append("Enter a valid phone number, for example 0300 1234567.")
    if not 2 <= len(city) <= 40:
        errors.append("City must be 2 to 40 characters.")
    if not 8 <= len(password) <= 128:
        errors.append("Password must be 8 to 128 characters.")
    elif password != confirm:
        errors.append("The two passwords do not match.")
    return errors


def check_item(item):
    errors = []
    if not 3 <= len(item["title"]) <= 80:
        errors.append("Title must be 3 to 80 characters.")
    for key, allowed in (("category", CATEGORIES), ("event", EVENTS),
                         ("condition", CONDITIONS), ("mode", MODES)):
        if item[key] not in allowed:
            errors.append(f"Choose a {key} from the list.")
    if not (item["quantity"].isascii() and item["quantity"].isdigit()
            and 1 <= int(item["quantity"][:5]) <= 999):
        errors.append("Quantity must be a number from 1 to 999.")
    if not 2 <= len(item["city"]) <= 40:
        errors.append("City must be 2 to 40 characters.")
    if len(item["description"]) > 600:
        errors.append("Description must be 600 characters or less.")
    return errors


def check_dates(start, end):
    try:
        first, last = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        return ["Choose a start date and a return date."]
    if first < date.today():
        return ["Start date cannot be in the past."]
    if last < first:
        return ["Return date cannot be before the start date."]
    return []
