from typing import AsyncGenerator

from dishka import Provider, provide, Scope, from_context
from types_aiobotocore_s3 import S3Client
from aiobotocore.session import get_session
from redis.asyncio import Redis

from setup.config import Settings


class DatabaseProvider(Provider):
    scope = Scope.APP
    settings = from_context(Settings)

    @provide
    async def provide_s3_client(
        self,
        settings: Settings,
    ) -> AsyncGenerator[S3Client, None]:
        async with get_session().create_client(
            service_name="s3",
            endpoint_url=settings.db.s3_endpoint_url,
            aws_access_key_id=settings.db.s3_access_key,
            aws_secret_access_key=settings.db.s3_secret_key,
            region_name=settings.db.s3_region,
        ) as client:
            yield client

    @provide
    async def provide_redis(
        self,
        settings: Settings,
    ) -> AsyncGenerator[Redis, None]:
        redis = Redis.from_url(str(settings.db.redis_url), decode_responses=False)
        yield redis
        await redis.aclose()
