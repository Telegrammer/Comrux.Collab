# Reference: `Comrux.Project` -> bytes content endpoint

## Зачем этот файл
Ниже собран референс из `../project/Comrux.Project` о том:

- как сервис проекта получает контент документа;
- как там оформлены HTTP-ручки на FastAPI;
- как выглядит архитектурная цепочка от HTTP до инфраструктурного gateway;
- что из этого важно для реализации своей ручки в `collab`, которая будет отдавать контент в виде `bytes`.

## Короткий вывод
`Comrux.Project` сам не вычисляет "последнюю версию" контента. Он:

1. находит документ и его `content_ref`;
2. проверяет доступ;
3. вызывает collaboration-сервис по HTTP `GET /content/{content_id}`;
4. получает `bytes` и просто прокидывает их наружу как `application/octet-stream`.

То есть ответственность за выбор "самого свежего" состояния контента лежит на collaboration-сервисе.

## Как это устроено в `Comrux.Project`

### 1. FastAPI controller
Точка входа:

- `src/presentation/http/controllers/projects/get_document_content.py`

Что делает controller:

- регистрирует `GET /{project_id}/doc/{document_id}/content`;
- использует `ErrorAwareRouter`;
- принимает `project_id`, `document_id`, optional bearer token;
- получает `GetDocumentContentHandler` через Dishka;
- возвращает `Response(content=content, media_type="application/octet-stream")`;
- явно описывает `responses={200: {"content": {"application/octet-stream": {}}}}`.

Это хороший шаблон для байтовой ручки.

### 2. Presentation handler
Файл:

- `src/presentation/handlers/get_document_content.py`

Handler очень тонкий:

- принимает `UUID4`;
- конвертирует примитивы в `GetDocumentContentRequest`;
- вызывает `GetDocumentContentUsecase`;
- возвращает `bytes`.

Идея: никаких HTTP-деталей в use case, только orchestration на уровне presentation.

### 3. Use case
Файл:

- `src/application/usecases/get_document_content.py`

Use case делает три вещи:

1. получает `DocumentReadContext` через `DocumentReadContextService`;
2. проверяет доступ к чтению для private-проекта;
3. вызывает `ContentQueryGateway.by_id(context.found_document.content_ref)`.

Ключевая строка по смыслу:

- use case не знает ничего про HTTP;
- use case не знает ничего про MinIO/Redis;
- use case знает только, что по `content_ref` можно получить `bytes`.

### 4. Context service
Файл:

- `src/application/services/document_read_context.py`

Он собирает контекст:

- загружает `Project`;
- загружает `Document`;
- проверяет, что документ принадлежит проекту;
- пытается определить текущего пользователя;
- возвращает `DocumentReadContext(current_user, project, document)`.

Это позволяет держать use case компактным.

### 5. Application port
Файл:

- `src/application/ports/gateways/content.py`

Порт минимальный:

```python
async def by_id(self, content_id: ContentId) -> bytes
```

Важная идея: application-слой хочет именно `bytes`, а не ORM-модель, не HTTP-response и не объект S3.

### 6. Infrastructure gateway
Файл:

- `src/infrastructure/adapters/gateways/content.py`

Реализация `HttpContentQueryGateway`:

- читает `base_url`, `content_path`, `timeout_seconds` из `Settings`;
- строит URL через `content_path.format(content_id=content_id.value)`;
- делает `httpx.AsyncClient().get(url)`;
- на `HTTPError` поднимает `GatewayFailedError`;
- возвращает `response.content`.

Конфиг:

- `src/setup/config.py`
- `content_path: str = "/content/{content_id}"`

Итого: `Comrux.Project` ожидает, что в collaboration-сервисе существует простой байтовый endpoint `GET /content/{content_id}`.

## Как там выглядят FastAPI-ручки в целом

Основной паттерн одинаковый:

1. factory-функция `create_*_router()`;
2. внутри создаётся `ErrorAwareRouter()`;
3. на endpoint вешается `@inject`;
4. зависимости приходят как `FromDishka[...]`;
5. в controller почти нет бизнес-логики;
6. всё уходит в handler/usecase;
7. маршруты агрегируются в `src/presentation/http/controllers/projects/__init__.py`;
8. верхний `projects_router` подключается в `src/app_factory.py`.

Практический шаблон для новой ручки в FastAPI:

- controller отвечает за HTTP-контракт;
- handler отвечает за адаптацию request/response;
- use case отвечает за бизнес-решение;
- port описывает нужную абстракцию;
- adapter реализует детали транспорта/хранилища;
- provider wiring собирает зависимости.

## Архитектура `Comrux.Project` по цепочке вызова

Для получения контента цепочка такая:

1. `app_factory.py`
2. `projects_router`
3. `create_get_document_content_router()`
4. `GetDocumentContentHandler`
5. `GetDocumentContentUsecase`
6. `DocumentReadContextService`
7. `ContentQueryGateway`
8. `HttpContentQueryGateway`
9. внешний HTTP вызов в collaboration-сервис

Регистрация зависимостей:

- `src/setup/providers/application_provider.py`
  - `content_query_gateway = provide(HttpContentQueryGateway, provides=ContentQueryGateway)`
  - `get_document_content_usecase = provide(GetDocumentContentUsecase)`
- `src/setup/providers/presentation_provider.py`
  - `get_document_content_handler = provide(GetDocumentContentHandler)`

## Что это означает для `collab`

### Что уже есть в текущем `collab`
В текущем сервисе уже есть логика чтения "самого свежего" контента:

