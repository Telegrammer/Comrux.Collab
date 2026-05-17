from contextlib import asynccontextmanager
from dishka import make_async_container, AsyncContainer
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import dishka.integrations.fastapi as fastapi_integration
import dishka.integrations.faststream as faststream_integration
from faststream.kafka import KafkaBroker
from faststream import ContextRepo, FastStream
import logging
import json

from setup import (
    Settings,
    settings,
    DatabaseProvider,
    ApplicationProvider,
    DomainProvider,
    PresentationProvider,
    RoomProvider,
)
from application.ports.room import SavePolicy

from infrastructure.subscribers.documents import (
    document_created_sub_router,
    documents_deleted_sub_router,
)
from infrastructure.subscribers.middlewares import InjectDocumentIdFromMessageMiddleware
from presentation.http import http_router
from presentation.ws.controllers.documents import router

logger = logging.getLogger("__name__")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def create_app() -> FastAPI:
    broker = KafkaBroker(str(settings.transport.kafka_url).replace("kafka://", ""))
    container: AsyncContainer = make_async_container(
        DatabaseProvider(),
        DomainProvider(),
        ApplicationProvider(),
        PresentationProvider(),
        RoomProvider(),
        context={Settings: settings, KafkaBroker: broker},
    )

    broker.include_router(document_created_sub_router)
    broker.include_router(documents_deleted_sub_router)
    faststream_integration.setup_dishka(
        container, FastStream(broker, context=ContextRepo())
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        save_policy = await container.get(SavePolicy)
        await save_policy.start()
        await broker.start()
        yield
        await save_policy.stop()
        await broker.stop()
        await container.close()

    app = FastAPI(lifespan=lifespan)
    app.include_router(http_router)
    app.include_router(router)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:8008",
            "http://127.0.0.1:8008",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://26.148.37.12:3000",
            "http://0.0.0.0:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    fastapi_integration.setup_dishka(container=container, app=app)

    logger.info("App created")
    with open("openapi.json", "w") as f:
        json.dump(app.openapi(), f)
    return app
