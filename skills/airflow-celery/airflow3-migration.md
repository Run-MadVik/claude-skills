# Airflow 2 to 3 migration checklist

Sources: https://airflow.apache.org/docs/apache-airflow/stable/installation/upgrading_to_airflow3.html and the 3.0.0 section of https://airflow.apache.org/docs/apache-airflow/stable/release_notes.html (fetched 2026-11-25).

## Before the upgrade (still on 2.x)
1. Get to Airflow **2.7+** (preferably the latest 2.x, 2.11). 3.0 supports Python 3.9-3.12. 3.4 requires Python 3.11+, so check the target release's supported list.
2. Lint DAGs with ruff **0.13.1+**:
   - `ruff check dags/ --select AIR301 --show-fixes` (AIR301/AIR302 = breaking. AIR311/AIR312 = recommended).
   - `ruff check dags/ --select AIR301 --fix`, then `--fix --unsafe-fixes`, and review the diff.
3. Run `airflow config update` to see config changes, then `airflow config update --fix`.
4. **Decide on cron semantics now.** 3.x defaults to `create_cron_data_intervals=False`, so bare cron strings switch to `CronTriggerTimetable` (zero-width interval, run fires at the tick). If DAGs rely on `data_interval_*`, `ds`, `ts` meaning "the previous period", set `[scheduler] create_cron_data_intervals = True` **before** the first 3.x run. Flipping it after 3.x runs exist skips one scheduled run per affected DAG. The alternative is an explicit timetable instance (unaffected).
5. Set `catchup=` explicitly on every DAG. The default flips from True to False.
6. Install `apache-airflow-providers-standard` (it works on 2.x too) and move the imports.
7. Run `airflow db migrate` (same command as 2.7+).

## Code changes
| Airflow 2 | Airflow 3 |
|---|---|
| `schedule_interval=`, `timetable=` | `schedule=` only (both removed) |
| default schedule `@once` | default `schedule=None`. Set it explicitly |
| `from airflow import DAG`, `airflow.decorators.task`, `airflow.models.dag.DAG` | `from airflow.sdk import DAG, dag, task, task_group, Variable, Connection, Param, get_current_context, get_parsing_context` |
| `airflow.datasets.Dataset` / `DatasetAlias` / `DatasetAll` / `DatasetAny` | `airflow.sdk.Asset` / `AssetAlias` / `AssetAll` / `AssetAny` |
| `airflow.operators.python.PythonOperator`, `BashOperator`, `ExternalTaskSensor`, `FileSensor`, `ShortCircuitOperator` | `airflow.providers.standard.operators.python.PythonOperator` (etc., in `providers.standard`) |
| `SimpleHttpOperator` | `HttpOperator` in `apache-airflow-providers-http` |
| `airflow.io.*` (`ObjectStoragePath`) | `airflow.sdk` / `airflow.sdk.io.*` |
| context `execution_date`, `next_ds`, `prev_ds`, `tomorrow_ds`, `yesterday_ds`, `prev_execution_date`, `next_execution_date`, `*_nodash` variants, `conf`, `dag_run.external_trigger` | removed. Use `dag_run.logical_date`, `data_interval_start`/`end` |
| SubDAGs / `SubDagOperator` | TaskGroups, Assets |
| SLAs / `sla_miss_callback` | removed. Deadline Alerts in later 3.x |
| DAG and XCom pickling | removed. JSON serialization, or a custom XCom backend |
| `xcom_pull()` with no `task_ids` searched all tasks | pulls only the current task. Pass `task_ids` |
| Trigger with a future `logical_date` | not allowed. Use `logical_date=None` |
| REST API `/api/v1` | `/api/v2` (FastAPI). `execution_date` param becomes `logical_date`. 422 instead of 400 on validation errors. POST dagRuns without `logical_date` now creates `logical_date=None` |

Legacy import paths still work in 3.0/3.1 with deprecation warnings and will be removed. Fix them now.

## Task code can't touch the metadata DB
- Tasks run through the **Task SDK** and talk to the API server's Execution API. `from airflow.settings import Session`, `@provide_session`, and querying `DagRun`/`TaskInstance` models inside a task no longer work.
- Replace them with the Airflow Python client (REST API v2, recommended), the context (`dag_run`, `ti`), or `Variable`/`Connection` from `airflow.sdk`. A DB hook pointed at the metadata DB works, but the docs don't recommend it.
- Custom operators/hooks that read ORM models must be rewritten the same way.

## Deployment changes
- The webserver is now the **API server**: `airflow api-server`. Helm: rename `webserver` options to `apiServer`.
- The **DAG processor is a separate process** you must start (`airflow dag-processor`), even locally.
- The triggerer still runs separately (needed for deferrable tasks). DAG bundles are not initialized in the triggerer, so trigger code can't come from a DAG bundle.
- CLI split: `airflow` (local admin) and `airflowctl` (remote, API-based).
- SequentialExecutor is removed. Use LocalExecutor (works with SQLite for dev).
- Celery workers need `[core] execution_api_server_url` to reach the API server when they don't run on the same host.

## DAG versioning (3.0+)
- Structural DAG changes (tasks renamed or removed, dependencies changed) are stored as DAG versions. The Grid and Graph views show each run with the version it ran with.
- Values that change at parse time (`datetime.now()`/`pendulum.now()` as `start_date`, random values in task args or ids) cause **DAG version inflation**: a new version on every parse, a bloated metadata DB, and a misleading history. Keep DAG constructor arguments deterministic.

## Verify after the upgrade
- `airflow dags list-import-errors` is empty.
- One run per critical DAG shows the expected `data_interval_start/end` (compare against a 2.x run of the same DAG).
- Manual triggers don't crash on `logical_date=None`.
