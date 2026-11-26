"""Un Postgres de usar y tirar para los tests del esquema, como en el proyecto de luz.

- `postgres_url` (sesión): levanta un contenedor de Postgres 18, aplica
  `migrations/*.sql` con el `psql` del contenedor y lo borra al terminar. Los datos
  van en memoria (`tmpfs`).
- `db` (función): una conexión dentro de una transacción que se deshace al acabar
  cada test.

Solo lo usan los tests del esquema. Los de la caché y las descargas no necesitan
Docker ni red: todo lo de fuera va con dobles.
"""

import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).parent.parent
MIGRATIONS = sorted((ROOT / "migrations").glob("*.sql"))
IMAGE = "postgres:18"


def docker(*args: str, stdin: bytes | None = None) -> str:
    r = subprocess.run(["docker", *args], input=stdin, capture_output=True)
    if r.returncode != 0:
        error = r.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"docker {args[0]}: {error}")
    return r.stdout.decode().strip()


def wait_for(url: str, seconds: float = 60) -> None:
    limit = time.monotonic() + seconds
    while True:
        try:
            psycopg.connect(url, connect_timeout=2).close()
            return
        except psycopg.OperationalError:
            if time.monotonic() > limit:
                raise
            time.sleep(0.2)


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    try:
        docker("version")
    except (FileNotFoundError, RuntimeError) as e:
        pytest.fail(f"Hace falta Docker en marcha: {e}", pytrace=False)

    container = docker(
        "run",
        "--detach",
        "--rm",
        "--env=POSTGRES_PASSWORD=test",
        "--env=POSTGRES_DB=test",
        "--publish=127.0.0.1::5432",
        "--tmpfs=/var/lib/postgresql",
        IMAGE,
    )
    try:
        port = docker("port", container, "5432/tcp").splitlines()[0].rsplit(":", 1)[1]
        url = f"postgresql://postgres:test@127.0.0.1:{port}/test"
        wait_for(url)
        for migration in MIGRATIONS:
            docker(
                "exec",
                "--interactive",
                container,
                *("psql", "-U", "postgres", "-d", "test", "-q"),
                *("-v", "ON_ERROR_STOP=1", "--single-transaction", "-f", "-"),
                stdin=migration.read_bytes(),
            )
        yield url
    finally:
        docker("rm", "--force", container)


@pytest.fixture(scope="session")
def connection(postgres_url: str) -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(postgres_url)
    yield conn
    conn.close()


@pytest.fixture
def db(connection: psycopg.Connection) -> Iterator[psycopg.Connection]:
    with connection.transaction(force_rollback=True):
        yield connection
