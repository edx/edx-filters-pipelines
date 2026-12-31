"""
reCAPTCHA verification utility using Google Cloud SDK.
"""

import json
import logging
from typing import Optional

from crum import get_current_request
from django.conf import settings
from google.cloud import recaptchaenterprise_v1
from google.api_core import exceptions as google_exceptions
from google.api_core.client_options import ClientOptions

from edx_filters_pipelines.waffle import ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION, ENABLE_RECAPTCHA_SCORE_VALIDATION

IGNORE_VALIDATION_ON_ERROR = True
DEFAULT_MIN_SCORE = 0.5
# The login pages in edx-platform and frontend-app-authn request their tokens with this action.
LOGIN_ACTION = 'submit_login_form'


def get_platform_from_request():
    """
    get Mobile-Platform-Identifier header value from request
    Default to 'web' if header is not present
    """
    request = get_current_request()
    return request.headers.get('Mobile-Platform-Identifier', 'web').lower() if request else 'web'


def get_captcha_site_key_by_platform(platform: str) -> Optional[str]:
    """
     Get reCAPTCHA site key based on the platform. Unknown platforms use the web key.
    """
    return settings.RECAPTCHA_SITE_KEYS.get(platform) or settings.RECAPTCHA_SITE_KEYS.get('web')


class RecaptchaVerifier:
    """Handle reCAPTCHA verification using Google Cloud SDK."""

    def __init__(self, project_id: str, api_key: Optional[str]):
        """
        Initialize the reCAPTCHA verifier.

        Args:
            project_id: Google Cloud project ID
            api_key: Optional API key for authentication
        """
        self.project_id = project_id

        # Use API key authentication
        client_options = ClientOptions(api_key=api_key)
        self.client = recaptchaenterprise_v1.RecaptchaEnterpriseServiceClient(
            client_options=client_options
        )

    def verify_token(
        self,
        token: str,
        site_key: str,
        min_score: Optional[float] = None,
        expected_action: Optional[str] = None,
    ) -> bool:
        """
        Verify reCAPTCHA token validity.

        Args:
            token: The reCAPTCHA token to verify
            site_key: The site key for the reCAPTCHA
            min_score: If given, reject tokens scoring below it
            expected_action: If given, reject tokens created for any other action

        Returns:
            bool: True if token is valid
        """
        if not site_key or not site_key.strip():
            logging.error("reCAPTCHA fail-open: site key is required")
            return IGNORE_VALIDATION_ON_ERROR

        if not token or not token.strip():
            logging.warning("Empty reCAPTCHA token provided")
            return False

        try:
            # Create assessment request
            event = recaptchaenterprise_v1.Event({
                "token": token,
                "site_key": site_key,
                "expected_action": expected_action or "",
            })

            assessment = recaptchaenterprise_v1.Assessment({"event": event})
            project_name = f"projects/{self.project_id}"

            request = recaptchaenterprise_v1.CreateAssessmentRequest({
                "parent": project_name,
                "assessment": assessment,
            })

            response = self.client.create_assessment(request=request)

            logged = recaptchaenterprise_v1.Assessment.to_dict(response, preserving_proto_field_name=False)
            if logged.get('event', {}).get('token'):
                logged['event']['token'] = '[REDACTED]'
            logging.info(f"reCAPTCHA assessment response: {json.dumps(logged)}")

            token_properties = logged.get('tokenProperties', {})
            if not token_properties.get('valid', ''):
                logging.warning(f"reCAPTCHA token invalid: {token_properties.get('invalidReason', '')}")
                return False

            action = token_properties.get('action', '')
            if expected_action and action != expected_action:
                logging.warning(f"reCAPTCHA action {action!r} is not the expected {expected_action!r}")
                return False

            score = logged.get('riskAnalysis', {}).get('score', '')
            if min_score is not None and score == '':
                logging.error("reCAPTCHA fail-open: no score in assessment")
                return IGNORE_VALIDATION_ON_ERROR
            if min_score is not None and score < min_score:
                logging.warning(f"reCAPTCHA score {score} is below {min_score}")
                return False

            logging.info("reCAPTCHA token verification successful")
            return True

        except google_exceptions.GoogleAPICallError as e:
            logging.error(f"reCAPTCHA fail-open: Google API error: {e}")
            return IGNORE_VALIDATION_ON_ERROR

        except google_exceptions.RetryError as e:
            logging.error(f"reCAPTCHA fail-open: retry limit exceeded: {e}")
            return IGNORE_VALIDATION_ON_ERROR

        except Exception as e:  # pylint: disable=broad-except
            logging.error(f"reCAPTCHA fail-open: unexpected error: {e}", exc_info=True)
            return IGNORE_VALIDATION_ON_ERROR


