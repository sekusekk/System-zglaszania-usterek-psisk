import subprocess
import time
import urllib.request
from pathlib import Path


def read_env(path=".env"):
    env = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def run(cmd, stdin_data=None):
    return subprocess.run(cmd, input=stdin_data, capture_output=True, text=True, check=True)


def wait_for(fn, desc, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if fn():
            return
        time.sleep(1)
    raise TimeoutError(f"Przekroczono czas oczekiwania: {desc}")


def db_healthy():
    out = subprocess.run(["docker", "compose", "ps", "--format", "{{.Service}}:{{.Health}}"],
                         capture_output=True, text=True).stdout
    return "db:healthy" in out


def health_ok():
    try:
        with urllib.request.urlopen("http://localhost/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    env = read_env()
    db_user, db_name = env["POSTGRES_USER"], env["POSTGRES_DB"]
    backups = sorted(Path("backups").glob("*.sql"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not backups:
        raise FileNotFoundError("Brak plików .sql w katalogu ./backups")
    backup = backups[0]
    sql = backup.read_text(encoding="utf-8")

    print(f"Odtwarzanie z pliku: {backup}")
    t0 = time.perf_counter()
    run(["docker", "compose", "down", "-v"])
    run(["docker", "compose", "up", "-d"])
    wait_for(db_healthy, "status healthy dla usługi db")
    psql = ["docker", "compose", "exec", "-T", "db", "psql", "-v", "ON_ERROR_STOP=1", "-U", db_user, "-d", db_name]
    run(psql, stdin_data="DROP TABLE IF EXISTS issues, users CASCADE;\n")
    run(psql, stdin_data=sql)
    wait_for(health_ok, "HTTP 200 z http://localhost/health")
    rto = time.perf_counter() - t0

    count = run(psql + ["-tAc", "SELECT COUNT(*) FROM issues;"]).stdout.strip()
    print(f"RTO: {rto:.2f} s | Odtworzonych zgłoszeń: {count}")


if __name__ == "__main__":
    main()
