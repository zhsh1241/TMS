class BackboneError(Exception):
    """Base error for the GTMS transactional backbone."""


class NotFoundError(BackboneError):
    """Raised when a record cannot be found."""


class ValidationError(BackboneError):
    """Raised when user input or system state is invalid."""


class AuthorizationError(BackboneError):
    """Raised when a user lacks required access."""


class ConflictError(BackboneError):
    """Raised when optimistic locking or idempotency conflicts occur."""
