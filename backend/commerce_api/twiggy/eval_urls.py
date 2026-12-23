"""Eval URLs for testing."""

from fastapi import APIRouter
from twiggy.api.auth import router as auth_router

router = APIRouter(prefix="/api/eval", tags=["eval"])
router.include_router(auth_router)