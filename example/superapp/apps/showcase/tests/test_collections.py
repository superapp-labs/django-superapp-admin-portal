"""A collection's products as an ordered list (admin/collection.py; admin_portal's ui/related_lists.py) with a float
position, as a project's link rows often have it: saved as 1.0, 2.0, …, an added product last, removed ones gone from
the collection only."""

import json

from django.test import TestCase
from django.urls import reverse

from ..models import Collection, CollectionItem, Product
from . import fixtures

DIALOG = {"HX-Request": "true", "X-UI-Container": "dialog"}


class CollectionListTests(fixtures.FreshCache, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(fixtures.superuser())
        self.collection = Collection.objects.create(name="Featured")
        self.products = [Product.objects.create(name=name) for name in ("Starter", "Growth", "Scale", "Seat")]
        # Positions as old data has them: equal, fractional, missing.
        for product, position in zip(self.products[:3], (0.0, 0.5, None), strict=True):
            CollectionItem.objects.create(collection=self.collection, product=product, position=position)

    def _names(self):
        items = CollectionItem.objects.filter(collection=self.collection).select_related("product")
        return [item.product.name for item in sorted(items, key=lambda item: (item.position is None, item.position or 0, item.pk))]

    def test_the_page_lists_every_product_with_its_handle(self):
        response = self.client.get(reverse("admin:showcase_collection_change", args=[self.collection.pk]))
        module = next(m for m in response.context["ui_table_modules"] if m.key == "related-1")
        self.assertEqual([row.name for row in module.rows], ["Starter", "Growth", "Scale"])
        self.assertTrue(module.reorder and module.remove)
        self.assertEqual(module.add_label, "Add product")
        self.assertEqual(module.rows[0].href, reverse("admin:showcase_product_change", args=[self.products[0].pk]))

    def test_saving_the_order_numbers_floats_from_one(self):
        items = {item.product.name: item for item in CollectionItem.objects.select_related("product")}
        wanted = [items["Scale"].pk, items["Starter"].pk, items["Growth"].pk]
        url = reverse("admin:showcase_collection_related_order", args=[self.collection.pk, "items"])
        response = self.client.post(url, {"order": json.dumps(wanted)}, headers={"HX-Request": "true"})
        self.assertEqual(response.status_code, 204)
        positions = [CollectionItem.objects.get(pk=pk).position for pk in wanted]
        self.assertEqual(positions, [1.0, 2.0, 3.0])
        self.assertTrue(all(isinstance(position, float) for position in positions))

    def test_an_added_product_goes_last(self):
        add = f"{reverse('admin:showcase_collectionitem_add')}?collection={self.collection.pk}"
        form = self.client.get(add, headers=DIALOG).context["adminform"].form
        self.assertEqual(set(form.fields["product"].queryset.values_list("name", flat=True)), {"Seat"})
        response = self.client.post(add, {"product": self.products[3].pk, "_save": "1"}, headers=DIALOG)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(CollectionItem.objects.get(product=self.products[3]).position, 1.0)  # after 0.5: the next whole
        self.assertEqual(self._names(), ["Starter", "Growth", "Seat", "Scale"])  # Scale has no position: last

    def test_added_as_a_page_it_comes_back_to_the_collection(self):
        page = reverse("admin:showcase_collection_change", args=[self.collection.pk])
        response = self.client.get(page)
        add = next(m for m in response.context["ui_table_modules"] if m.key == "related-1").add
        answer = self.client.post(add, {"product": self.products[3].pk, "_save": "1"})
        self.assertRedirects(answer, page, fetch_redirect_response=False)
        self.assertEqual(self._names()[-2:], ["Seat", "Scale"])

    def test_removing_keeps_the_products(self):
        chosen = list(CollectionItem.objects.filter(product__in=self.products[:2]).values_list("pk", flat=True))
        url = reverse("admin:showcase_collection_related_remove", args=[self.collection.pk, "items"])
        dialog = self.client.get(url, {"rows": chosen}, headers=DIALOG).content.decode()
        self.assertIn("Remove 2 products?", dialog)
        self.assertIn("the products themselves stay", dialog)
        self.assertEqual(self.client.post(url, {"rows": chosen}, headers=DIALOG).status_code, 204)
        self.assertEqual(self._names(), ["Scale"])
        self.assertEqual(Product.objects.count(), 4)
