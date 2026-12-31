"""
Tests for the login reCAPTCHA pipeline step.
"""

from unittest.mock import Mock

import pytest

SSO_KEYS = ['partial_pipeline_token', 'partial_pipeline_token_']


def test_login_not_verified_when_flag_is_off(recaptcha, login_allowed):
    recaptcha.flags['ENABLE_LOGIN_RECAPTCHA_VALIDATION'].return_value = False

    assert login_allowed(password='pw')
    recaptcha.google_call.assert_not_called()


@pytest.mark.parametrize('user', [Mock(), None])
def test_known_and_unknown_users_are_treated_the_same(recaptcha, login_allowed, user):
    assert login_allowed(user, password='pw', captcha_token='token')
    event = recaptcha.google_call.call_args.kwargs['request'].assessment.event
    assert (event.token, event.site_key, event.expected_action) == ('token', 'site-key', 'submit_login_form')

    assert not login_allowed(user, password='pw')


def test_login_blocked_when_google_rejects_token(recaptcha, login_allowed):
    recaptcha.set_google_answer(valid=False)

    assert not login_allowed(password='pw', captcha_token='token')


@pytest.mark.parametrize('score_flag', [True, False])
@pytest.mark.parametrize('action', ['submit_registration_form', ''])
def test_login_blocked_for_other_action(recaptcha, login_allowed, action, score_flag):
    recaptcha.flags['ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION'].return_value = score_flag
    recaptcha.set_google_answer(action=action)

    assert not login_allowed(password='pw', captcha_token='token')


@pytest.mark.parametrize('score, allowed', [(0.6, False), (0.7, True), (0.8, True)])
def test_login_score_below_equal_and_above_threshold(recaptcha, login_allowed, score, allowed):
    recaptcha.settings.RECAPTCHA_LOGIN_MIN_SCORE = 0.7
    recaptcha.set_google_answer(score=score)

    assert login_allowed(password='pw', captcha_token='token') is allowed


@pytest.mark.parametrize('session_key', SSO_KEYS)
@pytest.mark.parametrize('post', [{}, {'email': '', 'password': ''}])
def test_sso_login_is_skipped(recaptcha, login_allowed, session_key, post):
    recaptcha.request.session = {session_key: 'abc'}

    assert login_allowed(**post)
    recaptcha.google_call.assert_not_called()


@pytest.mark.parametrize('session', [{}, *({key: 'abc'} for key in SSO_KEYS)])
@pytest.mark.parametrize('field', ['email', 'email_or_username', 'password'])
def test_password_login_is_verified(recaptcha, login_allowed, session, field):
    recaptcha.request.session = session

    assert not login_allowed(**{field: 'value'})
    assert login_allowed(**{field: 'value', 'captcha_token': 'token'})
    recaptcha.google_call.assert_called_once()


def test_login_blocked_without_current_request(recaptcha, login_allowed):
    """There is no token to read without a request."""
    recaptcha.get_request.return_value = None

    assert not login_allowed()
    recaptcha.google_call.assert_not_called()


@pytest.mark.parametrize('platform, site_key', [
    ('ios', 'ios-key'),
    ('android', 'android-key'),
    ('Android', 'android-key'),
    ('unknown', 'web-key'),
])
def test_mobile_login_uses_platform_site_key(recaptcha, login_allowed, platform, site_key):
    """Mobile apps log in with the OAuth password grant, which sends a username and password."""
    recaptcha.settings.RECAPTCHA_SITE_KEYS = {'web': 'web-key', 'ios': 'ios-key', 'android': 'android-key'}
    recaptcha.request.headers = {'Mobile-Platform-Identifier': platform}

    assert login_allowed(grant_type='password', username='user', password='secret', captcha_token='token')
    assert recaptcha.google_call.call_args.kwargs['request'].assessment.event.site_key == site_key


def test_mobile_login_without_token_blocked(recaptcha, login_allowed):
    assert not login_allowed(grant_type='password', username='user', password='secret')
    recaptcha.google_call.assert_not_called()
