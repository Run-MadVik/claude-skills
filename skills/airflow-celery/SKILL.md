---
name: airflow-celery
description: Airflow 2.x/3.x DAG and CeleryExecutor footguns plus plain Celery task rules - parsing cost, idempotency, data intervals, sensors, XCom, acks_late and visibility_timeout, retries. Use when writing a DAG or Celery task, "migrate to Airflow 3", "task ran twice", "DAG not showing up".
paths: ["**/dags/**/*.py", "**/tasks.py", "**/celery.py", "**/airflow.cfg"]
metadata:
  source: https://airflow.apache.org/docs/apache-airflow/stable/installation/upgrading_to_airflow3.html
  also: https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html https://airflow.apache.org/docs/apache-airflow/stable/release_notes.html https://airflow.apache.org/docs/apache-airflow-providers-celery/stable/celery_executor.html https://docs.celeryq.dev/en/stable/userguide/tasks.html https://docs.celeryq.dev/en/stable/userguide/configuration.html
  verified: 2026-11-25
---

# Airflow + Celery

First check the Airflow major (`airflow version`, `pip show apache-airflow`). Write code that works on both 2.x and 3.x while migrating.
Migration checklist: [airflow3-migration.md](airflow3-migration.md). Celery details: [celery.md](celery.md).
Versions as of 2026-11: Airflow 3.4 (requires Python 3.11+), Celery 5.7.

## DAG files are parsed constantly
- The DAG processor re-parses every file every `[dag_processor] min_file_process_interval` (default 30s). Everything at module top level runs on **every parse**, on the scheduler side.
- No DB queries, HTTP calls, `Variable.get()`, heavy imports (pandas, torch, SDK clients) or file reads at top level. Move them into the task callable, or use Jinja (`{{ var.value.x }}`, `{{ conn.x }}`). Templates resolve only at run time.
- Import timeout is `[core] dagbag_import_timeout` (30s) and the processor timeout is `dag_file_processor_timeout` (50s). A slow file silently disappears from the UI and shows up as an import error.
- Dynamic DAGs (a loop creating DAGs) multiply parse cost. Generate from a static config file, and use `get_parsing_context()` to build only the DAG being run.
- Check parse cost with `python dags/my_dag.py` (no output means it loads). Time it in an environment that matches the scheduler.

## Idempotent tasks (retries will happen)
- A task can run more than once: retries, clears, backfills, and Celery redelivery (see below). Re-running it must give the same end state.
- Write with UPSERT/MERGE or overwrite a partition keyed by the data interval. A plain `INSERT` duplicates rows on re-run.
- Never use `now()`/`datetime.utcnow()` for what data to process. Use `data_interval_start`/`data_interval_end` from the context.
- Output a deterministic path per run (`.../ds={{ ds }}/`), not a timestamped one.
- Don't pass data through local files. The next task can run on another Celery worker.

## Scheduling semantics
- `start_date` must be a static, timezone-aware `pendulum.datetime(...)`. Never `datetime.now()` or `days_ago()`.
- `catchup`: the default is True on 2.x and **False on 3.x** (`catchup_by_default`). Set `catchup=` explicitly on every DAG so behavior doesn't flip during the upgrade.
- 2.x data-interval timetable: the run for interval [start, end) is created **after** `end`, and `logical_date` = `data_interval_start`. A daily DAG's run for Monday starts Tuesday 00:00.
- 3.x: a bare cron string in `schedule=` uses `CronTriggerTimetable` (`create_cron_data_intervals=False`). The run fires **at** the tick, and `data_interval_start == data_interval_end == logical_date` (zero width) unless you pass `interval=`. Code that reads `ds` as "yesterday's partition" shifts by one interval. See the migration checklist.
- 3.x: manual and asset-triggered runs have `logical_date=None`. Reading `logical_date`/`data_interval_*` from the context raises `KeyError`. Read `dag_run.logical_date` and handle `None`.
- Bound concurrency: `max_active_runs` (default 16 per DAG), `max_active_tasks` (16), `[core] parallelism` (32 per scheduler).

## Sensors and waiting
- `mode="poke"` (default) holds a worker slot, and a Celery concurrency slot, for the whole wait. Use `mode="reschedule"` for checks a minute or more apart.
- Better: `deferrable=True` operators/sensors hand the wait to the **triggerer** process, which must be running. `[operators] default_deferrable` sets the default.
- Sensor `timeout` counts from the first attempt, not per poke. Always set it. `soft_fail=True` marks the task SKIPPED instead of FAILED on timeout.

## XCom
- XCom is for small values (ids, paths, counts) stored in the metadata DB. For dataframes or files, write to object storage and pass the URI, or configure an object-storage XCom backend.
- `@task` return values and `do_xcom_push=True` (default) push `return_value`. Returning a large result by accident bloats the DB.
- 3.x: `xcom_pull()` without `task_ids` pulls only from the **current** task (2.x searched all tasks). Always pass `task_ids`.
- 3.x: XCom pickling is removed. Values must be serializable by Airflow's serializer (JSON, dataclasses, attrs).

## Retries vs idempotency
- Set `retries` + `retry_delay` (+ `retry_exponential_backoff`) in `default_args`. Retrying a non-idempotent task is worse than failing it.
- `execution_timeout` on every task. Without it a hung task holds its slot forever.
- Pools cap concurrent use of a shared resource (`pool="mysql_etl"`, `pool_slots`). `default_pool` has 128 slots. `priority_weight` orders queued tasks inside a pool.

## CeleryExecutor specifics
- Every worker needs the same DAG files, Python deps and Airflow config as the scheduler. A missing import on one worker fails tasks only there.
- Route with `queue="gpu"` on the operator and `airflow celery worker -q gpu`. The default queue is `[operators] default_queue`.
- `[celery] worker_concurrency` defaults to 16 task instances per worker. Size it to RAM, not CPU.
- Airflow sets `task_acks_late=True`. Redis/SQS **redeliver** an unacked task once `[celery_broker_transport_options] visibility_timeout` (Airflow default 86400s) passes, even if it is still running. Set it above your longest task. SQS caps it at 43200. Provider 3.18.0+ on Airflow 3.2.0+ discards such redeliveries. On older versions the original task can fail.
- 3.x: workers call the API server's Execution API (`[core] execution_api_server_url`, default derived from the API server base URL, falling back to `http://localhost:...`). Remote Celery workers need it pointed at a reachable API server.
