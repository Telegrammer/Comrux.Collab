from typing import AsyncGenerator

from dishka import Provider, provide, Scope, from_context

from setup.config import Settings


class DatabaseProvider(Provider):
    scope = Scope.APP
    settings = from_context(Settings)
