"""Application errors with stable Spanish messages.

Error messages never include the API key, raw provider exception text, or request bodies.
"""

from __future__ import annotations


class AppError(Exception):
    status_code: int = 500
    code: str = "internal_error"
    default_message: str = "Error interno del servidor."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class InvalidRequestError(AppError):
    status_code = 400
    code = "invalid_request"
    default_message = "La solicitud no es válida."


class CommandValidationError(AppError):
    status_code = 422
    code = "invalid_commands"
    default_message = "El proveedor devolvió comandos de dibujo no válidos."


class InvalidApiKeyError(AppError):
    status_code = 401
    code = "invalid_api_key"
    default_message = "La API key no es válida o no tiene permisos."


class QuotaExceededError(AppError):
    status_code = 429
    code = "quota_exceeded"
    default_message = "Se agotó la cuota o el límite de peticiones del proveedor. Inténtalo más tarde."


class ModelUnavailableError(AppError):
    status_code = 502
    code = "model_unavailable"
    default_message = (
        "El modelo configurado no está disponible. Comprueba AI_MODEL / GEMINI_MODEL "
        "y su disponibilidad en tu cuenta."
    )


class GeminiConnectionError(AppError):
    status_code = 503
    code = "gemini_connection_error"
    default_message = "No se pudo conectar con el proveedor de IA. Comprueba tu conexión e inténtalo de nuevo."


class InvalidResponseError(AppError):
    status_code = 502
    code = "invalid_gemini_response"
    default_message = "El proveedor devolvió una respuesta incompleta o no válida. Inténtalo de nuevo."


class ConfigurationError(AppError):
    status_code = 500
    code = "configuration_error"
    default_message = "Falta configurar el proveedor de IA (AI_PROVIDER y AI_MODEL)."


class RenderError(AppError):
    status_code = 500
    code = "render_error"
    default_message = "No se pudo generar la imagen a partir de los comandos recibidos."


class PatternNotFoundError(AppError):
    status_code = 404
    code = "pattern_not_found"
    default_message = "El patrón solicitado no existe."
