Contribute
=====

Code Style
-----

### General

Python code must be formated using [`black`](https://github.com/psf/black) with maximum line length of 120 characters
(`-l 120`). All Python files submitted for PR MUST be formatted with `black` formatter. It's STRONGLY RECOMMENDED to
configure your text editor/IDE of your choice to reformat the Python code when saving using `black`.

Type-safety is a priority. In particular:
* Function parameter must be annotated.
* Return type annotation doesn't need to be annotated if it can be inferred.
  * Exception to this is endpoint registration. It must have return type annotation.
* when transferring datas from one type to another, type the fields manually! Avoid doing
  `OtherModel(**SomeModel.model_dump())` or the similar, they're not type-safe!

Add proper empty lines for readability. Type-safety and readability is not mutually exclusive.

When writing new endpoints (writing code in `npps4/game`):
* Keep exception handling minimal, none is best.
  * Exception can come from anywhere and it's better to not handle extreme cases rather trying to catch-all.
* Raise `idol.error.by_code` for failed checks, as appropriate. This allows the client to handle it appropriately.
  * Yes, it's ok to duplicate checks across `npps4/game` and `npps4/system`. `npps4/game` checks serves a different
    purpose.
* Do not import `sqlalchemy` there. It's `npps4/system` responsibility to do actual queries.
  * However, flushing is still allowed in the endpoint since it doesn't import the SQLAlchemy.

When writing new interfacing functions (writing code in `npps4/system`):
* Treat this as potentially be used as API by user.
  * This means simpler parameter and return type is better.
  * Add necessary checks and throwing exception as well.
    * But avoid throwing `idol.error.by_code` in here.
  * Yes, it's ok to duplicate checks across `npps4/game` and `npps4/system`.
* Perform SQLAlchemy queries here.
* Avoid using `with_for_update` and its similar.
  * Most of the time client operates on its own user ID.
  * There's no way to "release" the `with_for_update` lock, potentially locking it for extended periods of time.
* Handling the SQLAlchemy exception is discouraged.
  * There are many factors where SQLAlchemy can throw exceptions.
  * Sometimes even if it's catched, it's unknown how to proceed.
  * It's ok to not handle them, preferred.
  * Do not rely on SQLAlchemy integrity error for checking certain things. Have code to check them than rely on it.

### Import Rules

> [!NOTE]
> This import rules does not apply to auto-generated alembic revisions!

1. The order of imports are: Python standard library (`typing` has specialized rules, see (7)), 3rd-party libraries,
current project relative import, and `typing` classes. Separated by empty lines.

2. For Python standard library and 3rd-party libraries, the only accepted notation is `import ...`.
`from ... import ...` is strongly prohibited even if this means increasing the column length significantly.

3. For current project relative import, if the Python file reside inside the project, then use `from ... import ...`
notation. If the Python file is outside the project, but still part of the project (e.g. Python scripts in
`external/`), then the standard `import ...` notation is used.

4. When using `from ... import ...` notation (only for current project relative import), it's not allowed to import
the individual variable, function, and/or classes. Always import the whole module directly.

5. On name conflicts with import, use `as` keyword to rename the import module or try to prevent name conflicts when
possible. An example for this situation can be seen in `npps4/game/lbonus.py`.

6. The order of each imports in their respective category are in lexicographic order. For `from ... import ...`
notation, it first ordered by the `from ...` then the `import ...`. See below for valid example.

7. `typing` module is specialized in this rule.
   * For type hint classes, import the needed classes or function directly using `from typing import ...` notation.
     As per (1), `typing` import goes last after everything else.
   * When using the introspection function such as `get_args`, the `typing` module is treated as Python standard
     library. Note that `overload` and `cast` are not introspection functions.

8. Functions parameters must be type-annotated properly. While it's currently not enforced at runtime, this may
change in the future. Function return value may be type-annotated if your IDE or text editor cannot infer the return
type.

9. Type-annotate variables when your IDE or text editor cannot infer them correctly. Example on this one is having
variable that may contain list of integers (`list[int]`) but initialized as empty list (`[]`) to be populated later.

#### Examples `import`

This is an example of well-formed imports.

```py
# Python standard library
import dataclasses
import json

# 3rd-party library
import pydantic
import sqlalchemy

# Current project relative import
from . import idol
from .config import config
from .system import background

# typing
from typing import Any, TypeVar, cast
```

Database Migration
-----

When changing the main database tables, run migration:

```
alembic revision --autogenerate -m "your message revision here"
```

If your changes alter the database fields/tables, please state them in the Pull Request and don't send the alembic
migration file. If by accident you sent the alembic migration file, then they'll be deleted or altered significantly
on next commit.

Typing-specific Code Style
-----

### Use 3.12-style for Generics

OK

```py
def foo[T](a: T):
    ...

class Foo[T]:
    val: T
```

Not OK

```py
from typing import Generics, TypeVar

T = TypeVar("T")

def foo(a: T):
    ...

class Foo(Generics[T]):
    val: T
```

### Maximize Use of collections.abc

This is true for `Iterable` and `Awaitable`. Since `collections.abc` is a standard library, then the standard `import`
ordering rules apply.

OK

```py
import collections.abc

from typing import Callable

async def foo(f: Callable[[collections.abc.Iterable[int]], collections.abc.Awaitable[int]]):
    await f(...)
```

Not OK

```py
from typing import Awaitable, Callable, Iterable

async def foo(f: Callable[[Iterable[int]], Awaitable[int]]):
    await f(...)
```
