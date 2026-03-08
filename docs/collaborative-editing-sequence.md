# Диаграмма последовательности: совместное редактирование документа

## Текстовое описание процесса

### 1. Подключение к комнате

- **Актор A** подключается к WebSocket endpoint `/ws` с тикетом.
- Endpoint валидирует тикет (без детализации).
- WebSocket принимается (`accept()`).
- Вызывается **JoinDocumentRoomUsecase** с `location` из тикета.
- **RoomRegistry** проверяет, есть ли уже активная комната для документа:
  - Если да — возвращает существующую комнату.
  - Если нет — загружает Document (Redis draft → MinIO latest), создаёт YRoom с YDoc, регистрирует в Registry.
- **ServeConnectionUsecase** передаёт соединение в Room: `room.handle_connection(connection)`.
- Room вызывает `yroom.serve(connection)` — ypy_websocket начинает синхронизацию Y.js.
- **Актор B** подключается по той же схеме и попадает в ту же комнату.

### 2. Редактирование

- Акторы отправляют Y.js updates через WebSocket.
- **YpyRoom** применяет обновления к YDoc, при каждом изменении срабатывает `observe_after_transaction`.
- Room публикует `room_modified` в **RoomEventPublisher**.
- YRoom рассылает обновления всем подключённым клиентам (синхронизация CRDT).
- **PeriodicSavePolicy** каждые ~30 сек вызывает **RoomSaver.save_if_dirty**.
- RoomSaver берёт snapshot (`Y.encode_state_as_update`), вызывает **DocumentVersionCommandGateway.save_draft**.
- Черновик сохраняется в **Redis** (ключ `doc:{id}:draft`).

### 3. Выход и завершение сессии

- Актор отключается (WebSocket disconnect).
- В `finally` **ServeConnectionUsecase** публикует `client_left`.
- **RoomLifecycleHandler** обрабатывает `on_client_left`:
  - Проверяет, пуста ли комната (`room.is_empty`).
  - Если пуста — вызывает `save_policy.on_room_closed`, затем:
    - Берёт snapshot у Room.
    - Вызывает **DocumentVersionCommandGateway.commit_version**.
- **commit_version**:
  - Создаёт DocumentVersion (snapshot, delta, state_vector) через доменный сервис.
  - Записывает в **MinIO**: `versions/{n}/snapshot.bin`, `delta.bin`, `state_vector.bin`.
  - Обновляет `latest.snapshot` в MinIO.
  - Обновляет метаданные в Redis, удаляет черновик.
- Room удаляется из **RoomRegistry**.

---

## PlantUML (для UML-редакторов)

См. файл `collaborative-editing-sequence.puml` в этой папке.

---

## Mermaid (альтернатива)

```mermaid
sequenceDiagram
    participant A as Актор A
    participant B as Актор B
    participant WS as WS Endpoint
    participant Join as JoinDocumentRoom
    participant Reg as RoomRegistry
    participant Room as Room (YpyRoom)
    participant Serve as ServeConnection
    participant Events as RoomEventPublisher
    participant Saver as RoomSaver
    participant Lifecycle as RoomLifecycle
    participant Gateway as DocumentVersionGateway
    participant Redis as Redis
    participant MinIO as MinIO

    Note over A,MinIO: Подключение
    A->>WS: WS connect (ticket)
    WS->>WS: accept()
    WS->>Join: JoinDocumentRoomRequest
    Join->>Reg: get(location)
    alt Комната есть
        Reg-->>Join: room
    else Комнаты нет
        Join->>Join: Загрузить Document, создать YRoom
        Join->>Reg: register(location, room)
        Reg-->>Join: room
    end
    Join-->>WS: room
    WS->>Serve: ServeConnectionRequest
    Serve->>Room: handle_connection
    Room->>Room: yroom.serve(connection)

    B->>WS: WS connect
    Note over B,MinIO: B подключается аналогично

    Note over A,MinIO: Редактирование
    A->>Room: Y.js update
    Room->>Room: YDoc.apply_update
    Room->>Events: publish_room_modified
    Room->>B: broadcast update

    B->>Room: Y.js update
    Room->>Events: publish_room_modified
    Room->>A: broadcast update

    Events->>Saver: save_if_dirty (periodic)
    Saver->>Room: get_snapshot()
    Room-->>Saver: bytes
    Saver->>Gateway: save_draft
    Gateway->>Redis: SET draft

    Note over A,MinIO: Выход и завершение
    A->>WS: disconnect
    Serve->>Events: publish_client_left
    B->>WS: disconnect
    Serve->>Events: publish_client_left

    Events->>Lifecycle: on_client_left
    Lifecycle->>Reg: get(location)
    Lifecycle->>Room: get_snapshot()
    Room-->>Lifecycle: bytes
    Lifecycle->>Gateway: commit_version
    Gateway->>MinIO: put snapshot, delta, state_vector, latest
    Gateway->>Redis: update metadata, delete draft
    Lifecycle->>Reg: remove(location)
```
