#!/usr/bin/env python3
"""
Scaffolds a new DDD/hexagonal bounded context under `src/<context_name>/`.

Stdlib-only (no third-party deps) — this script itself is not part of the
running application, so it doesn't need `dishka`/`fastapi`/etc. installed to
work; it only ever *writes* code that uses them.

Usage:
    python generator/new_context.py billing
    python generator/new_context.py billing --use-case create_invoice

The first form scaffolds an empty bounded context: domain layer (exceptions
base class, empty policies.py, empty ports package), an empty application
package, and an infrastructure layer with an empty dishka Provider and the
inbound/outbound adapter package skeleton.

The second form additionally scaffolds one full vertical slice for the use
case `create_invoice`: application/create_invoice/{dto.py,use_case.py} and
infrastructure/adapters/inbound/http/create_invoice/{route.py,presenter.py,
web_models.py} — working, minimal, TODO-marked placeholder code that
compiles and follows the conventions documented in docs/ARCHITECTURE.md.

After running this script:
    1. Fill in the TODOs it left behind.
    2. Register the new context's Provider in src/shared/di/providers.py
       (get_providers_list()) — forgetting this is the most common mistake
       when adding a context by hand, see docs/ARCHITECTURE.md.
    3. If the use case has an HTTP route, wire its router into
       src/<context_name>/infrastructure/adapters/inbound/http/router.py
       (create that file — the generator does not assume one route == one
       whole context, so it doesn't scaffold the aggregating router) and
       include that router from src/shared/web/routes/router.py.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / 'src'


def to_pascal_case(name: str) -> str:
    """`create_invoice` / `create-invoice` -> `CreateInvoice`."""
    parts = re.split(r'[_\-]+', name.strip())
    return ''.join(part[:1].upper() + part[1:] for part in parts if part)


def validate_identifier(name: str, *, label: str) -> str:
    """Ensures `name` is a valid, lowercase snake_case Python identifier segment."""
    if not re.fullmatch(r'_*[a-z][a-z0-9_]*', name):
        raise SystemExit(
            f'{label} {name!r} must be a lowercase snake_case identifier '
            f'(letters, digits, underscores; must start with a letter, '
            f'optionally preceded by underscores).'
        )
    return name


def write_file(path: Path, content: str, *, force: bool) -> None:
    if path.exists() and not force:
        print(f'  skip (exists): {path.relative_to(REPO_ROOT)}')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')
    print(f'  wrote: {path.relative_to(REPO_ROOT)}')


# ---------------------------------------------------------------------------
# Empty bounded context skeleton
# ---------------------------------------------------------------------------


def scaffold_context(context_name: str, *, force: bool) -> Path:
    context_class = to_pascal_case(context_name)
    context_root = SRC_ROOT / context_name

    files: dict[Path, str] = {
        context_root / '__init__.py': '',
        context_root / 'domain' / '__init__.py': '',
        context_root / 'domain' / 'exceptions.py': f'''from src.shared_kernel.exceptions import DomainError


class {context_class}Error(DomainError):
    """Базовая ошибка домена `{context_name}`."""

    detail = '{context_class} error'
    ru_detail = 'Ошибка в разделе {context_name}'


# TODO: добавить конкретные исключения, наследующие одновременно от
# {context_class}Error И от одной из базовых категорий в
# src.shared_kernel.exceptions (EntityNotFoundError, EntityAlreadyExistError,
# EntityValidationError, PermissionDeniedError) — тогда HTTP-статус
# проставится автоматически, см. docs/ARCHITECTURE.md.
#
# Пример:
#
# from src.shared_kernel.exceptions import EntityNotFoundError
#
# class SomethingNotFoundError(EntityNotFoundError, {context_class}Error):
#     detail = 'Something not found'
#     ru_detail = 'Запись не найдена'
''',
        context_root / 'domain' / 'policies.py': f'''"""
Бизнес-правила (инварианты) домена `{context_name}`.

Это НЕ валидация форм/типов (та живёт на границе HTTP, в web_models.py —
см. docs/ARCHITECTURE.md, раздел "Валидация vs проверка политик"). Здесь —
проверки вида "может ли этот актор сделать это действие" и "не нарушит ли
эта операция инвариант домена". Методы возвращают None при успехе или сами
бросают исключение из exceptions.py — вызывающий use case не принимает
решений, только зовёт нужный метод.

