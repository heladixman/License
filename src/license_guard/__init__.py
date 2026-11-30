"""Client license key verification and protection package."""

from .client import (
    LicenseError,
    deactivate_license,
    get_current_user,
    get_machine_id,
    protect,
    require_license,
)

__all__ = [
    "LicenseError",
    "deactivate_license",
    "get_current_user",
    "get_machine_id",
    "protect",
    "require_license",
]
