"""The users APIRouter instance. Endpoints are registered in views.py."""

from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["users"])
