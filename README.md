# System zgłaszania usterek infrastruktury kampusu

Prosty projekt demonstracyjny w Dockerze (Flask + Gunicorn + PostgreSQL + Nginx + automatyczne kopie zapasowe).

## Szybkie uruchomienie (2 kroki)

1. Skopiuj plik konfiguracji środowiskowej (i w razie potrzeby ustaw własne hasła oraz `SECRET_KEY`):
   - **Windows (PowerShell):** `Copy-Item .env.example .env`
   - **Linux / macOS:** `cp .env.example .env`
2. Zbuduj i uruchom wszystkie kontenery:
   ```bash
   docker compose up -d --build
   ```

Aplikacja dostępna jest pod adresem `http://localhost`.

### Konta startowe
| Login | Hasło | Rola | Uprawnienia |
| --- | --- | --- | --- |
| `student` | `student123` | `reporter` | podgląd i dodawanie zgłoszeń |
| `admin` | `admin123` | `admin` | podgląd, dodawanie i zmiana statusu (`NOWE`, `W TRAKCIE`, `ROZWIAZANE`) |

---

## Architektura

```mermaid
flowchart LR
    Client["Klient (HTTP :80)"] --> Proxy["proxy (nginx:alpine)"]

    subgraph frontend_net["frontend_net (bridge)"]
        Proxy --> App1["app1 (Flask + Gunicorn, 0.35 CPU)"]
        Proxy --> App2["app2 (Flask + Gunicorn, 0.35 CPU)"]
    end

    subgraph backend_net["backend_net (internal: true)"]
        App1 --> DB["db (postgres:16-alpine)"]
        App2 --> DB
        Backup["backup (pg_dump loop)"] --> DB
    end

    DB --- Volume[("pg_data (volume)")]
    Backup --- Backups[("./backups (bind mount)")]
```

---

## Scenariusze testów do raportu

Wszystkie skrypty w `./tests/` używają wyłącznie biblioteki standardowej Pythona (brak dodatkowych zależności).

### a) Porównanie 1 vs 2 instancji pod obciążeniem

```bash
# Test z 2 działającymi instancjami (app1 + app2)
python tests/load_test.py --url http://localhost --users 10 --duration 30 --out results/2_instances.csv

# Zatrzymanie app2 i test z 1 instancją
docker compose stop app2
python tests/load_test.py --url http://localhost --users 10 --duration 30 --out results/1_instance.csv

# Przywrócenie app2 po teście
docker compose start app2
```

### b) Awaria i auto-restart kontenera (`docker kill`)

**Wariant 2 instancje:**
- Terminal 1:
  ```bash
  python tests/load_test.py --url http://localhost --users 10 --duration 30 --out results/kill_2_instances.csv
  ```
- Terminal 2 (w trakcie testu, np. po ~10 s):
  ```bash
  docker kill campus-issues-app1-1
  ```

**Wariant 1 instancja:**
```bash
docker compose stop app2
```
- Terminal 1:
  ```bash
  python tests/load_test.py --url http://localhost --users 10 --duration 30 --out results/kill_1_instance.csv
  ```
- Terminal 2:
  ```bash
  docker kill campus-issues-app1-1
  ```
- Po teście przywróć `app2`:
  ```bash
  docker compose start app2
  ```

### c) Niedostępność bazy danych

- Terminal 1:
  ```bash
  python tests/load_test.py --url http://localhost --health --users 5 --duration 35 --out results/db_down.csv
  ```
- Terminal 2:
  ```bash
  docker compose stop db
  docker compose ps
  # po ~15 sekundach:
  docker compose start db
  ```

### d) Błędna konfiguracja (nieprawidłowe hasło do bazy)

1. Zmień tymczasowo `POSTGRES_PASSWORD` w pliku `.env`.
2. Przeładuj kontener aplikacji:
   ```bash
   docker compose up -d --force-recreate app1
   ```
3. Sprawdź błędy połączenia w logach:
   ```bash
   docker compose logs app1 --tail 30
   ```
4. Przywróć poprawne `POSTGRES_PASSWORD` w `.env` i wykonaj ponownie `docker compose up -d --force-recreate app1`.

### e) Odtwarzanie z kopii zapasowej (RTO i RPO)

**Pomiar RTO (automatyczny):**
```bash
python tests/restore_test.py
```

**Test RPO (ręczny):**
1. Zaloguj się na `http://localhost` i dodaj **zgłoszenie A**.
2. Poczekaj, aż w `./backups/` pojawi się nowszy plik `backup_*.sql` (domyślnie maks. 120 s).
3. Dodaj **zgłoszenie B** (już po utworzeniu tego pliku).
4. Uruchom odtwarzanie:
   ```bash
   python tests/restore_test.py
   ```
5. Odśwież `http://localhost` i potwierdź, że **zgłoszenie A** przetrwało, a **zgłoszenie B** nie istnieje (utracone okno mieści się w `BACKUP_INTERVAL_SECONDS`).

### f) Analiza logów Nginx

```bash
python tests/parse_logs.py
```
