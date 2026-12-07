class AgentError(Exception):
    """Base error for the project."""


class ConfigError(AgentError):
    """Missing or invalid configuration (e.g. API key not set)."""


class LLMError(AgentError):
    """Gemini call or response parsing failed."""


class ToolError(AgentError):
    """A research tool failed."""
