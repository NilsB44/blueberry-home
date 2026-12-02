"""Puts this version's project docs (backlog, milestones, plan, setup guides) in the owner's
My files, under Project, so they can be read on the phone. The folder is replaced on every
start, which on the Pi means every update, so it always matches what is installed."""

import shutil

from sqlmodel import Session, select

from app.auth.models import User
from app.config import get_settings
from app.db import get_engine
from app.modules.files.router import space_root

FOLDER = "Project"


def sync() -> None:
    src = get_settings().project_docs_dir
    if not src.is_dir():
        return
    with Session(get_engine()) as session:
        owner = session.exec(select(User).where(User.is_owner == True)).first()  # noqa: E712
    if owner is None:
        return
    dest = space_root("home", owner.id) / FOLDER
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir()
    for doc in sorted(src.glob("*.md")):
        shutil.copyfile(doc, dest / doc.name)
