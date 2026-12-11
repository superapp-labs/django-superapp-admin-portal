"""Stripe-like public IDs ("cus_N1xQ…"): a prefix, an underscore and 14 random letters and digits, made when a record
is first saved. The integer primary key stays the database's; the public ID is what people see, copy and search."""

from __future__ import annotations

import random
import string
from typing import Any, ClassVar

from django.db import models
from django.utils.crypto import get_random_string
from django.utils.translation import gettext_lazy as _

ALPHABET = string.ascii_letters + string.digits
SUFFIX_LENGTH = 14


def new_public_id(prefix: str, rng: random.Random | None = None) -> str:
    """A fresh ID with ``prefix``; ``rng`` makes it reproducible (the seed command)."""
    suffix = "".join(rng.choices(ALPHABET, k=SUFFIX_LENGTH)) if rng else get_random_string(SUFFIX_LENGTH, ALPHABET)
    return f"{prefix}_{suffix}"


class PublicIdModel(models.Model):
    """A model with a public ID: set ``public_id_prefix`` ("cus", "pi", ...)."""

    public_id_prefix: ClassVar[str] = ""

    public_id = models.CharField(_("ID"), max_length=32, unique=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.public_id:
            self.public_id = new_public_id(self.public_id_prefix)
        super().save(*args, **kwargs)
