"""The record page (themes/stripe/DESIGN_SYSTEM.md §8 Detail; ui/record.py, ui/record_actions.py, ui/timeline.py):
its actions (the default list, permissions, the header's split, the row menu), and the page that renders them."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.template import Context, Template
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from ..ui.record_actions import ObjectAction, header_actions, object_actions, row_menu
from .urls_record import actions_site, state_site

URLS = "superapp.apps.admin_portal.tests.urls_record"


def _user(name, *perms, **flags):
    user_model = get_user_model()
    value = f"{name}@example.com" if "email" in user_model.USERNAME_FIELD else name
    user = user_model.objects.create(**{user_model.USERNAME_FIELD: value, "is_active": True, "is_staff": True, **flags})
    for codename in perms:
        user.user_permissions.add(Permission.objects.get(codename=codename))
    return user_model.objects.get(pk=user.pk)  # permissions read afresh


def _request(user, path="/"):
    request = RequestFactory().get(path)
    request.user = user
    return request


class ObjectActionTests(SimpleTestCase):
    def test_kind_and_container_are_checked(self):
        with self.assertRaises(ValueError):
            ObjectAction("Send", "/send/", kind="loud")
        with self.assertRaises(ValueError):
            ObjectAction("Send", "/send/", container="popup")

    def test_its_container_is_in_its_attributes(self):
        self.assertIn("data-ui-drawer", ObjectAction("Edit", "/e/", container="drawer").link_attrs)
        dialog = ObjectAction("Delete", "/d/", container="dialog", size="sm", shortcut="D").link_attrs
        self.assertEqual((dialog["data-ui-dialog"], dialog["data-ui-size"]), ("", "sm"))
        self.assertEqual((dialog["data-ui-shortcut"], dialog["aria-keyshortcuts"]), ("d", "D"))
        self.assertNotIn("data-ui-dialog", ObjectAction("Open", "/o/").link_attrs)

    def test_the_header_shows_three_buttons_primary_first_and_the_rest_in_the_menu(self):
        actions = [
            ObjectAction("One", "/1/"),
            ObjectAction("Two", "/2/"),
            ObjectAction("Main", "/m/", kind="primary"),
            ObjectAction("Three", "/3/"),
            ObjectAction("Delete", "/d/", kind="danger"),
            ObjectAction("Open", "/o/", group="Change status"),
            ObjectAction("History", "/h/", group="Actions"),
            ObjectAction("Close", "/c/", group="Change status"),
        ]
        header = header_actions(actions)
        self.assertEqual([a.label for a in header.buttons], ["Main", "One", "Two"])
        menu = [(s.heading, [a.label for a in s.actions]) for s in header.menu]
        self.assertEqual(
            menu,
            [(None, ["Three"]), ("Change status", ["Open", "Close"]), ("Actions", ["History"]), (None, ["Delete"])],
        )

    def test_no_actions_no_header(self):
        self.assertFalse(header_actions([]))


@override_settings(ROOT_URLCONF=URLS)
class DefaultActionsTests(TestCase):
    def setUp(self):
        self.group = Group.objects.create(name="Editors")
        self.admin = actions_site._registry[Group]

    def _labels(self, user):
        return [(a.label, a.kind, a.container, a.group) for a in object_actions(self.admin, _request(user), self.group)]

    def test_the_admins_actions_then_edit_history_and_delete(self):
        boss = _user("boss", is_superuser=True)
        change = reverse("record_actions_test:auth_group_change", args=[self.group.pk])
        self.assertEqual(
            self._labels(boss),
            [
                ("Send group", "secondary", "post", None),
                ("Approve group", "primary", "post", None),
                ("Rename group", "secondary", "dialog", None),
                ("Wipe group", "danger", "post", None),
                ("Open group", "secondary", "post", "Change status"),
                ("Close group", "secondary", "post", "Change status"),
                ("Edit group", "secondary", "drawer", None),
                ("View history", "secondary", "page", "Actions"),
                ("Delete group", "danger", "dialog", None),
            ],
        )
        edit = next(a for a in object_actions(self.admin, _request(boss), self.group) if a.label == "Edit group")
        self.assertEqual((edit.url, edit.shortcut), (f"{change}?_edit=1", "E"))

    def test_only_what_the_person_may_do(self):
        viewer = _user("viewer", "view_group")
        self.assertEqual(
            [label for label, *_ in self._labels(viewer)],
            ["Send group", "Rename group", "Open group", "Close group", "View history"],
        )

    def test_the_row_menu_opens_the_record_first_and_copies_its_id_before_the_destructive_ones(self):
        sections = row_menu(self.admin, _request(_user("boss", is_superuser=True)), self.group)
        labels = [[a.label for a in s.actions] for s in sections]
        self.assertEqual(labels[0][:3], ["Open", "Send group", "Approve group"])
        self.assertEqual(labels[-2:], [["Copy ID"], ["Wipe group", "Delete group"]])

    def test_an_override_follows_the_records_state(self):
        boss = _user("boss", is_superuser=True)
        admin = state_site._registry[Group]
        draft = Group.objects.create(name="Draft notes")
        first = object_actions(admin, _request(boss), draft)[0]
        self.assertEqual((first.label, first.kind, first.container), ("Publish group", "primary", "post"))
        published = object_actions(admin, _request(boss), self.group)[0]
        self.assertEqual((published.label, published.disabled), ("Unpublish group", True))


@override_settings(ROOT_URLCONF=URLS)
class HeaderRenderTests(TestCase):
    def setUp(self):
        self.boss = _user("boss", is_superuser=True)
        self.client.force_login(self.boss)

    def test_buttons_menu_and_a_post_with_its_token(self):
        group = Group.objects.create(name="Editors")
        response = self.client.get(reverse("record_actions_test:auth_group_change", args=[group.pk]))
        head = response.content.decode().split('id="ui-detail-head"')[1].split("</header>")[0]
        self.assertIn("Approve group", head.split('aria-label="More actions"')[0])  # a header button
        self.assertIn('name="csrfmiddlewaretoken"', head)
        self.assertIn("data-ui-dialog", head)
        self.assertIn('class="el-pop-opt danger"', head)  # Wipe, Delete: red, in the menu

    def test_a_disabled_action_says_why(self):
        group = Group.objects.create(name="Published")
        response = self.client.get(reverse("record_state_test:auth_group_change", args=[group.pk]))
        self.assertContains(response, 'aria-disabled="true" data-tip="Published groups stay published."')

    def test_the_row_menu_tag(self):
        group = Group.objects.create(name="Editors")
        request = _request(self.boss)
        request.resolver_match = type("Match", (), {"namespace": "record_actions_test"})()
        html = Template("{% load ui_record %}{% object_actions_menu group %}").render(
            Context({"group": group, "request": request})
        )
        self.assertIn('aria-label="Actions for Editors"', html)
        self.assertIn(reverse("record_actions_test:auth_group_change", args=[group.pk]), html)
        self.assertEqual(Template("{% load ui_record %}{% object_actions_menu thing %}").render(
            Context({"thing": object(), "request": request})), "")  # fmt: skip
