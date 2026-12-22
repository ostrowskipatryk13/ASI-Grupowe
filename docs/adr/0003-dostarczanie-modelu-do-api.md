# ADR-3: Dostarczanie modelu produkcyjnego do API i obrazu Docker

- **Status:** proponowany
- **Sprint:** S4
- **Autor:** Wojciech Pyrzanowski
- **Recenzent:** do uzupełnienia

## Kontekst

W Sprincie 3 wybraliśmy model produkcyjny AutoGluon ag_fast,
który został zapisany jako artefakt w W&B pod aliasem production.

W Sprincie 4 udostępniamy model przez usługę FastAPI uruchamianą
w kontenerze Docker. Konieczne jest określenie sposobu dostarczenia
modelu do aplikacji oraz zapewnienie zgodności środowiska
uruchomieniowego ze środowiskiem treningowym.

Model powinien być dostępny podczas uruchamiania usługi,
ładowany jednokrotnie i wykorzystywany podczas kolejnych predykcji.

## Rozważone opcje

1. Pobieranie modelu bezpośrednio z W&B podczas uruchamiania kontenera.
2. Umieszczenie modelu produkcyjnego w obrazie Docker podczas budowania.
3. Udostępnienie modelu przez zewnętrzny wolumen Dockera.

## Decyzja

Wybraliśmy opcję 2, czyli umieszczenie modelu produkcyjnego
bezpośrednio w obrazie Docker.

Model pobieramy przed rozpoczęciem budowania obrazu za pomocą
skryptu przygotowanego w Sprincie 3.

```bash
python scripts/smoke_model.py --alias production
```

Skrypt pobiera artefakt churn-model z projektu asi-iranian-churn
w W&B i zapisuje go w katalogu data/06_models/smoke.

Podczas budowania obrazu Docker pakiet modelu wraz z plikiem
metadata.json jest kopiowany do katalogu /app/model.

```dockerfile
COPY data/06_models/smoke/ /app/model/
```

Lokalizacja modelu w kontenerze jest określana przez zmienną
środowiskową MODEL_DIR.

Aplikacja FastAPI wykorzystuje mechanizm lifespan do jednokrotnego
wczytania modelu podczas uruchamiania procesu serwera.
Do wczytania pakietu wykorzystujemy funkcję load_model_package
ze Sprintu 3.

Model oraz jego metadane są przechowywane w app.state
i wykorzystywane podczas obsługi kolejnych żądań POST /predict.

Wersje bibliotek potrzebnych do uruchomienia modelu określają
pliki constraints.txt oraz requirements/model-runtime.txt.

### Wyniki pomiarów

| Wielkość | Wartość | Źródło |
|---|---:|---|
| Rozmiar pakietu modelu ag_fast | 36,8 MB | ADR-2 |
| F1 modelu produkcyjnego | 0,893 | ADR-2 |
| Rozmiar obrazu Docker na dysku | 1,71 GB | docker images |
| Czas budowania obrazu | 141,6 s | docker build |
| Limit pamięci widoczny w kontenerze | 2 GiB | docker stats |
| Zużycie pamięci przed predykcjami | 168,4 MiB | docker stats |
| Zużycie pamięci po predykcjach | 176,9 MiB | docker stats |
| Szczytowe zużycie pamięci | 510,94 MiB | memory.peak |

Podczas przeprowadzonego testu usługa działała poprawnie
przy dostępnym limicie pamięci 2 GiB.

Szczytowe zużycie pamięci wyniosło około 511 MiB.
Wyniki zostaną wykorzystane podczas dobierania zasobów
dla przyszłego wdrożenia w Cloud Run.

Poprawność działania usługi została dodatkowo zweryfikowana
przez wspólny smoke test API, który potwierdził dostępność
endpointu /healthz, wykonanie predykcji z poprawnym tokenem,
zgodność schematu odpowiedzi oraz zapis predykcji w SQLite.

## Odrzucone alternatywy

### Pobieranie modelu podczas uruchamiania kontenera

Rozwiązanie wymaga dostępu do W&B podczas uruchamiania usługi,
dostarczenia dodatkowych poświadczeń oraz pobierania artefaktu
przy każdym nowym uruchomieniu kontenera bez lokalnej kopii.

### Udostępnienie modelu przez zewnętrzny wolumen

Rozwiązanie umożliwia wymianę modelu bez ponownego budowania
obrazu, jednak wymaga dodatkowego zarządzania lokalizacją
i dostępnością plików modelu.

## Konsekwencje

Zalety wybranego rozwiązania:

- możliwość uruchomienia kontenera bez połączenia z W&B;
- brak konieczności przekazywania klucza W&B do kontenera;
- dostępność konkretnej wersji modelu w obrazie;
- jednokrotne ładowanie modelu przy starcie procesu;
- prostsze uruchamianie usługi na innych komputerach.

Wady wybranego rozwiązania:

- zwiększenie rozmiaru obrazu Docker;
- konieczność ponownego budowania obrazu po zmianie modelu;
- konieczność zachowania zgodności wersji bibliotek;
- konieczność pobrania artefaktu przed budowaniem obrazu.

Plik bazy danych SQLite jest przechowywany poza obrazem
i udostępniany przez montowany katalog hosta.

Sekrety, w tym API_KEY, są przekazywane przez konfigurację
środowiskową podczas uruchamiania kontenera.

W Sprincie 5 dokument zostanie rozszerzony o współpracę API
z PostgreSQL oraz Docker Compose. W Sprincie 6 zostaną opisane
decyzje dotyczące wdrożenia usługi w Google Cloud Run.

## Historia

| Data | Zmiana |
|---|---|
| 22.12.2026 | Utworzenie szkicu ADR-3 dla Sprintu 4 |
