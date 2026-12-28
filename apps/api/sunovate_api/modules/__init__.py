"""API modules of the modular monolith. Each module owns one router."""

from fastapi import APIRouter

from . import (
    approvals,
    audit,
    auth,
    dashboard,
    documents,
    exports,
    health,
    hermes,
    identity,
    knowledge,
    knowledge_versions,
    notifications,
    pending,
    savi_tasks,
    search,
    secure_viewer,
    system,
    work,
)


def build_api_router() -> APIRouter:
    router = APIRouter()
    for module in (
        health,
        auth,
        identity,
        knowledge,
        knowledge_versions,
        documents,
        search,
        dashboard,
        work,
        exports,
        pending,
        audit,
        approvals,
        notifications,
        hermes,
        savi_tasks,
        secure_viewer,
        system,
    ):
        router.include_router(module.router)
    return router
