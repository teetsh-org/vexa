"""Take an authenticated-bot identity out of service, or put it back, from inside the meeting-api
container. The next spawn follows; nothing restarts and no running bot is touched.

    python -m meeting_api.bot_spawn.identity_service list
    python -m meeting_api.bot_spawn.identity_service disable <path> [reason]
    python -m meeting_api.bot_spawn.identity_service enable <path>

``path`` is the identity's userdata path. One the pool does not hold is accepted, so an identity
can be set aside before it is added. ``list`` prints a JSON object per identity: the pool in order,
then the disabled ones outside it (``name`` null).
"""
from __future__ import annotations

import argparse
import asyncio
import json

from .identities import BotIdentity, load_identities


async def disable(session_factory, path: str, reason: str) -> None:
    from sqlalchemy.dialects.postgresql import insert

    from ..sessions.models import DisabledBotIdentity

    async with session_factory() as db:
        await db.execute(
            insert(DisabledBotIdentity).values(path=path, reason=reason)
            .on_conflict_do_nothing(index_elements=["path"])
        )
        await db.commit()


async def enable(session_factory, path: str) -> None:
    from sqlalchemy import delete

    from ..sessions.models import DisabledBotIdentity

    async with session_factory() as db:
        await db.execute(delete(DisabledBotIdentity).where(DisabledBotIdentity.path == path))
        await db.commit()


async def describe(session_factory, pool: list[BotIdentity]) -> list[dict]:
    from sqlalchemy import select

    from ..sessions.models import DisabledBotIdentity

    async with session_factory() as db:
        rows = (await db.execute(
            select(DisabledBotIdentity).order_by(DisabledBotIdentity.path)
        )).scalars().all()
    disabled = {r.path: r for r in rows}

    def entry(name, path):
        row = disabled.get(path)
        out = {"name": name, "path": path, "enabled": row is None}
        if row is not None:
            out.update(reason=row.reason, meeting_id=row.meeting_id,
                       disabled_at=row.disabled_at.isoformat() + "Z")
        return out

    known = {i.path for i in pool}
    return [entry(i.name, i.path) for i in pool] + [
        entry(None, p) for p in disabled if p not in known
    ]


async def _run(args: argparse.Namespace) -> None:
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from ..__main__ import _database_url
    from ..db import build_engine

    engine = build_engine(_database_url())
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        if args.command == "disable":
            await disable(session_factory, args.path, args.reason)
        elif args.command == "enable":
            await enable(session_factory, args.path)
        else:
            for item in await describe(session_factory, load_identities()):
                print(json.dumps(item))
    finally:
        await engine.dispose()


def _path(raw: str) -> str:
    path = raw.strip().strip("/")
    if not path:
        raise argparse.ArgumentTypeError("the userdata path is empty")
    return path


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="python -m meeting_api.bot_spawn.identity_service")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    off = commands.add_parser("disable")
    off.add_argument("path", type=_path)
    off.add_argument("reason", nargs="?", default="operator")
    on = commands.add_parser("enable")
    on.add_argument("path", type=_path)
    asyncio.run(_run(parser.parse_args(argv)))


if __name__ == "__main__":
    main()
