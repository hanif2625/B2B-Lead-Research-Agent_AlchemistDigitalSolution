
"""Async wrapper around the Google GenAI SDK with bounded transient-error retries."""

import logging
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from app.config import Settings, get_settings
from app.exceptions import ConfigError, LLMError
from app.utils import extract_json

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _is_transient_error(error: BaseException) -> bool:
    """Retry temporary server, rate-limit and network errors only."""

    if isinstance(error, (TimeoutError, ConnectionError, OSError)):
        return True

    status = getattr(error, "status_code", None)

    if status is None:
        status = getattr(error, "code", None)

    if status is None:
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", None)

    try:
        status = int(status)
    except (TypeError, ValueError):
        status = None

    return status in {408, 429, 500, 502, 503, 504}


class GeminiClient:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

        if not self.settings.gemini_configured:
            raise ConfigError(
                "GEMINI_API_KEY is not set. "
                "Add it to .env (https://aistudio.google.com/apikey)"
            )

        self._client = genai.Client(
            api_key=self.settings.gemini_api_key
        )
        self.model = self.settings.gemini_model

    @retry(
        retry=retry_if_exception(_is_transient_error),
        stop=stop_after_attempt(4),
        wait=wait_random_exponential(multiplier=2, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _call(
        self,
        contents,
        config: types.GenerateContentConfig,
    ):
        logger.info("Calling Gemini model: %s", self.model)

        return await self._client.aio.models.generate_content(
            model=self.model,
            contents=contents,
            config=config,
        )

    async def generate(
        self,
        contents: list[types.Content] | str,
        system_instruction: str | None = None,
        tools: list[types.Tool] | None = None,
        json_mode: bool = False,
        temperature: float | None = None,
    ):
        cfg = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=(
                self.settings.gemini_temperature
                if temperature is None
                else temperature
            ),
            max_output_tokens=self.settings.gemini_max_output_tokens,
            tools=tools,
            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(disable=True)
                if tools
                else None
            ),
            response_mime_type=(
                "application/json" if json_mode else None
            ),
        )

        try:
            return await self._call(contents, cfg)

        except Exception as e:
            logger.exception(
                "Gemini generation failed using model %s",
                self.model,
            )
            raise LLMError(
                f"Gemini request failed using {self.model}: {e}"
            ) from e

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        system_instruction: str | None = None,
        temperature: float = 0.2,
    ) -> T:
        """Generate JSON and validate it against a Pydantic model."""

        import json

        full = (
            f"{prompt}\n\n"
            "Return ONLY one valid JSON object (no markdown) "
            "matching this JSON Schema:\n"
            f"{json.dumps(schema.model_json_schema())}"
        )

        last_err: Exception | None = None

        for attempt in range(2):
            resp = await self.generate(
                full,
                system_instruction,
                json_mode=True,
                temperature=temperature,
            )

            response_text = resp.text or ""

            try:
                return schema.model_validate_json(
                    extract_json(response_text)
                )

            except (ValueError, ValidationError) as e:
                last_err = e

                logger.warning(
                    "Structured parse failed (attempt %s): %s",
                    attempt + 1,
                    e,
                )

                full += (
                    "\n\nYour previous output was invalid "
                    f"({str(e)[:300]}). "
                    "Fix it and return valid JSON only."
                )

        raise LLMError(
            f"Could not get valid {schema.__name__} from Gemini: "
            f"{last_err}"
        )


def build_tool(declarations: list[dict]) -> types.Tool:
    """Convert JSON-schema-style declarations into a Gemini Tool."""

    fns = [
        types.FunctionDeclaration(
            name=d["name"],
            description=d["description"],
            parameters=types.Schema.model_validate(d["parameters"]),
        )
        for d in declarations
    ]

    return types.Tool(function_declarations=fns)
