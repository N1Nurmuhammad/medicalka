"""The admin APIRouter instance, gated by the X-Admin-Token header."""

from fastapi import APIRouter, Depends

from ..auth.deps import require_admin

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)]
)
