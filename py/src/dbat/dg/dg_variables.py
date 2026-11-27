"""Setting script variables, as libs/dbat/src/dg/dg_variables.cpp: so far add_var(), which loading uses."""

from __future__ import annotations

from dbat.consts import MAX_DG_VAR_LENGTH
from dbat.dg.vars import var_store
from dbat.util.log import mud_log

__all__ = ["add_var"]


def add_var(store: var_store, name: str, value: str, id_: int) -> None:
    if "." in name:
        mud_log("add_var() : Attempt to add illegal var: {}", name)
        return
    if len(value) > MAX_DG_VAR_LENGTH:
        mud_log("SYSERR: Script variable {} is longer than {:d} characters; cutting it there.", name, MAX_DG_VAR_LENGTH)
        value = value[:MAX_DG_VAR_LENGTH]
    store.set(name, value, id_)
