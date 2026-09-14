# Multitenant Core Architecture

Этот документ описывает архитектуру kernel-шаблона после переноса на
DDD/hexagonal-паттерн (см. историю репозитория — старая плоская
FastAPI-монолитная реализация, `app/*`, полностью заменена структурой
`src/*`, описанной ниже). Если вы правите код в этом репозитории — читайте
этот файл целиком перед тем, как трогать что-либо в `src/`.

## Содержание

1. [Границы шаблона](#границы-шаблона)
2. [Слои и структура пакета](#слои-и-структура-пакета)
3. [Модельная система: что чем является и почему](#модельная-система-что-чем-является-и-почему)
4. [DI: dishka](#di-dishka)
5. [Доменная иерархия исключений и авто-маппинг на HTTP](#доменная-иерархия-исключений-и-авто-маппинг-на-http)
6. [Валидация vs проверка политик](#валидация-vs-проверка-политик)
7. [Структурированное логирование](#структурированное-логирование)
8. [Как добавить новый bounded context](#как-добавить-новый-bounded-context)
9. [Tenant Zero](#tenant-zero)
10. [Authentik Contract](#authentik-contract)
11. [RBAC-правила](#rbac-правила)
12. [OpenBao Contract](#openbao-contract)
13. [Добавление продуктовых модулей](#добавление-продуктовых-модулей)

---

## Границы шаблона

Шаблон содержит только платформенное ядро (kernel):

- реестр тенантов и bootstrap Tenant Zero (`tenancy`);
- пользователей/роли тенанта поверх Authentik (`team`);
- tenant-scoped секреты в OpenBao (`secrets`);
- идентификацию: JWT/JWKS-верификацию, ROPC-логин, refresh (`shared.auth`,
  `shared.authentik`);
- общую инфраструктуру: DI, БД, логирование, обработку ошибок, веб-каркас
  (`shared.db`, `shared.di`, `shared.logging`, `shared.web`, `shared_kernel`).

Продуктовые фичи (серверы, раннбуки, доставка, мониторинг, VPN, UI и т.п.)
сюда не входят — они должны собираться как tenant-scoped bounded contexts
поверх этого ядра, по образцу `team`/`secrets`/`tenancy` (см.
["Добавление продуктовых модулей"](#добавление-продуктовых-модулей) и
["Как добавить новый bounded context"](#как-добавить-новый-bounded-context)).

---

## Слои и структура пакета

Каждый bounded context — независимый top-level пакет под `src/`
(`tenancy/`, `team/`, `secrets/`, а также инфраструктурный `shared/` и
`shared_kernel/` с общими для всех контекстов типами). У каждого контекста
одна и та же внутренняя форма:

```
<context>/
  domain/
    <entity>.py            # доменная сущность: обычный класс, НЕ dataclass
    exceptions.py          # иерархия исключений контекста (см. ниже)
    policies.py             # бизнес-правила (инварианты), pure Python
    ports/
      <name>_repository.py  # class I<Name>RepositoryPort(Protocol): ...
      <name>_policies.py    # class I<Name>PoliciesPort(Protocol): ...
      # + порты для внешних систем (authentik.py, openbao.py, temporal.py...)
  application/
    <verb_noun>/             # одна папка на use case, напр. list_team_members/
      dto.py                 # frozen dataclass(slots=True): Input/OutputDTO
      use_case.py             # class <UseCase>UseCase: async def execute(...)
  infrastructure/
    provider.py               # dishka Provider этого контекста
    adapters/
      inbound/
        http/
          router.py             # APIRouter, агрегирующий роутеры use case'ов
          <verb_noun>/
            route.py               # ЕДИНСТВЕННЫЙ файл, импортирующий fastapi
            presenter.py            # OutputDTO -> WebOutputModel
            web_models.py           # pydantic-модели запроса/ответа
      outbound/
        <tech>/                   # postgres/, authentik/, openbao/, temporal/ —
                                    # конкретные реализации доменных портов
```

Слои читаются сверху вниз по зависимостям: `domain` не знает ничего о
`application` и `infrastructure`; `application` знает только `domain`
(через порты — `Protocol`, не конкретные классы); `infrastructure` знает и
то, и другое (адаптеры реализуют порты `domain`, роуты вызывают use case'ы
`application`). Ни один файл в `application/*/use_case.py` не импортирует
`fastapi`, `sqlalchemy`, `httpx` — только `domain`-порты и `dto.py`.

Пример из уже перенесённого `team` (эталон для всех новых контекстов):
`src/team/domain/team_member.py`, `src/team/domain/policies.py`,
`src/team/application/list_team_members/{dto.py,use_case.py}`,
`src/team/infrastructure/{provider.py,adapters/...}`.

---

## Модельная система: что чем является и почему

Это самая важная часть документа для тех, кто переносит логику из плоского
FastAPI-кода — здесь несколько РАЗНЫХ форм для разных задач, и важно не
путать их.

| Форма | Где живёт | Как объявлена | Зачем именно так |
|---|---|---|---|
| **Доменная сущность** | `domain/<entity>.py` | обычный класс (НЕ dataclass), приватные атрибуты `self._x`, `@property`-геттеры, `__init__(self, *, ...)` | Идентичность и инварианты — дело класса, а не структуры данных. `id`-property бросает доменное исключение, если `self._id is None` (сущность ещё не сохранена). `__eq__`/`__hash__` сравнивают только по `id`, не по всем полям — две сущности с одним id считаются одной и той же, даже если остальные поля разошлись (устаревшая копия). Пример: `team/domain/team_member.py`, `tenancy/domain/tenant.py`. |
| **Value object** | `shared_kernel/value_object.py` | (не frozen) `@dataclass` для identity-контекста (`TenantContext`); `StrEnum` для закрытых множеств (`TenantRole`, `PlatformRole`) с `classmethod all()`, возвращающим `list(cls)` в значимом порядке (низкий → высокий) | `TenantContext` — просто сумка claims из JWT, без своего поведения и жизненного цикла — не нужны приватные атрибуты и `__eq__` по id. Роли — закрытое множество с иерархией, `StrEnum` даёт и сравнение по значению, и порядок объявления как порядок значимости. |
| **DTO** | `application/<uc>/dto.py` | `@dataclass(frozen=True, slots=True)` | Данные, пересекающие границу use case — иммутабельны (вызывающий код не должен мутировать после создания) и не несут поведения. `slots=True` — экономия памяти и защита от опечаток в имени поля. Отдельные Input/Output DTO на каждый use case (не общая "модель контекста") — так сигнатура `execute()` документирует use case сама по себе. |
| **Порты, возвращающие сырые данные** | `domain/ports/<x>.py` | тоже `@dataclass(frozen=True, slots=True)` (когда порт возвращает структурированные данные, а не просто side-effect) | Тот же принцип, что и DTO — неизменяемый снимок данных на границе. |
| **ORM-модель** | `shared/db/base/models.py` (база) + `infrastructure/adapters/outbound/postgres/*.py` (по контексту) | SQLAlchemy 2.0 `DeclarativeBase` (`BaseDBModel`), `Mapped[...]`/`mapped_column`, метод `to_entity()` (в базовом классе — `NotImplementedError`, в каждой модели — свой) | ORM-модель отвечает за персистентность (маппинг на таблицу), а не за домен — поэтому у неё нет доменного поведения, только данные + `to_entity()`, строящий доменную сущность. Миксин `Timestamp` добавляет `created_at`/`updated_at`, когда они нужны. |
| **Web-модель** | `infrastructure/adapters/inbound/http/**/web_models.py` + база в `shared/web/web_models.py` | Pydantic `BaseModel` | Единственный слой, пересекающий границу FastAPI/Pydantic — и поэтому единственное место, где валидация типов/форм происходит автоматически (см. ["Валидация vs проверка политик"](#валидация-vs-проверка-политик)). Иерархия: `BaseWebModel` (`ConfigDict(arbitrary_types_allowed=True)`) → `BaseWebInputModel` (метод `as_dto()`, `NotImplemented` в базовом классе — переопределяется в каждой конкретной входной модели) / `BaseResponseDataModel` (метод `as_web_output()`, оборачивающий себя в `BaseWebOutputModel`). `BaseWebOutputModel[ResponseData]` — общий top-level конверт ответа: `success`, `data`, `error_code`, `error_message`. Для пагинированных списков — `PaginationData`/`PaginatedWebOutputModel[ItemModel]`. |
| **Настройки** | `shared/web/api_settings.py`, `shared/db/db_settings.py`, `shared/authentik/authentik_settings.py`, `shared/temporal/temporal_settings.py`, `secrets/.../openbao_settings.py` | `pydantic_settings.BaseSettings`, `SettingsConfigDict(env_prefix=..., extra='ignore')`, фабрика с `@lru_cache` (`get_xxx_settings()`) | Каждый класс настроек — свой префикс переменных окружения (`POSTGRES_`, `AUTHENTIK_`, `API_`, `TEMPORAL_`, `OPENBAO_`), чтобы контексты не конфликтовали по именам env-переменных. `@field_validator(..., mode='before')` — там, где нужно распарсить нестандартный формат (например, `ORIGINS` — строка через запятую). |

**Правило одной фразой**: изменяемая identity-сущность домена → обычный
класс со свойствами; неизменяемая структура данных, пересекающая границу
слоя → frozen dataclass со slots; всё, что пересекает границу
Pydantic/FastAPI → Pydantic `BaseModel`; всё, что пересекает границу
SQLAlchemy → `DeclarativeBase`-модель с `to_entity()`. Форма выбирается по
тому, ЧТО она делает, а не "выглядит похоже".

---

## DI: dishka

- Один `Provider`-подкласс на bounded context, в `infrastructure/provider.py`.
  `scope = Scope.REQUEST` — контекстные провайдеры пересоздаются на каждый
  запрос (время жизни DB-сессии).
- `provide(ConcreteAdapter, provides=IPortProtocol)` — связывает порт домена
  с его реализацией. `provide_all(UseCaseA, UseCaseB, ...)` — пакетная
  регистрация use case'ов (и отдельно презентеров) БЕЗ явного `provides=` —
  они регистрируются как есть, по своему собственному типу.
- `shared/db/provider.py::DbProvider` — пример разделения скоупов: движок и
  session factory — `Scope.APP` (строятся один раз на процесс, держат пул
  соединений), а сама `AsyncSession` — `@provide(scope=Scope.REQUEST)`
  (`async with session_factory() as session: yield session`). Копируйте это
  разделение буквально для любого ресурса с пулом — пул на всё приложение,
  сессия/использование — на запрос.
- `shared/temporal/provider.py::TemporalProvider` — аналогично `Scope.APP`
  для `temporalio.client.Client` (подключение недёшево, устанавливается
  один раз).
- `shared/di/providers.py::get_providers_list()` — **ЕДИНСТВЕННОЕ** место,
  где регистрируется список всех провайдеров (по одному инстансу на
  контекст + общие: `DbProvider`, `AuthentikProvider`, `AuthProvider`,
  `TemporalProvider`, `OpenBAOProvider`, `SecretProvider`, `TeamProvider`,
  `TenancyProvider`).

  **Типичная ошибка при добавлении контекста вручную**: написать весь
  контекст (`domain`/`application`/`infrastructure`), но забыть добавить его
  `Provider` в этот список. Результат — не ошибка импорта, а рантайм-ошибка
  ПРИ ПЕРВОМ ЗАПРОСЕ к роуту этого контекста: FastAPI поднимет исключение
  вида "no provider found for type X" из `dishka.integrations.fastapi`,
  потому что `FromDishka[SomeUseCase]` в `route.py` не может быть
  разрешён — контейнер просто не знает об этом провайдере. Это ровно тот
  класс бага, который БЫЛ в исходной (эталонной) реализации `tenancy` до
  переноса в этот шаблон — контекст был полностью написан, но не
  зарегистрирован здесь. Каждый раз, добавляя контекст (руками или через
  `generator/new_context.py`), финальным шагом всегда проверяйте этот файл.

- `shared/di/app_root_provider.py` — одна строка,
  `make_async_container(*get_providers_list())`.
- `shared/web/application.py::Application` — собирает `FastAPI(...)`, зовёт
  `setup_dishka(app=application, container=application_root_provider)`,
  добавляет middleware, `include_router(root_router)`,
  `setup_exception_handlers(application)`; `.run()` — `uvicorn.run(...)`.
  `shared/web/main.py` — точка входа процесса (`if __name__ == '__main__':`
  → настроить логирование → собрать settings → `Application(settings).run()`).

---

## Доменная иерархия исключений и авто-маппинг на HTTP

`shared_kernel/exceptions.py`:

```python
class DomainError(Exception):
    detail = 'Unknown error'
    ru_detail = 'Неизвестная ошибка'
    extra: dict | None = None
    def __init__(self, detail=None, ru_detail=None, **kwargs):
        self.detail = self.detail if not detail else detail
        self.ru_detail = self.ru_detail if not ru_detail else ru_detail
        self.extra = self.extra if not kwargs else kwargs
        super().__init__(self.detail)

class EntityNotFoundError(DomainError): ...
class EntityAlreadyExistError(DomainError): ...
class EntityValidationError(DomainError): ...
class PermissionDeniedError(DomainError): ...
```

Каждый контекст объявляет в своём `domain/exceptions.py` базовую ошибку
контекста (`class TenancyError(DomainError)`, `class TeamError(DomainError)`,
`class SecretsError(DomainError)`) и конкретные ошибки, наследующие
одновременно от одной из 4 базовых категорий выше И от базовой ошибки
контекста:

```python
class TeamAccessDeniedError(PermissionDeniedError, TeamError): ...
```

Это позволяет `shared/web/exception_handling/exception_map.py` смаппить
только 4 ОБЩИЕ категории на HTTP-статусы ОДИН РАЗ, централизованно
(`EntityNotFoundError → 404`, `EntityAlreadyExistError → 409`,
`EntityValidationError → 422`, `PermissionDeniedError → 403`) — и любой
наследник в любом контексте автоматически получает правильный статус БЕЗ
отдельной записи в мапе. Механизм — Starlette ищет обработчик по MRO
исключения, а не по точному классу, поэтому регистрации базовой категории
достаточно.

Единственный случай, когда запись в мапу добавить НУЖНО — исключение,
которое НЕ сводится ни к одной из 4 категорий (наследует только базовую
ошибку контекста). Пример из `tenancy`:

```python
class CannotDeletePlatformTenantError(TenancyError):  # не PermissionDeniedError!
    detail = 'Cannot delete the platform tenant'
    ru_detail = 'Нельзя удалить платформенный тенант'
```

— зарегистрирована явно в `LOGICAL_EXCEPTIONS_TO_STATUS_CODES` в
`exception_map.py`. Если добавляете новое исключение, ВСЕГДА проверяйте,
сводится ли оно к одной из 4 категорий (`shared_kernel.exceptions`) — если
да, MRO сделает всё сам; если нет — добавьте запись в
`LOGICAL_EXCEPTIONS_TO_STATUS_CODES`, иначе оно улетит в fallback-handler
как 500 с потерей смысла ошибки.

`shared/exceptions.py::InfrastructureError` — отдельная база для сбоев
инфраструктуры (БД, внешние сервисы: Authentik/OpenBao/Temporal недоступны)
со своей мапой (`INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES`). В отличие от
доменных ошибок (которые логируются как `info`, если статус < 500 — это
ожидаемая клиентская ошибка) инфраструктурные ВСЕГДА логируются как
`error` — это сбой зависимости, а не ожидаемое поведение клиента. См.
`shared/web/exception_handling/exception_handling.py::_make_domain_handler`
vs `_make_infrastructure_handler`.

`shared/web/exception_handling/exception_handling.py::setup_exception_handlers`
регистрирует по одному FastAPI `@app.exception_handler` на каждый класс из
обеих мап, плюс `RequestValidationError` (422) и catch-all `Exception` (500,
без утечки деталей клиенту — только `ru_detail`/generic-сообщение).

**Обязательно сохраняйте двуязычный паттерн `detail`/`ru_detail`** —
`detail` (английский) для логов/внутренней диагностики, `ru_detail`
(русский) возвращается клиенту. Это принятая в кодовой базе конвенция,
не "опция" — не убирайте русские сообщения ради унификации на английский.

---

## Валидация vs проверка политик

Граница валидации в системе РОВНО ОДНА — Pydantic на HTTP-границе
(`web_models.py`, `RequestValidationError` → 422 централизованно). Ничего
ниже этой границы повторно не валидирует типы/формы.

Всё, что происходит ниже — это **проверка инвариантов**, не валидация:
доменные политики (`domain/policies.py`) бросают доменные исключения, когда
нарушается бизнес-правило (например, "нельзя понизить последнего admin'а" —
`team/domain/policies.py::TeamPolicies.can_change_role`). Это НЕ проверка
формы входных данных — это проверка корректности БИЗНЕС-состояния, и она
происходит внутри use case'ов (`application/*/use_case.py`), не в роутах.

Формулировка для запоминания: **валидация = корректность формы/типов на
границе** (задача Pydantic); **проверка политик = корректность бизнес-правил
в домене** (задача application-кода). Не путайте их: Pydantic-модель в
`web_models.py` никогда не должна содержать проверки вида "существует ли
этот тенант" или "хватает ли роли" — это дело `domain/policies.py`,
вызываемого из `use_case.execute()`.

---

## Структурированное логирование

`shared/logging/logging_context.py` — два `contextvars.ContextVar`
(`trace_id`, `user_id`) с get/set-функциями. Это способ, которым
per-request correlation id попадает в КАЖДУЮ строку лога без протаскивания
через каждую сигнатуру функции — контекстная переменная видна из любого
места в рамках обработки этого запроса (и только этого запроса, благодаря
`contextvars`, изолированным per-task/per-request в asyncio).

`shared/logging/logging_settings.py::JsonFormatter` — форматтер,
превращающий каждую запись лога в одну JSON-строку: базовые поля
(`timestamp`, `level`, `logger`, `message`, `environment`, `filename`,
`lineno`, `funcName`) + корреляционные id из contextvars + фиксированный
allow-list `OPTIONAL_FIELDS` (`method`, `path`, `status`, `duration_ms`,
`client_ip`, `user_agent`, `referer`, `error_type`, `error_message`,
`error_traceback`, `payload`), забираемых из `extra`, если присутствуют.
`get_logging_config()` возвращает `dictConfig`-совместимый словарь (level —
из `api_settings.debug`, `uvicorn.access` заглушен — его дублирует
`RequestContextMiddleware` ниже, уже в структурированном виде).

`shared/web/middlewares/request_context_middleware.py::RequestContextMiddleware` —
на каждый запрос генерирует `trace_id` (`uuid.uuid4().hex`), кладёт в
contextvar, логирует `request_summary_input`/`request_summary_output`
(метод/путь/статус/длительность/IP клиента/User-Agent/Referer/JSON payload)
через `logger.info(event_name, extra={...})`. Чувствительные поля из
фиксированного набора `_SENSITIVE_FIELDS` (`password`, `token`,
`authorization`, `secret`, `refresh_token`) рекурсивно маскируются в любом
логируемом JSON-payload'е. `trace_id` возвращается клиенту заголовком
ответа (`x-request-id` по умолчанию) — для сквозной трассировки между
клиентом и сервером.

Интеграция с Sentry (или аналогом) — естественная точка расширения именно
здесь (прикрепить `trace_id` к scope перед обработкой запроса), но в этом
шаблоне такой зависимости нет — не добавляйте её без необходимости.

**Конвенция вызова логов везде**: `logger.info('snake_case_event_name',
extra={...})` / `logger.error(...)` / `logger.warning(...)` — НИКОГДА не
f-string'уйте имя события (оно должно быть стабильным идентификатором для
агрегации/алертинга), переменные данные — только в `extra`.

---

## Как добавить новый bounded context

### Вручную

1. Создайте `src/<context>/domain/{__init__.py,exceptions.py,policies.py,ports/__init__.py}`.
   `exceptions.py` — базовая ошибка контекста (`class <Context>Error(DomainError)`)
   + конкретные ошибки (наследники базовых категорий из `shared_kernel.exceptions`,
   см. ["Доменная иерархия исключений"](#доменная-иерархия-исключений-и-авто-маппинг-на-http)).
2. Для каждого use case: `src/<context>/application/<verb_noun>/{dto.py,use_case.py}`.
   `dto.py` — `Input`/`OutputDTO` (frozen dataclass, slots). `use_case.py` —
   класс с `__init__(self, *ports)` и `async def execute(self, input_dto) -> OutputDTO`,
   первой строкой — вызов нужного метода `domain/policies.py`.
3. `src/<context>/domain/ports/<name>_repository.py` /
   `<name>_policies.py` — `Protocol`-интерфейсы, которые нужны use case'ам.
4. Реализуйте порты: `src/<context>/infrastructure/adapters/outbound/<tech>/...`.
5. Для HTTP: `src/<context>/infrastructure/adapters/inbound/http/<verb_noun>/{route.py,presenter.py,web_models.py}`
   по образцу `team/infrastructure/adapters/inbound/http/list_team_members/*`
   (см. форму хендлера в начале README/этого документа — `route.py`
   ЕДИНСТВЕННЫЙ файл на use case, импортирующий `fastapi`).
6. Агрегирующий `src/<context>/infrastructure/adapters/inbound/http/router.py`,
   включающий роутеры всех use case'ов контекста.
7. `src/<context>/infrastructure/provider.py` — `Provider` со всеми
   `provide`/`provide_all` для портов, use case'ов, презентеров.
8. **Зарегистрируйте `<Context>Provider()` в `src/shared/di/providers.py::get_providers_list()`** —
   см. предупреждение в разделе про DI выше.
9. Подключите `router` контекста в `src/shared/web/routes/router.py`
   (`v1_router.include_router(...)`).

### Через генератор

```bash
python generator/new_context.py billing
python generator/new_context.py billing --use-case create_invoice
```

Первая форма создаёт пустой скелет контекста (шаги 1, 7 выше — базовая
ошибка и пустой `Provider` уже с правильными импортами). Вторая
дополнительно создаёт один полный вертикальный срез (шаги 2 и 5) —
TODO-размеченный, но синтаксически корректный код, готовый к заполнению.
Генератор НЕ создаёт агрегирующий `router.py` контекста (шаг 6) и не
регистрирует провайдер (шаг 8) — это осознанно оставлено вам, шаги
печатаются в конце его вывода. Генератор — чистый stdlib-скрипт
(`generator/new_context.py`), не требует установленных зависимостей
проекта для запуска.

---

## Tenant Zero

`platform` — первый тенант, создаётся при старте приложения (см.
`shared/web/application.py::_lifespan` → `shared/web/bootstrap.py::provision_tenant_zero`).
Используется ТОТ ЖЕ `ProvisionTenantUseCase`, что и для обычных тенантов —
единственное отличие в том, КТО его вызывает: на старте это делает
синтетический системный `TenantContext(sub='system', org_slug='platform',
roles=['platform:admin'])`, а `POST /api/v1/platform/tenants/` — реальный
platform:admin с валидным JWT. Провижининг идемпотентен: `TenantAlreadyExistsError`
на повторном старте — успешный терминальный случай, не повод для ретраев.
Ретраит с экспоненциальной паузой (до 60с) — на старте docker-compose
Authentik/OpenBao/PostgreSQL могут быть ещё не готовы.

Роли Tenant Zero:

- `platform:admin` — полное администрирование платформы и доступ к любому тенанту.
- `platform:staff` — read-level администрирование платформы + явные grant'ы.

## Authentik Contract

Имена групп Authentik — источник авторизации:

```text
platform:admin
platform:staff
acme:admin
acme:operator
acme:viewer
grant:acme:operator
```

OAuth2-провайдер Authentik получает три кастомных scope-маппинга:

- `org` — первый не-grant префикс группы, например `acme`;
- `roles` — все прямые ролевые группы, например `["acme:admin"]`;
- `grants` — grant-группы без префикса `grant:`, например `["acme:operator"]`.

Backend не ходит в Authentik на каждый запрос — он верифицирует JWT через
Authentik JWKS (`shared.auth.client.AuthClient.get_public_key`) и строит
`TenantContext` (`shared.auth.http.dependencies.RequestAuthenticator`).

## RBAC-правила

Роли тенанта упорядочены:

```text
viewer < operator < admin
```

Доступ разрешён, если верно одно из:

- вызывающий — `platform:admin`;
- вызывающий принадлежит тому же тенанту и имеет достаточную прямую роль;
- вызывающий из `platform` и имеет достаточный cross-tenant grant.

Реализовано в `shared_kernel/policies.py` (`PlatformRolePolicy`,
`TenantRolePolicy`) — используется как база для `domain/policies.py`
каждого контекста (`TeamPolicies`, `TenancyPolicies`, `SecretsPolicies`).
Не пишите этот разбор `ctx.roles`/`ctx.grants` заново в новом контексте —
наследуйтесь от `TenantRolePolicy`/`PlatformRolePolicy`.

## OpenBao Contract

OpenBao использует KV v2 на mount `secret`. Каждый путь секрета
tenant-prefixed:

```text
secret/data/{slug}/...
secret/metadata/{slug}/...
```

`tenancy`-провижининг создаёт политику `{slug}-rw`, ограниченную этими
путями (`tenancy/infrastructure/adapters/outbound/openbao/openbao_tenancy_adapter.py`).
Прикладной код ДОЛЖЕН вызывать `secrets.domain.secret_path.scoped_secret_path(org_slug, path)`
перед любой операцией с секретом (это и делают все 4 use case'а `secrets`),
чтобы входной путь из запроса не мог "убежать" за пределы неймспейса
тенанта (защита от path traversal — `..` вычищается там же).

## Добавление продуктовых модулей

Новые модули должны следовать этой форме (тот же контракт, что описан в
["Как добавить bounded context"](#как-добавить-новый-bounded-context) —
здесь просто иллюстрация итогового роута):

```python
router = APIRouter(prefix='/{slug}/things')

@router.post('/')
@inject
async def create_thing(
    slug: str,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[CreateThingUseCase],
) -> BaseWebOutputModel[ThingWebOutputModel]:
    ...
```

Строки БД, принадлежащие тенанту, должны хранить `tenant_id`/`org_slug` и
никогда не полагаться только на URL slug для персистентности (slug приходит
из пути запроса — доверять ему при построении SQL-запроса без явной
привязки к домену нельзя). Ссылки на OpenBao должны храниться как
относительные пути, не полные `secret/data/...` — абсолютный путь
конструирует `scoped_secret_path` в момент обращения, не раньше.
