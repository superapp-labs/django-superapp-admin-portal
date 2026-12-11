"""The themes' template folders (themes/README.md "Folders"): a template loader that settings._theme puts after the
project's own folders (TEMPLATES' DIRS) and before the apps' templates (Unfold's, Django admin's).

    themes/<active theme>/template_overrides/   another app's template, changed for this theme only
    themes/<active theme>/templates/            one of ours, changed for this theme only
    themes/base/template_overrides/             another app's template, as every theme draws it
    themes/base/templates/                      ours, as every theme draws it

A theme replaces a base file by holding one at the same relative path, and a project's own copy (in its DIRS) beats
both. Template names never say where a file lives. The active theme is read when a template is looked up, like the
page's data-theme, so a test that changes SUPERAPP_THEME gets that theme's templates.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from django.core.signals import setting_changed
from django.dispatch import receiver
from django.template.autoreload import reset_loaders
from django.template.loaders import filesystem

from . import active

ROOT: Final = Path(__file__).resolve().parent
BASE: Final = "base"
KINDS: Final = ("template_overrides", "templates")


def folders(theme: str) -> list[Path]:
    """Where a template is looked for in the theme named, first to last (folders that don't exist included)."""
    return [ROOT / name / kind for name in (theme, BASE) for kind in KINDS]


class Loader(filesystem.Loader):
    def get_dirs(self) -> list[Path]:
        return [folder for folder in folders(active().name) if folder.is_dir()]


@receiver(setting_changed)
def theme_changed(*, setting: str, **kwargs: object) -> None:
    """The cached loader forgets what it found once SUPERAPP_THEME changes (only tests change it)."""
    if setting == "SUPERAPP_THEME":
        reset_loaders()
