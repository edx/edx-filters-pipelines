"""
Shared fixtures for the reCAPTCHA tests. Only Google's client is mocked, not our verification code.
"""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from google.cloud import recaptchaenterprise_v1

from edx_filters_pipelines import waffle
from edx_filters_pipelines.auth import utils
from edx_filters_pipelines.auth.pipelines import login, registration


@pytest.fixture
def recaptcha():
    """
    Turn on every reCAPTCHA flag and return handles to change the settings, request and Google's answer.
    """
    settings = SimpleNamespace(
        RECAPTCHA_SITE_KEYS={'web': 'site-key'},
        RECAPTCHA_PROJECT_ID='project',
        RECAPTCHA_PRIVATE_KEY='key',
    )
    request = Mock(session={}, POST={}, headers={})
    get_request = Mock(return_value=request)
    client = Mock()

    def set_google_answer(score=0.9, valid=True, action='submit_login_form'):
        client.create_assessment.return_value = recaptchaenterprise_v1.Assessment({
            'token_properties': {'valid': valid, 'action': action},
            'risk_analysis': {'score': score},
        })

    set_google_answer()
    flags = {
        name: patch.object(getattr(waffle, name), 'is_enabled', return_value=True)
        for name in (
            'ENABLE_RECAPTCHA_VALIDATION',
            'ENABLE_RECAPTCHA_SCORE_VALIDATION',
            'ENABLE_LOGIN_RECAPTCHA_VALIDATION',
            'ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION',
        )
    }
    with (
        patch.object(utils, 'settings', settings),
        patch.object(utils, 'get_current_request', get_request),
        patch.object(login, 'get_current_request', get_request),
        patch.object(utils.recaptchaenterprise_v1, 'RecaptchaEnterpriseServiceClient', return_value=client),
    ):
        started = {name: flag.start() for name, flag in flags.items()}
        try:
            yield SimpleNamespace(
                settings=settings,
                request=request,
                get_request=get_request,
                google_call=client.create_assessment,
                set_google_answer=set_google_answer,
                flags=started,
            )
        finally:
            for flag in flags.values():
                flag.stop()


@pytest.fixture
def login_allowed(recaptcha):  # pylint: disable=redefined-outer-name
    """Return a function that posts a login and tells if the step allowed it."""
    def run(user=None, **post):
        recaptcha.request.POST = post
        step = login.VerifyLoginReCaptchaToken('org.openedx.learning.student.login.requested.v1', [])
        try:
            assert step.run_filter(user=user) == {'user': user}
            return True
        except login.StudentLoginRequested.PreventLogin as exc:
            assert exc.error_code == 'recaptcha-verification-failed'  # pylint: disable=no-member
            return False
    return run


@pytest.fixture
def registration_allowed(recaptcha):  # pylint: disable=redefined-outer-name
    """Return a function that posts a registration and tells if the step allowed it."""
    def run(**post):
        recaptcha.request.POST = post
        step = registration.VerifyReCaptchaToken('org.openedx.learning.student.registration.requested.v1', [])
        try:
            assert step.run_filter(form_data=post) == post
            return True
        except registration.StudentRegistrationRequested.PreventRegistration as exc:
            assert exc.error_code == 'recaptcha-verification-failed'  # pylint: disable=no-member
            return False
    return run
