## Upgrade notes
- The Content Security Policy admin-portal sets when a project sets no `SECURE_CSP` now reads `STORAGES`: scripts,
  styles and fonts load only from where the `staticfiles` storage serves its files, with its `location` as a path
  (`https://objects.example.com/assets/static/`), and images also from the `default` (media) storage. Each option
  comes from the storage's `OPTIONS`, else from django-storages' `AWS_*` setting. `AWS_*` settings without a
  django-storages S3 storage (`storages.backends.s3` or `s3boto3`) in `STORAGES` add no source any more; a project
  whose S3 storage is a class of its own sets `SECURE_CSP` itself.
