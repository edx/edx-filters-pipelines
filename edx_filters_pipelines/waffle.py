"""
Feature toggles used in the filters_pipelines app.
"""
from edx_toggles.toggles import SettingToggle, WaffleFlag

WAFFLE_NAMESPACE = 'filters_pipelines'

# .. toggle_name: filters_pipelines.enable_registration_recaptcha_validation
# .. toggle_implementation: WaffleFlag
# .. toggle_default: False
# .. toggle_description: Waffle flag to enable reCAPTCHA validation on registration
# .. toggle_use_cases: circuit_breaker
# .. toggle_creation_date: 2025-08-26
# .. toggle_target_removal_date: None because this is a long-term feature
# .. toggle_warning: When the flag is ON, recaptcha validation is enabled on registration.
ENABLE_RECAPTCHA_VALIDATION = WaffleFlag(f'{WAFFLE_NAMESPACE}.enable_registration_recaptcha_validation', __name__)

# .. toggle_name: filters_pipelines.enable_registration_recaptcha_score_validation
# .. toggle_implementation: WaffleFlag
# .. toggle_default: False
# .. toggle_description: Reject registration reCAPTCHA tokens scoring below RECAPTCHA_MIN_SCORE (default 0.5).
# .. toggle_use_cases: circuit_breaker
# .. toggle_creation_date: 2026-12-28
# .. toggle_target_removal_date: None because this is a long-term feature
# .. toggle_warning: Requires filters_pipelines.enable_registration_recaptcha_validation.
ENABLE_RECAPTCHA_SCORE_VALIDATION = WaffleFlag(
    f'{WAFFLE_NAMESPACE}.enable_registration_recaptcha_score_validation', __name__
)

# .. toggle_name: filters_pipelines.enable_login_recaptcha_validation
# .. toggle_implementation: WaffleFlag
# .. toggle_default: False
# .. toggle_description: Waffle flag to enable reCAPTCHA validation on login
# .. toggle_use_cases: circuit_breaker
# .. toggle_creation_date: 2026-12-29
# .. toggle_target_removal_date: None because this is a long-term feature
# .. toggle_warning: Enable only after the login pages send captcha_token, otherwise password logins fail.
#   Mobile logins (OAuth password grant) are only verified when edx-platform's
#   oauth_dispatch.enable_login_filter_for_password_grant is also ON.
#   Scores are checked when filters_pipelines.enable_login_recaptcha_score_validation is also ON.
ENABLE_LOGIN_RECAPTCHA_VALIDATION = WaffleFlag(f'{WAFFLE_NAMESPACE}.enable_login_recaptcha_validation', __name__)

# .. toggle_name: filters_pipelines.enable_login_recaptcha_score_validation
# .. toggle_implementation: WaffleFlag
# .. toggle_default: False
# .. toggle_description: Reject login reCAPTCHA tokens scoring below RECAPTCHA_LOGIN_MIN_SCORE (default 0.5).
# .. toggle_use_cases: circuit_breaker
# .. toggle_creation_date: 2026-12-31
# .. toggle_target_removal_date: None because this is a long-term feature
# .. toggle_warning: Requires filters_pipelines.enable_login_recaptcha_validation.
ENABLE_LOGIN_RECAPTCHA_SCORE_VALIDATION = WaffleFlag(
    f'{WAFFLE_NAMESPACE}.enable_login_recaptcha_score_validation', __name__
)

# .. toggle_name: FILTERS_PIPELINES_ENABLE_MANAGEMENT_COMMAND_MONITORING
# .. toggle_implementation: SettingToggle
# .. toggle_default: False
# .. toggle_description: Settings toggle to enable Datadog monitoring for Django management commands.
# .. toggle_use_cases: opt_in
# .. toggle_creation_date: 2026-03-26
# .. toggle_target_removal_date: None because this is a long-term feature
# .. toggle_warning: When the setting is True, management command execution is wrapped with Datadog monitoring.
ENABLE_MANAGEMENT_COMMAND_MONITORING = SettingToggle(
    'FILTERS_PIPELINES_ENABLE_MANAGEMENT_COMMAND_MONITORING',
    default=False,
)
