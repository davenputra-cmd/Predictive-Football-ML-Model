# Vorhersagemodell für Fußballverletzungen

**Sprachen:** [English](README.md) | [Deutsch](README-de.md)

## Live-App

[Dashboard zur Vorhersage des Verletzungsrisikos öffnen](https://predictive-football-ml-model-dp.streamlit.app/)

## Überblick

Dieses Projekt ist ein End-to-End-Prototyp für Data Engineering und Machine Learning zur Analyse des Verletzungsrisikos im Profifußball. Es sammelt Spielprotokolle von FBref und Verletzungshistorien von Transfermarkt, speichert sie in PostgreSQL, erstellt Belastungsmerkmale, trainiert einen XGBoost-Klassifikator und zeigt die Ergebnisse auf Mannschaftsebene in Streamlit.

Das aktuelle Beispiel umfasst zehn Premier-League-Vereine – die fünf bestplatzierten und fünf letztplatzierten Mannschaften zum Zeitpunkt des Liga-Scrapings. Der eingecheckte Demonstrationsdatensatz enthält **889 Spieler-Saisons aus drei Spielzeiten**.

> **Modellstatus:** Das aktuelle Modell ist ein Forschungsprototyp und keine medizinische Beratung. Es klassifiziert Verletzungen auf Saisonbasis anhand saisonweiter Belastungswerte. In einer späteren Phase wird es durch zeitbasierte Spieler-Snapshots und echte zukünftige Vorhersagefenster ersetzt. Erst danach kann die Wahrscheinlichkeit als kurzfristiges Verletzungsrisiko interpretiert werden.

## Tech-Stack

- **Extraktion:** Python, Selenium, undetected-chromedriver, Beautiful Soup
- **Speicherung:** PostgreSQL 15 über Docker Compose
- **Verarbeitung:** pandas und NumPy
- **Machine Learning:** scikit-learn und XGBoost
- **Dashboard:** Streamlit und Plotly
- **Tests:** pytest

## Pipeline

1. `ingest_leagues.py` ermittelt die fünf best- und letztplatzierten Vereine der konfigurierten Liga.
2. `ingest_full.py` sammelt Spielerprotokolle für die konfigurierten Spielzeiten.
3. `injuries_leagues.py` sammelt die Verletzungshistorien dieser Spieler.
4. `ml_features.py` erstellt die Spieler-Saison-Tabelle für das Modell.
5. `ml_model.py` trainiert das Modell und exportiert CSV- und Modellartefakte.
6. `app.py` stellt die exportierten Artefakte über Streamlit bereit.

## Lokale Einrichtung

### 1. Umgebung erstellen und Abhängigkeiten installieren

```bash
python -m venv .venv
source .venv/Scripts/activate  # Git Bash unter Windows
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Drei gestaffelte Pin-Dateien halten das bereitgestellte Dashboard, die Pipeline und die CI konsistent:

| Datei | Inhalt | Verwendet von |
| --- | --- | --- |
| `requirements.txt` | Nur Dashboard-Laufzeit | Streamlit Cloud, `app.py` |
| `requirements-pipeline.txt` | Ergänzt Scraping-, PostgreSQL- und Trainingsabhängigkeiten | `ingest_*.py`, `ml_*.py` |
| `requirements-dev.txt` | Ergänzt `pytest` | Lokale Entwicklung, CI |

Die Pins entsprechen der Umgebung, die `xgboost_injury_model.pkl` exportiert. Dadurch lädt das Dashboard das Modell stets mit derselben XGBoost-Hauptversion.

### 2. Lokale Einstellungen konfigurieren

Kopiere die Beispieldatei und ersetze das Platzhalterpasswort der Datenbank:

```bash
cp .env.example .env
```

`DATABASE_URL` und `POSTGRES_PASSWORD` in `.env` müssen dasselbe Passwort verwenden. Die Datei `.env` wird von Git ignoriert und darf niemals committed werden.

| Variable | Zweck | Standard/Beispiel |
| --- | --- | --- |
| `TARGET_LEAGUE` | Vom Scraper ermittelte Liga | `Premier League` |
| `FBREF_LEAGUE_URL` | Direkte Liga-URL, die die unzuverlässige Indexsuche vermeidet | Premier-League-URL |
| `FBREF_WAIT_SECONDS` | Wartezeit für die FBref-Sicherheitsprüfung | `120` |
| `DATABASE_URL` | SQLAlchemy-Verbindung zu PostgreSQL | Für Pipeline-Skripte erforderlich |
| `SCRAPE_SEASONS` | Kommagetrennte Spielzeiten | `2023-2024,2024-2025,2025-2026` |
| `CHROME_VERSION` | Optionale Chrome-Hauptversion | Automatische Erkennung, wenn leer |
| `CHROME_PROFILE_DIR` | Ignoriertes lokales Profil für Verifizierungs-Cookies | `.chrome-profile` |
| `DATASET_PATH` | CSV-Artefakt für das Dashboard | `premier_league_ml_dataset.csv` |
| `MODEL_PATH` | Trainiertes Modellartefakt | `xgboost_injury_model.pkl` |

### 3. PostgreSQL starten

```bash
docker compose up -d db
```

### 4. Pipeline ausführen

```bash
python ingest_leagues.py
python ingest_full.py
python injuries_leagues.py
python ml_features.py
python ml_model.py
```

Das Scraping hängt von den Strukturen und Nutzungsbedingungen externer Websites ab. Verwende verantwortungsvolle Abfrageraten und stelle sicher, dass deine Nutzung den Richtlinien der Quellseiten entspricht.

### 5. Dashboard starten

```bash
streamlit run app.py
```

## Tests

Die Unit-Tests prüfen die Saisonzuordnung und die Logik für aktive Verletzungen ohne Browser oder Datenbank:

```bash
pytest -q
```

## Sicherheit

- Laufzeitgeheimnisse werden aus `.env` oder Umgebungsvariablen gelesen.
- `.env.example` enthält nur Platzhalter und kann sicher committed werden.
- Falls das frühere Beispieldatenbankpasswort an anderer Stelle verwendet wurde, sollte es geändert werden. Das Entfernen aus den aktuellen Dateien löscht es nicht aus der Git-Historie.

## Nächste Schritte

In der nächsten Phase werden die Datenbank normalisiert und stabile Spieler-IDs eingeführt. Danach wird der Modelldatensatz von vollständigen Saisonzeilen auf zeitbasierte Snapshots mit echten zukünftigen Verletzungsfenstern und zeitlicher Validierung umgestellt.
