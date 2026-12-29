"""
Tests for the login reCAPTCHA pipeline step.
"""

from unittest.mock import Mock, patch

import pytest
from openedx_filters.learning.filters import StudentLoginRequested

from edx_filters_pipelines.auth.pipelines.login import VerifyLoginReCaptchaToken

LOGIN = 'edx_filters_pipelines.auth.pipelines.login'
FLAG = f'{LOGIN}.ENABLE_LOGIN_RECAPTCHA_VALIDATION.is_enabled'


def run_step(user):
    """Run the login step for the given user."""
    step = VerifyLoginReCaptchaToken(
        'org.openedx.learning.student.login.requested.v1',
        f'{LOGIN}.VerifyLoginReCaptchaToken',
    )
    return step.run_filter(user=user)


@patch(f'{LOGIN}.verify_recaptcha_token')
@patch(FLAG, return_value=False)
def test_login_not_verified_when_flag_is_off(_mock_flag, mock_verify):
    user = Mock()

    assert run_step(user) == {'user': user}
    mock_verify.assert_not_called()


@patch(f'{LOGIN}.get_current_request', return_value=Mock(POST={'captcha_token': 'token'}))
@patch(f'{LOGIN}.verify_recaptcha_token', return_value=True)
@patch(FLAG, return_value=True)
def test_login_allowed_with_valid_token(_mock_flag, mock_verify, _mock_request):
    user = Mock()

    assert run_step(user) == {'user': user}
    mock_verify.assert_called_once_with('token')


@pytest.mark.parametrize('user', [Mock(), None])
@patch(f'{LOGIN}.get_current_request', return_value=Mock(POST={}))
@patch(f'{LOGIN}.verify_recaptcha_token', return_value=False)
@patch(FLAG, return_value=True)
def test_login_blocked_when_verification_fails(_mock_flag, mock_verify, _mock_request, user):
    """Known and unknown users get the same error."""
    with pytest.raises(StudentLoginRequested.PreventLogin) as exc_info:
        run_step(user)

    assert exc_info.value.error_code == 'recaptcha-verification-failed'
    mock_verify.assert_called_once_with('')
