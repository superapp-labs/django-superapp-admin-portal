"""A collection: products picked by hand and kept in an order ("Featured on the pricing page"). It is the showcase's
ordered list on a record page (admin/collection.py: `ui_related` with `order_field`); CollectionItem is the link row,
the collection, the product and its position, a float with a default as projects often have it."""

from __future__ import annotations

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .product import Product


class Collection(models.Model):
    name = models.CharField(_("name"), max_length=120)
    description = models.TextField(_("description"), blank=True)
    created = models.DateTimeField(_("created"), default=timezone.now)

    class Meta:
        verbose_name = _("collection")
        verbose_name_plural = _("collections")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class CollectionItem(models.Model):
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name="items", verbose_name=_("collection")
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="collection_items", verbose_name=_("product")
    )
    position = models.FloatField(_("position"), blank=True, null=True, default=0)

    class Meta:
        verbose_name = _("collection item")
        verbose_name_plural = _("collection items")
        ordering = ["collection", "position", "pk"]
        constraints = [models.UniqueConstraint(fields=["collection", "product"], name="showcase_collection_item_once")]

    def __str__(self) -> str:
        return str(_("%(product)s in %(collection)s") % {"product": self.product, "collection": self.collection})
