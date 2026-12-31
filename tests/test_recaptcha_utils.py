"""
Tests for registration reCAPTCHA and for what it shares with login.
"""

import pytest
from google.api_core import exceptions as google_exceptions

from edx_filters_pipelines.auth.utils import get_min_score, verify_login_recaptcha_token, verify_recaptcha_token


def test_login_and_registration_thresholds_are_independent(recaptcha, login_allowed, registration_allowed):
    recaptcha.set_google_answer(score=0.5)

    recaptcha.settings.RECAPTCHA_MIN_SCORE = 0.3
    recaptcha.settings.RECAPTCHA_LOGIN_MIN_SCORE = 0.7
    assert registration_allowed(captcha_token='token')
    assert not login_allowed(captcha_token='token')

    recaptcha.settings.RECAPTCHA_MIN_SCORE = 0.7
    recaptcha.settings.RECAPTCHA_LOGIN_MIN_SCORE = 0.3
    assert not registration_allowed(captcha_token='token')
    assert login_allowed(captcha_token='token')


@pytest.mark.parametrize('registration_on, login_on', [(True, False), (False, True)])
def test_login_and_registration_score_flags_are_independent(
    recaptcha, login_allowed, registration_allowed, registration_on, login_on
):
    recaptcha.flags['ENABLE_RECAPTCHA_SCORE_VALIDATION'].return_value = registration_on
    recaptcha.flags['ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION'].return_value = login_on
    recaptcha.set_google_answer(score=0.1)

    assert registration_allowed(captcha_token='token') is not registration_on
    assert login_allowed(captcha_token='token') is not login_on


@pytest.mark.parametrize('value', [None, '', 'high', [], -0.1, 1.1, float('nan')])
def test_invalid_min_score_uses_default(recaptcha, login_allowed, registration_allowed, caplog, value):
    """An invalid setting must not make verification fail open."""
    recaptcha.settings.RECAPTCHA_MIN_SCORE = value
    recaptcha.settings.RECAPTCHA_LOGIN_MIN_SCORE = value

    for score, valid, allowed in [(0.4, True, False), (0.5, True, True), (0.9, False, False)]:
        recaptcha.set_google_answer(score=score, valid=valid)
        assert login_allowed(captcha_token='token') is allowed
        assert registration_allowed(captcha_token='token') is allowed

    assert 'RECAPTCHA_MIN_SCORE must be' in caplog.text
    assert 'RECAPTCHA_LOGIN_MIN_SCORE must be' in caplog.text


@pytest.mark.parametrize('value, expected', [(0, 0.0), (0.3, 0.3), ('0.7', 0.7), (1, 1.0)])
def test_valid_min_score(recaptcha, value, expected):
    recaptcha.settings.RECAPTCHA_LOGIN_MIN_SCORE = value

    assert get_min_score('RECAPTCHA_LOGIN_MIN_SCORE') == expected


def test_missing_min_score_uses_default_without_error(recaptcha, caplog):
    assert not hasattr(recaptcha.settings, 'RECAPTCHA_LOGIN_MIN_SCORE')

    assert get_min_score('RECAPTCHA_LOGIN_MIN_SCORE') == 0.5
    assert not caplog.text


@pytest.mark.parametrize('score, allowed', [(0.6, False), (0.7, True), (0.8, True)])
def test_registration_score_below_equal_and_above_threshold(recaptcha, registration_allowed, score, allowed):
    recaptcha.settings.RECAPTCHA_MIN_SCORE = 0.7
    recaptcha.set_google_answer(score=score)

    assert registration_allowed(captcha_token='token') is allowed


@pytest.mark.parametrize('action', ['submit_registration_form', 'other', ''])
def test_registration_does_not_check_action(recaptcha, registration_allowed, action):
    recaptcha.set_google_answer(action=action)

    assert registration_allowed(captcha_token='token')
    assert recaptcha.google_call.call_args.kwargs['request'].assessment.event.expected_action == ''


def test_invalid_token_is_rejected_when_score_flags_are_off(recaptcha, login_allowed, registration_allowed):
    recaptcha.flags['ENABLE_RECAPTCHA_SCORE_VALIDATION'].return_value = False
    recaptcha.flags['ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION'].return_value = False
    recaptcha.set_google_answer(valid=False)

    assert not registration_allowed(captcha_token='token')
    assert not login_allowed(captcha_token='token')


@pytest.mark.parametrize('flow', ['login_allowed', 'registration_allowed'])
def test_success_is_only_logged_when_token_was_verified(recaptcha, request, caplog, flow):
    caplog.set_level('INFO')
    allowed = request.getfixturevalue(flow)

    recaptcha.google_call.side_effect = google_exceptions.ServiceUnavailable('down')
    assert allowed(captcha_token='token')
    assert 'fail-open' in caplog.text
    assert 'successful' not in caplog.text
    assert 'passed' not in caplog.text

    recaptcha.google_call.side_effect = None
    assert allowed(captcha_token='token')
    assert 'successful' in caplog.text


@pytest.mark.parametrize('session_key', ['partial_pipeline_token', 'partial_pipeline_token_'])
@pytest.mark.parametrize('post', [{}, {'password': ''}])
def test_sso_registration_is_skipped(recaptcha, registration_allowed, session_key, post):
    """SSO registrations submit an email, so only a password makes them ordinary registrations."""
    recaptcha.request.session = {session_key: 'abc'}

    assert registration_allowed(email='user@example.com', **post)
    recaptcha.google_call.assert_not_called()


@pytest.mark.parametrize('session', [{}, {'partial_pipeline_token': 'abc'}, {'partial_pipeline_token_': 'abc'}])
def test_registration_with_password_is_verified(recaptcha, registration_allowed, session):
    recaptcha.request.session = session

    assert not registration_allowed(password='pw')
    assert registration_allowed(password='pw', captcha_token='token')
    recaptcha.google_call.assert_called_once()


@pytest.mark.parametrize('verify', [verify_recaptcha_token, verify_login_recaptcha_token])
def test_token_is_verified_without_current_request(recaptcha, verify):
    recaptcha.get_request.return_value = None

    assert verify('token') is True
    recaptcha.set_google_answer(valid=False)
    assert verify('token') is False
    assert recaptcha.google_call.call_count == 2
