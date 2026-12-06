# Next Shift

Django shift scheduling app (SQLite, Django templates).

## Setup

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py runserver

Add employees and shifts in the admin at `/admin/`. Staff log in at `/accounts/login/`.
