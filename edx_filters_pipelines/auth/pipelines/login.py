"""
Login pipeline step(s) for enforcing rules during user sign-in.
"""
import logging

from crum import get_current_request
from openedx_filters import PipelineStep
from openedx_filters.learning.filters import StudentLoginRequested

from edx_filters_pipelines.auth.utils import verify_recaptcha_token
from edx_filters_pipelines.waffle import ENABLE_LOGIN_RECAPTCHA_VALIDATION

logger = logging.getLogger(__name__)


class VerifyLoginReCaptchaToken(PipelineStep):
    """
    A filter pipeline step that verifies the reCAPTCHA token provided during login.

    It uses the same keys, project and score settings as the registration step.

    This filter should be configured via the `OPEN_EDX_FILTERS_CONFIG` setting in edx-platform
    as follows:

        OPEN_EDX_FILTERS_CONFIG = {
            "org.openedx.learning.student.login.requested.v1": {
                "pipeline": [
                    "edx_filters_pipelines.auth.pipelines.login.VerifyLoginReCaptchaToken"
                ],
                "fail_silently": False
            }
        }

    """

    def run_filter(self, user, **kwargs):  # pylint: disable=arguments-differ
        """
        Executes the filter logic to verify the reCAPTCHA token.

        `user` is None when the submitted email or username is unknown. The token is still verified then,
        so that the response does not reveal whether an account exists.

        Raises:
            StudentLoginRequested.PreventLogin: If the reCAPTCHA verification fails.
        """
        if not ENABLE_LOGIN_RECAPTCHA_VALIDATION.is_enabled():
            return {"user": user}

        # Unlike the registration filter, the login filter does not receive the submitted form data.
        request = get_current_request()
        token = request.POST.get("captcha_token", "") if request else ""
        if not verify_recaptcha_token(token):
            logger.error("Login reCAPTCHA token verification failed.")
            raise StudentLoginRequested.PreventLogin(
                message="reCAPTCHA verification failed. Please try again.",
                error_code="recaptcha-verification-failed",
            )
        logger.info("Login reCAPTCHA token verification passed.")
        return {"user": user}
