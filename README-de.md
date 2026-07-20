# Vorhersagemodell für Fußballverletzungen

**Sprachen:** [English](README.md) | [Deutsch](README-de.md)

## Live-App

[Dashboard zur Vorhersage des Verletzungsrisikos öffnen](https://predictive-football-ml-model-dp.streamlit.app/)

---

Dieses Projekt ist eine automatisierte End-to-End-Data-Engineering- und Machine-Learning-Pipeline zur Vorhersage des Verletzungsrisikos im Profifußball. Als Beispiel dienen hier Mannschaften aus der englischen Premier League, aber die Codes können an beliebig viele Ligen und Mannschaften angepasst werden. Anstatt sich nur auf die insgesamt gespielten Minuten zu verlassen, extrahiert das System kontinuierlich Spielprotokolle und medizinische Aufzeichnungen, um die kumulative physiologische Belastung zu berechnen – wobei insbesondere eine hohe Spieldichte (Spiele mit weniger als 4 Tagen Pause) und die strukturelle Verletzungshistorie isoliert betrachtet werden.

Ein XGBoost-Klassifizierungsalgorithmus verarbeitet diese Belastungsdaten, um das unmittelbare Verletzungsrisiko vorherzusagen. Die Ergebnisse werden in einem interaktiven Streamlit-Web-Dashboard für die teamweite und spielerspezifische Überwachung bereitgestellt.

## Tech-Stack
* **Datenextraktion:** Python, Selenium, undetected_chromedriver, BeautifulSoup
* **Datenspeicherung:** PostgreSQL (Containerisiert über Docker)
* **Datenverarbeitung & Engineering:** Pandas, NumPy
* **Machine Learning:** Scikit-Learn, XGBoost
* **Web-UI / Datenvisualisierung:** Streamlit, Plotly

## Systemarchitektur & Datenpipeline
Das System arbeitet autonom, um aus rohen Webquellen einen analytischen Live-Datensatz zu erstellen.

1. **Extraktion (Spiders):** Benutzerdefinierte Selenium-Spiders umgehen Cloudflare-Schutzmaßnahmen, um rohe Spielprotokolle von FBref und historische medizinische Aufzeichnungen von Transfermarkt zu scrapen.
2. **Speicherung (The Vault):** Die rohen HTML-Daten werden in strukturierte DataFrames geparst und direkt in eine containerisierte PostgreSQL-Datenbank geladen.
3. **Feature Engineering:** Das System berechnet physiologische Belastungsmetriken (z. B. Ruhetage zwischen Spielen) und löst Transfers zur Saisonmitte auf.
4. **Inferenz:** Das XGBoost-Modell wendet historische, erlernte Gewichtungen auf aktuelle Spielerdaten an, um eine prozentuale Verletzungswahrscheinlichkeit zuzuweisen.

## Gelöste technische Hauptherausforderungen

### 1. Der Filter für Transfers zur Saisonmitte & verliehene Spieler
Im Profisport wechseln Spieler häufig während der Saison das Team. Eine naive Datenzusammenführung würde die physische Ermüdung eines Spielers auf zwei separate Vereine aufteilen und das Vorhersagemodell verfälschen.
* **Die Lösung:** Die Pipeline verwendet einen **dynamischen Spieltag-Filter**. Sie scannt den absolut letzten Premier-League-Spieltag, an dem ein Spieler in der aktuellen Saison teilgenommen hat, weist diesen als sein wahres `Current_Team` zu und rollt mathematisch alle vorherigen Minuten und die Ermüdung von alten Vereinen in diese einzige aktuelle Zeile. Gleichzeitig werden Spieler, die in ausländische Ligen verliehen wurden, aus den Daten bereinigt.

### 2. Zeitliche Verletzungsverankerung & Formatkollisionen
Kollisionen zwischen europäischen und amerikanischen Datumsformaten verursachten falsche mathematische Markierungen für aktive Verletzungen. Darüber hinaus führten historische Verletzungen ohne definitives Rückkehrdatum dazu, dass "Geisterverletzungen" das Modell noch Jahre später beeinträchtigten.
* **Die Lösung:** Es wurden strikte zeitliche Anker und ein explizites Parsing europäischer Datumsformate (`TT/MM/JJJJ`) implementiert. Das System isoliert nur das einzige, aktuellste medizinische Ereignis pro Spieler und wendet ein strenges Ablaufzeitfenster von 30 Tagen auf nicht dokumentierte Rückkehrdaten an.

## Machine Learning Performance (XGBoost)
Das Modell trainiert derzeit mit einem Datensatz von **856 Spieler-Saisons** aus der gesamten Premier League.

* **Gesamtgenauigkeit:** 65,12%
* **Injury Recall (Trefferquote bei Verletzungen):** 70% (Das Modell identifiziert erfolgreich 70% der tatsächlichen Verletzungsfälle).
* **Optimierungsstrategie:** Der Algorithmus priorisiert den Recall gegenüber der absoluten Präzision. Im Profisport ist ein falsch-positives Ergebnis (einem gesunden Spieler eine Pause zu gönnen) deutlich vorzuziehen gegenüber einem falsch-negativen Ergebnis (einen anfälligen Spieler einzusetzen, der dann eine schwere Verletzung erleidet).

### Hauptursachen für Verletzungen (Feature Importance)
1. **Spiele mit kurzer Ruhepause (31,34%):** Teilnahme an Spielen mit 4 Tagen oder weniger Erholungszeit.
2. **Tage vorheriger Verletzungen (30,84%):** Kumulierte Tage in der medizinischen Rehabilitation während der vorherigen Saison.
3. **Gespielte Spiele insgesamt (13,66%)**
4. **Durchschnittliche Ruhetage (12,19%)**
5. **Kumulierte gespielte Minuten (11,97%)**

## Lokale Einrichtung & Nutzung

### 1. Umgebung & Datenbank
Klonen Sie das Repository und installieren Sie die Abhängigkeiten:
```bash
pip install -r requirements.txt
