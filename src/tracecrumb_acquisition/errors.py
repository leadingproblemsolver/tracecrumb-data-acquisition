class TraceCrumbError(Exception):
    """Base exception for controlled CLI failures."""


class ConfigurationError(TraceCrumbError):
    """Raised when repository or run configuration is invalid."""


class ProviderError(TraceCrumbError):
    """Raised when an external provider request fails."""


class QualityGateError(TraceCrumbError):
    """Raised when a configured quality gate cannot be evaluated."""