TODO: добавить класс политик, например:

from src.shared_kernel.value_object import TenantContext


class {context_class}Policies:
    def can_view(self, tenant_context: TenantContext, org_slug: str) -> None:
        ...

    def can_manage(self, tenant_context: TenantContext, org_slug: str) -> None:
        ...
"""
''',
        context_root / 'domain' / 'ports' / '__init__.py': '',
        context_root / 'application' / '__init__.py': '',
        context_root / 'infrastructure' / '__init__.py': '',
        context_root / 'infrastructure' / 'provider.py': f'''from dishka import Provider, Scope


class {context_class}Provider(Provider):
    """
    DI-провайдер контекста `{context_name}`.

    TODO:
      - зарегистрировать порты через `provide(Adapter, provides=IPort)`
      - зарегистрировать use case'ы через `provide_all(...)`
      - зарегистрировать презентеры через `provide_all(...)`
      - добавить `{context_class}Provider()` в
        `src/shared/di/providers.py::get_providers_list()` — БЕЗ этого шага
        use case'ы этого контекста не попадут в DI-контейнер и любой роут,
        объявляющий `FromDishka[...]` на них, упадёт рантайм-ошибкой
        (см. docs/ARCHITECTURE.md, "Типичная ошибка при добавлении контекста").
    """

    scope = Scope.REQUEST
''',
        context_root / 'infrastructure' / 'adapters' / '__init__.py': '',
        context_root / 'infrastructure' / 'adapters' / 'inbound' / '__init__.py': '',
        context_root / 'infrastructure' / 'adapters' / 'inbound' / 'http' / '__init__.py': '',
        context_root / 'infrastructure' / 'adapters' / 'outbound' / '__init__.py': '',
    }

    print(f'Scaffolding bounded context {context_name!r} ({context_class}):')
    for path, content in files.items():
        write_file(path, content, force=force)

    return context_root


# ---------------------------------------------------------------------------
# One full vertical slice for a single use case
# ---------------------------------------------------------------------------


def scaffold_use_case(context_name: str, verb_noun: str, *, force: bool) -> None:
    context_root = SRC_ROOT / context_name
    use_case_class = to_pascal_case(verb_noun)

    dto_module = f'src.{context_name}.application.{verb_noun}.dto'
    use_case_module = f'src.{context_name}.application.{verb_noun}.use_case'
    http_dir_module = f'src.{context_name}.infrastructure.adapters.inbound.http.{verb_noun}'

    application_dir = context_root / 'application' / verb_noun
    http_dir = context_root / 'infrastructure' / 'adapters' / 'inbound' / 'http' / verb_noun

    files: dict[Path, str] = {
        application_dir / '__init__.py': '',
        application_dir / 'dto.py': f'''from dataclasses import dataclass

from src.shared_kernel.value_object import TenantContext


@dataclass(frozen=True, slots=True)
class {use_case_class}InputDTO:
    org_slug: str
    tenant_context: TenantContext
    # TODO: добавить поля, специфичные для этого use case


@dataclass(frozen=True, slots=True)
class {use_case_class}OutputDTO:
    pass  # TODO: добавить поля результата
''',
        application_dir / 'use_case.py': f'''from {dto_module} import (
    {use_case_class}InputDTO,
    {use_case_class}OutputDTO,
)


class {use_case_class}UseCase:
    """TODO: описать бизнес-назначение use case."""

    def __init__(self) -> None:
        # TODO: принять порты (репозиторий, политики и т.п.) через конструктор —
        # они приходят из infrastructure.provider, use case ничего не создаёт сам.
        pass

    async def execute(self, input_dto: {use_case_class}InputDTO) -> {use_case_class}OutputDTO:
        # TODO:
        #   1) вызвать проверку политики (domain/policies.py) — первой строкой
        #   2) выполнить операцию через порт(ы)
        #   3) вернуть {use_case_class}OutputDTO
        raise NotImplementedError
''',
        http_dir / '__init__.py': '',
        http_dir
        / 'web_models.py': f'''from src.shared.web.web_models import BaseResponseDataModel, BaseWebInputModel
from src.shared_kernel.value_object import TenantContext
from {dto_module} import {use_case_class}InputDTO


class {use_case_class}WebInputModel(BaseWebInputModel):
    # TODO: добавить поля запроса (провалидированные Pydantic — это единственная
    # граница валидации, см. docs/ARCHITECTURE.md)

    def as_dto(self, org_slug: str, tenant_context: TenantContext) -> {use_case_class}InputDTO:
        return {use_case_class}InputDTO(org_slug=org_slug, tenant_context=tenant_context)


class {use_case_class}WebOutputModel(BaseResponseDataModel):
    pass  # TODO: добавить поля ответа
''',
        http_dir
        / 'presenter.py': f'''from {dto_module} import {use_case_class}OutputDTO
from {http_dir_module}.web_models import (
    {use_case_class}WebOutputModel,
)


class {use_case_class}Presenter:
    def present(self, output_dto: {use_case_class}OutputDTO) -> {use_case_class}WebOutputModel:
        # TODO: замаппить поля output_dto -> {use_case_class}WebOutputModel
        return {use_case_class}WebOutputModel()
''',
        http_dir
        / 'route.py': f'''from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.web.web_models import BaseWebOutputModel
from src.shared_kernel.value_object import TenantContext
from {use_case_module} import {use_case_class}UseCase
from {http_dir_module}.presenter import (
    {use_case_class}Presenter,
)
from {http_dir_module}.web_models import (
    {use_case_class}WebInputModel,
    {use_case_class}WebOutputModel,
)

router = APIRouter()


@router.post('/')  # TODO: подобрать HTTP-метод и путь, соответствующие действию
@inject
async def {verb_noun}(
    slug: str,
    web_input: {use_case_class}WebInputModel,
    tenant_context: Annotated[TenantContext, Depends(authenticate_request)],
    use_case: FromDishka[{use_case_class}UseCase],
    presenter: FromDishka[{use_case_class}Presenter],
) -> BaseWebOutputModel[{use_case_class}WebOutputModel]:
    """TODO: описать, что делает этот endpoint."""
    dto = web_input.as_dto(org_slug=slug, tenant_context=tenant_context)
    uc_output = await use_case.execute(dto)
    result = presenter.present(uc_output)
    return result.as_web_output()
''',
    }

    print(f'Scaffolding use case {verb_noun!r} ({use_case_class}UseCase) in {context_name!r}:')
    for path, content in files.items():
        write_file(path, content, force=force)


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Scaffold a new DDD/hexagonal bounded context (and optionally one use case).',
    )
    parser.add_argument(
        'context_name',
        help='Bounded context name, lowercase snake_case (e.g. billing, audit_log).',
    )
    parser.add_argument(
        '--use-case',
        metavar='VERB_NOUN',
        default=None,
        help='Also scaffold one full vertical slice for this use case, '
        'lowercase snake_case (e.g. create_invoice).',
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Overwrite files that already exist (default: skip them).',
    )
    args = parser.parse_args()

    context_name = validate_identifier(args.context_name, label='context_name')

    if not SRC_ROOT.exists():
        raise SystemExit(f'Expected src/ at {SRC_ROOT} — run this from the repo root.')

    scaffold_context(context_name, force=args.force)

    if args.use_case:
        verb_noun = validate_identifier(args.use_case, label='--use-case')
        scaffold_use_case(context_name, verb_noun, force=args.force)

    print()
    print('Done. Next steps:')
    print(
        f'  1. Fill in the TODOs under src/{context_name}/'
        + (f' and src/{context_name}/application/{args.use_case}/' if args.use_case else '')
    )
    print(
        f'  2. Register {to_pascal_case(context_name)}Provider() in '
        'src/shared/di/providers.py (get_providers_list())'
    )
    print(
        f'  3. Create src/{context_name}/infrastructure/adapters/inbound/http/router.py '
        'aggregating the context\'s use-case routers, and include it from '
        'src/shared/web/routes/router.py'
    )


if __name__ == '__main__':
    main()
