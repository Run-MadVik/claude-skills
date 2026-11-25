# Django reference: DRF, testing, verification

## DRF permissions
- Object permissions (`has_object_permission`) run only when `get_object()` runs: retrieve/update/destroy. They never run on **list** or **create**.
  - For list views, filter in `get_queryset()` (e.g. `.filter(owner=self.request.user)`).
  - For create, check in `perform_create()` or the serializer.
- `has_object_permission` runs only after `has_permission` passes. If you override `get_object()` or write an `APIView`, call `self.check_object_permissions(request, obj)` yourself.
- Composition: `&`, `|`, `~` on `BasePermission` subclasses. Precedence is `~` then `&` then `|`.
- Precedence of the three restriction layers: `get_queryset()` (visibility), `permission_classes` (access), serializer (field-level). Put an IDOR fix in `get_queryset()`, not only in a permission class.

## DRF views and querysets
- In overridden view methods, use `self.get_queryset()`, never `self.queryset`. The class attribute is evaluated once and its results are cached across requests.
- Pagination: `DEFAULT_PAGINATION_CLASS` and `PAGE_SIZE` both default to `None`, so list endpoints return every row. Set both. Pagination runs automatically only in generic views and viewsets. A plain `APIView` must call the paginator itself.
- Inject server-side values with `serializer.save(owner=request.user)` in `perform_create`/`perform_update`. The kwargs land in `validated_data`.

## DRF serializers
- On `partial=True` (PATCH), `validate(attrs)` only receives the sent fields. Read the missing ones from `self.instance`.
- Don't use `fields = "__all__"`. New model columns (tokens, flags) start leaking automatically. List the fields explicitly.
- `read_only_fields` and `extra_kwargs` are **ignored** for fields declared explicitly on the serializer. Set `read_only=True` on the declared field instead.
- A read-only field that is part of a `unique_together` needs to be declared explicitly with `read_only=True` and a `default=` (e.g. `CurrentUserDefault()`). Otherwise the unique validator can't run.
- Unique-together validation forces every field in it to be required. For an optional member, drop the auto validator (`Meta.validators = []`) and validate by hand.
- Writable nested serializers: the default `ModelSerializer.create()`/`update()` don't support them. Write both explicitly.
- `is_valid(raise_exception=True)` lets the default exception handler return a 400. Without it, check `.errors` yourself.

## Testing (pytest-django + factory_boy)
- DB access fails unless the test has `@pytest.mark.django_db`, or uses a fixture that implies it (`db`, `transactional_db`, `admin_client`, `admin_user`).
- `django_db` (default `transaction=False`) works like `TestCase`: each test is wrapped in a transaction that is rolled back. Consequences:
  - `on_commit` callbacks **never run**. Use `django_capture_on_commit_callbacks(execute=True)`, not `transaction=True`.
  - `select_for_update()` outside `atomic()` silently **passes**. Test locking with `@pytest.mark.django_db(transaction=True)`.
  - `transaction=True` truncates tables after each test. That is slow, so reserve it for lock, on_commit-ordering and multi-connection tests.
- Assert query counts on every list endpoint to catch N+1: `with django_assert_num_queries(3):` (exact) or `django_assert_max_num_queries(n)`. Create 2+ related rows first, or an N+1 looks like 1+1.
- `--reuse-db` doesn't pick up schema changes. After a migration change, run with `--reuse-db --create-db`. `--no-migrations` builds the schema from models and skips your migrations, so it can't catch a broken migration. Keep one CI job that runs with migrations.
- Use the `settings` fixture to override settings (auto-reverted). Never assign to `django.conf.settings` directly. `mailoutbox` captures email.
- `ALLOWED_HOSTS` is checked in tests too.
- Run the test DB on MySQL, not SQLite. The case-insensitive collation, PK-less `bulk_create`, non-transactional DDL and locking all behave differently on SQLite.
- factory_boy traps:
  - `SubFactory` follows the parent's strategy: `build()` builds the children, `create()` saves them.
  - `django_get_or_create = ("username",)` fetches an existing row and **ignores** the other kwargs you passed, without updating anything.
  - `factory.Sequence` counters are never reset between tests. Don't assert on literal sequence values.
  - Use `LazyAttribute(lambda o: ...)` for values derived from other fields. Use `LazyFunction(list)` for mutable defaults, since a literal `[]` is shared across instances.
  - A `post_generation` hook that returns a value makes `DjangoModelFactory` call `save()` a second time, which is deprecated and warns. Set `skip_postgeneration_save = True` in `Meta` and call `save()` in the hook if it really mutates the instance.
- Fast hashing for tests: `PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]`. Use it in test settings only.

## Verification commands
```bash
python manage.py check --deploy --fail-level WARNING   # with production settings module
python manage.py makemigrations --check                # non-zero if models changed without migration (implies --dry-run)
python manage.py migrate --check                       # non-zero if unapplied migrations
python manage.py migrate --plan                        # what would run, in order
python manage.py sqlmigrate app 00NN                   # read the DDL before a big-table ALTER on MySQL
python manage.py showmigrations --plan
python manage.py optimizemigration app 00NN --check    # non-zero if the migration can be optimized
pytest --create-db                                     # full run, fresh DB built from real migrations
```
