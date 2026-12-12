## Security
- A `ChainedForeignKey` enforces its filters on what is saved, on any model: its `validate()` requires one of the
  choices the chained select lists (the static filters and the dynamic chain), so every form with the field, the
  admin's add and change forms included, refuses a hidden option or one of another parent sent by hand. Only
  `SuperAppBaseModel.clean` checked it before, so a model built on `models.Model` (as the field's docstring shows)
  saved any row. `SuperAppBaseModel` still checks a chained field a form leaves out, such as a dialog that edits only
  the field the chain depends on, now as the form's own error instead of a server error.

## Upgrade notes
- `SuperAppBaseModel` checks the chain in `clean_fields()`, no longer in `clean()`. A django-import-export resource
  checks it with `Meta.clean_model_instances = True`.
