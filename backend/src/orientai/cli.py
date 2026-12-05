"""Commandes en ligne : ingestion, conversation en terminal, évaluation.

orientai ingest          reconstruit l'index Qdrant depuis knowledge_base/
orientai seed-catalog    importe le catalogue des établissements
orientai seed-opportunities  importe bourses et concours (après seed-catalog)
orientai chat            converse avec l'agent (vrai LLM + vraie base)
orientai eval [--only X] rejoue le jeu d'évaluation (tests/eval/cases.yaml)
orientai create-admin E-MAIL  crée un administrateur (mot de passe demandé ou
                         ORIENTAI_ADMIN_PASSWORD) ou promeut un compte existant
orientai jobs reminders  crée les rappels d'échéance (tâche quotidienne du planificateur)
orientai jobs emails     envoie les notifications en attente par e-mail
"""

import argparse
import asyncio
import sys

from orientai.ai.agent import (
    DoneEvent,
    SourcesEvent,
    StepEvent,
    TokenEvent,
    TurnInput,
    VerificationEvent,
)
from orientai.ai.funnel import FunnelState
from orientai.ai.llm import ChatMessage
from orientai.ai.runtime import open_runtime
from orientai.core.config import get_settings
from orientai.core.logging import configure_logging
from orientai.rag.ingest import ingest_knowledge_base


