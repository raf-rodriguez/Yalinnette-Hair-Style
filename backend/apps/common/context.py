"""Per-request context (correlation id) shared with logging and audit."""
import contextvars

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")
