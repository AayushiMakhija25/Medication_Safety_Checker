"""Application-specific exceptions."""


class MedicationSafetyError(Exception):
    """Base error for this application."""


class AuthenticationError(MedicationSafetyError):
    """Raised when login credentials are missing or invalid."""


class ValidationError(MedicationSafetyError, ValueError):
    """Raised when user input fails validation."""


class ExternalSourceError(MedicationSafetyError):
    """Raised when a third-party dataset API call fails."""


class PatientNotFoundError(MedicationSafetyError):
    """Raised when a requested patient profile does not exist."""


class DuplicatePatientError(ValidationError):
    """Raised when a patient ID is already assigned to a profile."""


class MedicationNotFoundError(MedicationSafetyError):
    """Raised when a requested medication record does not exist."""


class ImportValidationError(ValidationError):
    """Raised when imported reference or rule data fails validation."""


class StagingRecordNotFoundError(MedicationSafetyError):
    """Raised when a staging record cannot be found."""


class AnalysisNotFoundError(MedicationSafetyError):
    """Raised when a requested screening analysis cannot be found."""


class AlertNotFoundError(MedicationSafetyError):
    """Raised when a requested safety alert cannot be found."""