async def _ingest() -> int:
    settings = get_settings()
    async with open_runtime(settings) as runtime:
        report = await ingest_knowledge_base(
            settings.knowledge_base_dir,
            runtime.store,
            runtime.embedder,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
    print(f"Index « {report.collection} » : {report.sources} sources, {report.chunks} segments.")
    if report.empty_sources:
        print("Sources sans texte (PDF scannés ?) :", ", ".join(report.empty_sources))
    return 0


async def _seed(kind: str) -> int:
    """Importe un jeu de données YAML (journalisé comme depuis le back-office)."""
    from orientai.db.session import get_sessionmaker
    from orientai.domain.admin.models import RunKind
    from orientai.domain.admin.service import AdminService

    run_kind = RunKind.CATALOGUE if kind == "seed-catalog" else RunKind.OPPORTUNITES
    async with get_sessionmaker()() as session:
        run = await AdminService(session, get_settings()).run_import(run_kind)
    details = ", ".join(f"{name} : {value}" for name, value in run.summary.items())
    print(f"Import {run_kind.value} réussi ({details}).")
    return 0


async def _create_admin(email: str, name: str | None) -> int:
    """Crée un compte administrateur, ou ajoute le rôle à un compte existant."""
    import getpass
    import os

    from pydantic import TypeAdapter, ValidationError

    from orientai.core.security import hash_password
    from orientai.db.session import get_sessionmaker
    from orientai.domain.users.models import Role, User, UserRole
    from orientai.domain.users.repository import UserRepository
    from orientai.domain.users.schemas import Email

    try:  # même validation que l'API : sinon le compte ne pourrait pas se connecter
        email = TypeAdapter(Email).validate_python(email)
    except ValidationError:
        print(f"Adresse e-mail invalide : {email}", file=sys.stderr)
        return 1
    async with get_sessionmaker()() as session:
        user = await UserRepository(session).get_by_email(email)
        if user is not None:
            if user.has_role(Role.ADMIN):
                print(f"{email} est déjà administrateur.")
                return 0
            user.role_links.append(UserRole(role=Role.ADMIN))
            await session.commit()
            print(f"Rôle administrateur ajouté à {email}.")
            return 0
        password = os.environ.get("ORIENTAI_ADMIN_PASSWORD") or getpass.getpass(
            "Mot de passe (8 caractères minimum) : "
        )
        if len(password) < 8:
            print("Mot de passe trop court.", file=sys.stderr)
            return 1
        session.add(
            User(
                email=email,
                password_hash=hash_password(password),
                full_name=name or "Administrateur",
                role_links=[UserRole(role=Role.ADMIN)],
            )
        )
        await session.commit()
    print(f"Compte administrateur créé : {email}.")
    return 0


async def _jobs(name: str) -> int:
    from orientai.core.mail import build_mailer
    from orientai.db.session import get_sessionmaker
    from orientai.domain.notifications.delivery import refresh_all_deadlines, send_email_digests

    settings = get_settings()
    sessions = get_sessionmaker()
    if name == "reminders":
        users = await refresh_all_deadlines(sessions)
        print(f"Rappels d'échéance vérifiés pour {users} compte(s).")
    else:
        report = await send_email_digests(sessions, build_mailer(settings), settings)
        print(f"E-mails envoyés : {report.sent} ; notifications écartées : {report.skipped}.")
    return 0


def _openapi(output: str) -> int:
    """Écrit le schéma OpenAPI (source des types TypeScript du frontend)."""
    import json
    from pathlib import Path

    from orientai.core.config import Settings
    from orientai.main import create_app

    app = create_app(Settings(app_env="test", agent_enabled=False, scheduler_enabled=False))
    Path(output).write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Schéma OpenAPI écrit dans {output}")
    return 0


async def _chat() -> int:
    settings = get_settings()
    history: list[ChatMessage] = []
    funnel = FunnelState()
    async with open_runtime(settings) as runtime:
        print("OrientAI — tape « quitter » pour sortir.\n")
        while True:
            message = await asyncio.to_thread(input, "Toi > ")
            if message.strip().lower() in {"quitter", "exit", "quit"}:
                return 0
            print("OrientAI > ", end="", flush=True)
            async for event in runtime.agent.run(
                TurnInput(message=message, history=history, funnel=funnel)
            ):
                match event:
                    case StepEvent():
                        print(f"[étape : {event.title}]\n", end="", flush=True)
                    case TokenEvent():
                        print(event.text, end="", flush=True)
                    case SourcesEvent():
                        pass
                    case VerificationEvent() if not event.report.grounded:
                        issues = ", ".join(f"{i.kind}={i.detail}" for i in event.report.issues)
                        print(f"\n[vérification : {issues}]", end="")
                    case DoneEvent():
                        funnel = event.funnel
                        history += [
                            ChatMessage(role="user", content=message),
                            ChatMessage(role="assistant", content=event.answer),
                        ]
            print("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orientai")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest", help="Reconstruit l'index de la base de connaissances")
    sub.add_parser("chat", help="Converse avec l'agent dans le terminal")
    sub.add_parser("seed-catalog", help="Importe le catalogue (knowledge_base/datasets/catalog)")
    sub.add_parser(
        "seed-opportunities",
        help="Importe bourses et concours (knowledge_base/datasets/opportunities)",
    )
    openapi_parser = sub.add_parser("openapi", help="Écrit le schéma OpenAPI de l'API")
    openapi_parser.add_argument("--output", default="openapi.json")
    eval_parser = sub.add_parser("eval", help="Rejoue le jeu d'évaluation")
    eval_parser.add_argument("--only", help="Identifiant d'un cas à rejouer")
    eval_parser.add_argument(
        "--smoke", action="store_true", help="Sous-ensemble rapide (≈ 8 cas) pour le développement"
    )
    admin_parser = sub.add_parser("create-admin", help="Crée (ou promeut) un administrateur")
    admin_parser.add_argument("email")
    admin_parser.add_argument("--name", help="Nom affiché (nouveau compte)")
    jobs_parser = sub.add_parser("jobs", help="Exécute une tâche planifiée immédiatement")
    jobs_parser.add_argument("job", choices=["reminders", "emails"])
    args = parser.parse_args(argv)

    configure_logging(get_settings().model_copy(update={"log_level": "WARNING"}))
    if args.command == "ingest":
        return asyncio.run(_ingest())
    if args.command == "chat":
        return asyncio.run(_chat())
    if args.command in ("seed-catalog", "seed-opportunities"):
        return asyncio.run(_seed(args.command))
    if args.command == "create-admin":
        return asyncio.run(_create_admin(args.email, args.name))
    if args.command == "openapi":
        return _openapi(args.output)
    if args.command == "jobs":
        return asyncio.run(_jobs(args.job))
    from orientai.evaluation import run_evaluation

    return asyncio.run(run_evaluation(only=args.only, smoke=args.smoke))


if __name__ == "__main__":
    sys.exit(main())
