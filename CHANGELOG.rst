Change Log
##########

..
   All enhancements and patches to edx-filters-pipelines will be documented
   in this file.  It adheres to the structure of https://keepachangelog.com/ ,
   but in reStructuredText instead of Markdown (for ease of incorporation into
   Sphinx documentation and the PyPI description).

   This project adheres to Semantic Versioning (https://semver.org/).

.. There should always be an "Unreleased" section for changes pending release.

Unreleased
**********

1.4.0 - 2026-12-29
******************

Added
=====

* reCAPTCHA: ``VerifyLoginReCaptchaToken`` pipeline step for login, behind the
  ``filters_pipelines.enable_login_recaptcha_validation`` flag. It shares only
  the keys with registration.
* reCAPTCHA: ``filters_pipelines.enable_login_recaptcha_score_validation`` flag
  and ``RECAPTCHA_LOGIN_MIN_SCORE`` setting (default 0.5) for login scores.
* reCAPTCHA: login only accepts tokens created with the ``submit_login_form``
  action.

Changed
=======

* reCAPTCHA: requests that submit a password are always verified, even if the
  session contains an SSO pipeline.
* reCAPTCHA: minimum scores must be numbers from 0.0 to 1.0. Otherwise an error
  is logged and the default (0.5) is used.
* reCAPTCHA: only log a successful verification when a token was verified.

1.3.0 - 2026-12-28
******************

Changed
=======

* reCAPTCHA: improved platform handling.
* reCAPTCHA: ``filters_pipelines.enable_registration_recaptcha_score_validation``
  flag and ``RECAPTCHA_MIN_SCORE`` setting (default 0.5).
* reCAPTCHA: log the full assessment and fail-open cases.

1.2.1 - 2026-11-06
******************

Fixed
=====

* Management-command monitoring now opens its own span for the command, since
  ddtrace does not wrap management commands by default. Any monitoring setup
  error is logged instead of failing the command.

1.2.0 - 2026-11-04
******************

Added
=====

* Management-command monitoring pipeline support.

1.1.2 - 2026-08-07
******************

* Add Django 5.2 tox/CI coverage.
* Keep tox test deps on compiled requirement pins.

0.1.0 – 2025-08-05
**********************************************

Added
=====

* First release on PyPI.
