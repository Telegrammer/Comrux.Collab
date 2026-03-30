from fastapi import APIRouter

from .content import create_get_document_content_router

http_router = APIRouter()
http_router.include_router(create_get_document_content_router())
