# Example project

A small local project to run admin_portal and its showcase app without Docker. Open it to develop or try the
component; it is never copied into projects (`copier.yml` excludes it).

`superapp/apps/admin_portal` links to this checkout, so changes to the component show up immediately. SQLite and the
local-memory cache stand in for PostgreSQL and Redis. `superapp/apps/authentication` is the authentication component,
installed as a project installs it (below), so Settings › Personal details shows every section.

```sh
cd example
uv venv --python 3.13 .venv
uv pip install --python .venv -r requirements.txt -r ../requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_showcase           # sample data and the demo account (admin@example.com)
.venv/bin/python manage.py runserver 8000          # http://localhost:8000/portal/
.venv/bin/python manage.py test superapp.apps.showcase superapp.apps.admin_portal
```

A database made before the authentication app (Django's user model) can't take its user model: remove `db.sqlite3`,
then `migrate` and `seed_showcase` again.

## The authentication app

`superapp/apps/authentication/` was installed with copier, as `django_superapp bootstrap-app` does in a project, and
adds itself through its own settings.py and urls.py (`requirements.txt` includes its pins). To update it to a release:

```sh
cd superapp/apps && rm -rf authentication
../../.venv/bin/django_superapp bootstrap-app --template-repo https://github.com/superapp-labs/django-superapp-authentication authentication
```

It signs in by email with its own user model, and the admin's sign-in becomes allauth's (`/accounts/login/`), filled in
with the demo account's email and password as before (DEBUG on only, `superapp/demo_login.py`), then a second step.
`seed_showcase` gives the demo account its sign-in security, all demo data marked `"demo": true`
(`superapp/apps/showcase/services/demo_security.py`), and prints what the second step takes:

- an authenticator app: add the printed secret to any authenticator app, or use one of the printed recovery codes;
- two passkeys ("Demo MacBook Touch ID", "Demo YubiKey 5C") for keys thrown away when made: listed, never usable;
- recovery codes;
- a Google account, connected through a demo app with a made-up client ID that no page offers to sign in with
  (`superapp/demo_social.py`);
- a second session (Safari on an iPhone at 203.0.113.7), which Sessions can sign out.

`?dev-login=1` signs the demo account in without the second step, as before. `manage.py test` runs without the
authentication app (Django's user model, which admin_portal's and the showcase's tests are written for);
`EXAMPLE_AUTHENTICATION=on` runs with it, e.g. its own tests and the demo data's:

```sh
EXAMPLE_AUTHENTICATION=on .venv/bin/python manage.py test superapp.apps.authentication superapp.apps.showcase.tests.test_demo_security
```

## The showcase app

`superapp/apps/showcase/` is a Stripe-like business that uses every part of the theme, and the layout to copy for an
app of your own (models, admin and services packages, one class per file).

`seed_showcase [--days 120] [--customers 400] [--seed 42] [--reset]` loads about 6,600 payments over the last 120
days (a weekly rhythm and a growth trend), 400 customers, subscriptions, invoices and payouts, and creates or updates
the demo account from `DEFAULT_LOGIN_EMAIL` / `DEFAULT_LOGIN_PASSWORD`. The same seed gives the same data; it runs
once unless `--reset` removes the showcase's records first.

| Open | To see |
|---|---|
| `/portal/showcase/` (Overview) | Today, metric cards with filter chips, charts, recent payments, balance, payouts, recommendations, setup guide; every module loads as a cached fragment |
| `/portal/showcase/payment/` | a list with count cards, chips, columns, a refund dialog in each row's "…" menu, "Create payment" |
| a customer's page | Payments, Subscriptions and Invoices in the main column, the details on the right |
| a collection's page (`/portal/showcase/collection/`) | an ordered list: drag products by their handle or move them with the arrow keys, "Save order", "Add product", tick and "Remove" |
| `/portal/showcase/invoice/` | invoice lines inline, "Send invoice", "Void invoice" |
| `/portal/showcase/pricing/` (New pricing) | a form with the custom inputs: currency amount, radio cards, switch, colour |
| `/portal/showcase/reports/` | a date range, grouping and search over the payments report |
| `/portal/settings/` | the Payments settings group, with a secret webhook signing secret |
| `/portal/settings/personal/profile/` (Personal details) | User (Name, Password, Email; "Edit"), the Google account, Passkeys, Two-step authentication (a row per method), Language, Sessions |

`?dev-login=1` on any admin URL signs in the demo account (DEBUG and this machine only, `superapp/dev_login.py`), for
headless screenshots.
