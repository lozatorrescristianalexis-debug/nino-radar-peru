from fastapi import APIRouter

from . import climate, reference, status, territories
from .store import RadarStore


def build_router(store: RadarStore) -> APIRouter:
    router = APIRouter()
    for module in (status, reference, climate, territories):
        router.include_router(module.build_router(store))
    return router
