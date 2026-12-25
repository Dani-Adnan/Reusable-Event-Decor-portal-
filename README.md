# Reusable Event Decoration Exchange Portal

A web app made with Python and Flask. People list event decorations they no longer
need, and others can borrow them, swap for them or take them for free.

![Browse page](docs/screenshots/home.png)

*The people and items in these pictures are invented sample data.*

## Features
- Register, log in and log out
- List, edit and delete decorations, with an optional photo
- Search by text, city, category, event and type (Borrow, Swap, Free)
- Send a request; the owner accepts or declines it
- Phone and email are shown only after a request is accepted
- Works on computer and mobile screen sizes

## Run it
1. Install Python 3.10 or newer and tick **Add python.exe to PATH**.
2. Double-click `run_portal.bat`. The portal opens in your browser at `http://127.0.0.1:5000`.
3. Keep the black window open. Close it to stop the portal.

For demo data, close the portal, run the command below once, and start it again:

    .venv\Scripts\python.exe sample_data.py

Then log in with `ayesha@example.com` and `Sample123`. These demo accounts have a public
password, so do not use them on a real website.

## Test it
    .venv\Scripts\python.exe -m unittest -v

Full details are in [DOCUMENTATION.md](DOCUMENTATION.md).
