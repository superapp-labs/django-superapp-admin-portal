"""A SuperAppModelAdmin's TextField edits in unfold's rich-text editor on the Trix this component vendors
(widgets/rich_text.py), never on the Trix 2.1.1 unfold ships."""

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings
from django.urls import reverse

from .. import settings as admin_portal_settings

URLS = "superapp.apps.admin_portal.tests.urls"
OUR_TRIX = "admin_portal/vendor/trix/trix.umd.min.js"
UNFOLDS_TRIX = ("unfold/forms/js/trix/trix.js", "unfold/forms/css/trix/trix.css")


@override_settings(ROOT_URLCONF=URLS, SECURE_CSP=admin_portal_settings.strict_csp(), SECURE_CSP_REPORT_ONLY={})
class RichTextEditorTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        name = "rich-text@example.com" if "email" in user_model.USERNAME_FIELD else "rich-text"
        self.user = user_model.objects.create(**{user_model.USERNAME_FIELD: name})
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        self.client.force_login(self.user)

    def test_the_change_form_loads_the_vendored_trix_and_not_unfolds(self):
        entry = LogEntry.objects.create(user=self.user, action_flag=1, object_repr="x", change_message="<p>Hi</p>")
        edit = reverse("rich_text_test:admin_logentry_change", args=[entry.pk]) + "?_edit=1"
        body = self.client.get(edit).content.decode()

        self.assertIn("<trix-editor", body)
        self.assertIn(f'src="/static/{OUR_TRIX}"', body)
        self.assertIn('href="/static/admin_portal/vendor/trix/trix.css"', body)
        self.assertLess(body.index(OUR_TRIX), body.index("unfold/forms/js/trix.config.js"))
        for path in UNFOLDS_TRIX:
            self.assertNotIn(path, body)

    def test_the_vendored_file_is_trix_2_1_21(self):
        found = finders.find(OUR_TRIX)
        with open(found, encoding="utf-8") as script:
            self.assertIn("Trix 2.1.21", script.read(64))