def create_recaptcha_verifier() -> Optional[RecaptchaVerifier]:
    """
    Create a new reCAPTCHA verifier instance.

    Returns:
        RecaptchaVerifier: Configured verifier instance, or None if settings missing

    """
    if not hasattr(settings, 'RECAPTCHA_PROJECT_ID') or not settings.RECAPTCHA_PROJECT_ID:
        logging.error("reCAPTCHA fail-open: RECAPTCHA_PROJECT_ID not configured")
        return None

    api_key = getattr(settings, 'RECAPTCHA_PRIVATE_KEY', None)
    return RecaptchaVerifier(settings.RECAPTCHA_PROJECT_ID, api_key)


def get_min_score(setting_name: str) -> float:
    """
    Get the minimum score from the given setting. Use the default if it is unset or not a number from 0.0 to 1.0.
    """
    value = getattr(settings, setting_name, DEFAULT_MIN_SCORE)
    try:
        min_score = float(value)
    except (TypeError, ValueError):
        min_score = None
    if min_score is None or not 0.0 <= min_score <= 1.0:
        logging.error(f"{setting_name} must be a number from 0.0 to 1.0 - using {DEFAULT_MIN_SCORE}")
        return DEFAULT_MIN_SCORE
    return min_score


def verify_recaptcha_token(token: str, verifier: Optional[RecaptchaVerifier] = None) -> bool:
    """
    Verify the reCAPTCHA token of a registration, using the registration score settings.

    Args:
        token: The reCAPTCHA token to verify
        verifier: Optional verifier instance. If None, creates a new one.

    Returns:
        bool: True if the token is valid or was not checked, False otherwise
    """
    # An SSO registration submits an email but no password.
    if is_sso_request_without(['password']):
        logging.info("SSO registration detected - skipping reCAPTCHA verification")
        return True
    return _verify_token(token, ENABLE_RECAPTCHA_SCORE_VALIDATION, 'RECAPTCHA_MIN_SCORE', verifier)


def verify_login_recaptcha_token(token: str, verifier: Optional[RecaptchaVerifier] = None) -> bool:
    """
    Verify the reCAPTCHA token of a login, using the login score settings.

    Args:
        token: The reCAPTCHA token to verify
        verifier: Optional verifier instance. If None, creates a new one.

    Returns:
        bool: True if the token is valid or was not checked, False otherwise
    """
    # The same fields decide in edx-platform's login_user whether this is a password login.
    if is_sso_request_without(['email', 'email_or_username', 'password']):
        logging.info("SSO login detected - skipping reCAPTCHA verification")
        return True
    return _verify_token(
        token, ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION, 'RECAPTCHA_LOGIN_MIN_SCORE', verifier, LOGIN_ACTION
    )


def _verify_token(token, score_flag, min_score_setting, verifier=None, expected_action=None) -> bool:
    """
    Verify a token with the shared keys and the given score flag, score setting and expected action.
    """
    try:
        # Check if reCAPTCHA site keys are configured
        if not hasattr(settings, 'RECAPTCHA_SITE_KEYS') or not settings.RECAPTCHA_SITE_KEYS:
            logging.error("reCAPTCHA fail-open: RECAPTCHA_SITE_KEYS not configured")
            return True

        site_key = get_captcha_site_key_by_platform(get_platform_from_request())
        if not site_key:
            logging.error("reCAPTCHA fail-open: no site key for current platform")
            return True

        if verifier is None:
            verifier = create_recaptcha_verifier()

        # If verifier creation failed due to missing settings, skip verification
        if verifier is None:
            return True

        min_score = get_min_score(min_score_setting) if score_flag.is_enabled() else None
        return verifier.verify_token(token, site_key, min_score, expected_action)

    except Exception as e:  # pylint: disable=broad-except
        logging.error(f"reCAPTCHA fail-open: error during verification: {e}", exc_info=True)
        return True  # Return True on errors to not block users


def is_sso_request_without(fields) -> bool:
    """
    Check if an SSO pipeline is running and the current request submits none of the given form fields.
    """
    request = get_current_request()
    if request is None or any(request.POST.get(field) for field in fields):
        return False
    # Check for both 'partial_pipeline_token' and 'partial_pipeline_token_' to support possible
    # variations in session key naming (e.g., legacy code, different pipeline implementations).
    return bool(request.session.get('partial_pipeline_token') or request.session.get('partial_pipeline_token_'))
