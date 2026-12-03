"""Prompts versionnés (templates Jinja), rendus avec des variables strictes."""

from functools import lru_cache
from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined


class PromptLibrary:
    def __init__(self) -> None:
        self._env = Environment(
            loader=PackageLoader("orientai.ai.prompts", "templates"),
            undefined=StrictUndefined,  # une variable manquante est une erreur, pas un vide
            autoescape=False,
            keep_trailing_newline=False,
        )

    def render(self, name: str, **context: Any) -> str:
        return self._env.get_template(f"{name}.md.j2").render(**context).strip()


@lru_cache
def get_prompt_library() -> PromptLibrary:
    return PromptLibrary()
