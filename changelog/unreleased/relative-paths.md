## Changed
- The portal names its own modules relatively, so it keeps working in a folder of another name. Its imports are
  relative, and the dotted paths its settings, checks and tests write (its middleware, template loader, context
  processors, search callback, FORMAT_MODULE_PATH, mail backend, settings app) are built from the package it is
  installed as (package.py `here()`). Its app label stays `admin_portal`, so its tables and migrations keep their
  names. Nothing to do in a project: the paths a project writes in its own settings (handler404,
  CSRF_FAILURE_VIEW, EMAIL_BACKEND, SUPERAPP_THEME) are the same.
