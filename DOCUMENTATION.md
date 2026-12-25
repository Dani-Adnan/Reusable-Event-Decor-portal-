# Project Documentation
**Reusable Event Decoration Exchange Portal (Web App)**

## 1. Introduction
Event decorations are often used once and then thrown away or kept in a storeroom.
This portal helps people reuse them. A user lists a decoration, and another user can
borrow it, swap for it or take it for free. This saves money and reduces waste.

## 2. Objectives
- Give people one place to share event decorations.
- Make it easy to search by city, event and category.
- Keep phone numbers private until both people agree.
- Keep a record of every request.

## 3. Tools used
| Tool | Why it is used |
|---|---|
| Python | Programming language |
| Flask | Makes the website and its pages |
| Jinja2 | Puts data into HTML pages (comes with Flask) |
| HTML and CSS | Page structure and design |
| SQLite | Database (comes with Python) |
| Pillow | Checks and resizes photos |
| VS Code | Writing and running the code |

## 4. Files
| File | Job |
|---|---|
| `app.py` | All pages and buttons of the website |
| `database.py` | Creates the database; saves and reads records |
| `validation.py` | Checks the input before it is saved |
| `photos.py` | Checks and saves photos |
| `templates/` | HTML pages |
| `static/` | Design (CSS), garland and category pictures |
| `sample_data.py` | Optional invented data for a demo |
| `test_app.py` | 19 automatic tests |
| `run_portal.bat` | Sets up and starts the portal |

## 5. How it works
1. The browser asks for a page, for example `/item/5`.
2. Flask finds the matching function in `app.py`.
3. The function gets data from `database.py`.
4. The data is placed in an HTML page from `templates/`.
5. The browser shows the page.

## 6. Exchange process
| Step | Request status | Item status |
|---|---|---|
| A user sends a request | Pending | Available |
| The owner accepts it | Accepted | Reserved |
| A borrowed item is returned | Completed | Available |
| A swapped or free item is handed over | Completed | Gone |
| The owner says no | Declined | Available |
| Someone cancels | Cancelled | Available |

When one request is accepted, other waiting requests for that item are declined.
In a swap, both items are reserved.

## 7. Database
- **users:** id, name, email (unique), phone, city, password_hash
- **items:** id, owner_id, title, category, event, condition, mode, quantity, city,
  description, photo, status, date_added
- **requests:** id, item_id, requester_id, offered_item_id, mode, start_date, end_date,
  message, status, date_sent

One user can have many items. One item can have many requests.
Everything is saved in the `data` folder, which is not uploaded to GitHub.

## 8. Security
| Danger | Protection |
|---|---|
| Stolen passwords | Only a hash is saved, not the password |
| Password guessing | 5 wrong tries, then a 5 minute wait |
| SQL injection | `?` placeholders in SQL commands |
| Harmful HTML in text (XSS) | Jinja2 escapes text; a Content Security Policy is set |
| Forged forms (CSRF) | A secret token in every form |
| Changing another user's item | The owner is checked every time |
| Harmful photo files | Each photo is opened and saved again as a new JPEG |

## 9. Testing
Run `.venv\Scripts\python.exe -m unittest -v`. The tests check accounts, security,
search, photos and the full borrow, swap and free process.

## 10. Screenshots
![Browse](docs/screenshots/home.png)
![Item](docs/screenshots/item.png)
![Requests](docs/screenshots/requests.png)
![Mobile size](docs/screenshots/mobile.png)

## 11. Limits and future work
The portal now runs on one computer at `127.0.0.1`. To let everyone use it, it must be
put on a web hosting service with HTTPS and a production server. Later it could have
email messages, password reset, ratings and an admin page.

## 12. Conclusion
The portal gives used decorations a second life and makes sharing safe and simple.
