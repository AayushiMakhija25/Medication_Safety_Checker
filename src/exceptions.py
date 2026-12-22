"""Application-specific exceptions."""


class MedicationSafetyError(Exception):
    """Base error for this application."""


class AuthenticationError(MedicationSafetyError):
    """Raised when login credentials are missing or invalid."""


class ValidationError(MedicationSafetyError, ValueError):
    """Raised when user input fails validation."""


class ExternalSourceError(MedicationSafetyError):
    """Raised when a third-party dataset API call fails."""
