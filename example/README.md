# Example project

A small local project to run admin_portal and its showcase app without Docker. Open it to develop or try the
component; it is never copied into projects (`copier.yml` excludes it).

`superapp/apps/admin_portal` links to this checkout, so changes to the component show up immediately. SQLite and the
local-memory cache stand in for PostgreSQL and Redis.

```sh
cd example
uv venv --python 3.13 .venv
uv pip install --python .venv -r requirements.txt -r ../requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver 8000          # http://localhost:8000/portal/
.venv/bin/python manage.py test superapp.apps.admin_portal
```
