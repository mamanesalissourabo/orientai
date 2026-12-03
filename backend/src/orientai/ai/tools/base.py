"""Types communs aux outils de l'agent."""

from pydantic import BaseModel


class ToolError(Exception):
    """Échec d'un outil, avec un message destiné à l'utilisateur (sans détail technique)."""


class ToolResult(BaseModel):
    """Résultat d'outil transmis au LLM : texte daté et sourcé + source citable."""

    name: str
    content: str
    source: str
    ok: bool = True
