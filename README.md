# Finanzanalyse Weltmärkte

Web-App, die weltweite Finanz- und Wirtschaftsnachrichten, Kurse und Makrodaten automatisch auswertet:
Risikoampel für die Marktlage, Chancen- und Risiko-Score je Wert mit Begründung, Themen und Stimmung in den Nachrichten.

- **Daten:** ca. 37 frei zugängliche Nachrichtenquellen (RSS, inkl. Google News), Kurse von Yahoo Finance, Makrodaten von FRED.
- **Aktualisierung:** GitHub Actions sammelt alle 3 Stunden neue Daten (`.github/workflows/update.yml`) und veröffentlicht die App über GitHub Pages.
- **Werte und Quellen anpassen:** `pipeline/config.json`.
- **Optional:** Repository-Secrets `FRED_API_KEY` (kostenlos auf fred.stlouisfed.org, nötig für Makrodaten aus GitHub Actions) und `FINNHUB_KEY`.

Automatische, regelbasierte Analyse öffentlich verfügbarer Daten. Keine Anlageberatung.