- `src/infrastructure/adapters/gateways/document.py`
  - `DocumentQueryGatewayImpl.by_location(location)`
  - порядок чтения: `Redis draft -> MinIO latest.snapshot -> None`
- `src/infrastructure/adapters/gateways/document_version.py`
  - `load_latest(location)` делает то же самое на уровне версии

То есть механизм выбора актуального содержимого у вас уже есть.

### Важный интеграционный факт
По событиям видно, что сейчас `content_id` фактически равен `document_id`:

- `src/infrastructure/subscribers/documents/document_created.py`
  - документ создаётся из `message.document_id`
- `src/infrastructure/subscribers/documents/documents_deleted.py`
  - `content_ids` конвертируются в `DocumentId`

Но для доступа к файлу в storage этого мало, потому что ключи в MinIO включают и `group_id`:

- `src/infrastructure/adapters/storage_key.py`
  - `"{group_id}/{doc_id}/latest.snapshot"`

Значит, в текущем `collab` есть архитектурный разрыв:

- внешний контракт `GET /content/{content_id}` просит только `content_id`;
- внутренняя storage-модель требует `group_id + document_id`.

## Главный риск перед реализацией ручки
Точный аналог `Comrux.Project`-контракта нельзя реализовать "в лоб", если у вас нет способа восстановить `group_id` по одному `content_id`.

Нужен один из вариантов:

1. добавить индекс `content_id -> group_id`;
2. хранить документ в query-store, где можно найти `DocumentLocation` по `content_id`;
3. изменить HTTP-контракт в `collab` на что-то вроде:
   - `GET /groups/{group_id}/content/{content_id}`
   - или `GET /content/{content_id}?group_id=...`

Если нужен строгий контракт совместимый с `Comrux.Project`, то лучший путь:

1. при обработке `document.created` сохранять mapping `document_id -> group_id`;
2. в новой ручке резолвить `DocumentLocation`;
3. дальше читать актуальные байты через существующий query gateway;
4. возвращать `application/octet-stream`.

## Как лучше встроить это в текущий `collab`

### Рекомендуемая архитектурная цепочка
Если делать в стиле `Comrux.Project`, то новая ручка может выглядеть так:

1. HTTP controller
   - новый router в `src/presentation/http/controllers/...`
   - endpoint `GET /content/{content_id}`
2. Presentation handler
   - `GetDocumentContentHandler`
3. Application use case
   - `GetDocumentContentUsecase`
4. Application port
   - например, resolver `ContentLocationQueryGateway`
   - либо reuse существующего gateway, если location уже можно получить
5. Infrastructure adapter
   - реализация резолвера `content_id -> DocumentLocation`
6. Existing content reader
   - reuse `DocumentQueryGateway.by_location(...)`
   - либо `DocumentVersionQueryGateway.load_latest(...)`

### Практически для байтового ответа
Самый близкий к задаче источник уже сейчас:

- `DocumentQueryGateway.by_location(location) -> Document | None`

Из него можно взять:

- `document.content`

Плюс:

- он уже инкапсулирует логику "draft first, latest snapshot second".

Поэтому для HTTP endpoint это часто удобнее, чем работать напрямую с `DocumentVersionQueryGateway`.

## Рекомендуемый контракт ручки

### Если нужна совместимость с `Comrux.Project`
Делать:

- `GET /content/{content_id}`
- `200 OK`
- `Content-Type: application/octet-stream`
- body: сырые `bytes`

Но только после появления резолвера `content_id -> group_id`.

### Если нужна быстрая внутренняя реализация без нового индекса
Делать:

- `GET /groups/{group_id}/content/{content_id}`

Тогда можно сразу собрать `DocumentLocation(content_id, group_id)` и читать контент без дополнительного lookup.

## Как должна выглядеть FastAPI-ручка по образцу

Минимально по стилю `Comrux.Project`:

- `APIRouter` / `ErrorAwareRouter`
- `@router.get(...)`
- `response_class=Response`
- `responses={200: {"content": {"application/octet-stream": {}}}}`
- `@inject`
- `handler: FromDishka[...]`
- `return Response(content=content, media_type="application/octet-stream")`

## Что брать за основу при реализации

Из `Comrux.Project`:

- controller pattern: `src/presentation/http/controllers/projects/get_document_content.py`
- handler pattern: `src/presentation/handlers/get_document_content.py`
- usecase pattern: `src/application/usecases/get_document_content.py`
- provider wiring:
  - `src/setup/providers/application_provider.py`
  - `src/setup/providers/presentation_provider.py`

Из текущего `collab`:

- способ чтения latest bytes:
  - `src/infrastructure/adapters/gateways/document.py`
  - `src/infrastructure/adapters/gateways/document_version.py`
- существующий FastAPI app:
  - `src/app_factory.py`
- текущий presentation style через handler:
  - `src/presentation/handlers/edit_document.py`

## Итог
Если формулировать совсем коротко:

- `Comrux.Project` ждёт от `collab` простой байтовый endpoint;
- "последнюю версию" он не выбирает сам, а делегирует это `collab`;
- в текущем `collab` логика получения latest bytes уже есть;
- основной недостающий кусок для точного `GET /content/{content_id}` — резолвинг `group_id` по `content_id`.

После решения этого вопроса ручка собирается довольно прямолинейно в стиле:

- FastAPI controller -> handler -> use case -> location resolver -> existing document query gateway -> `Response(bytes, application/octet-stream)`.
