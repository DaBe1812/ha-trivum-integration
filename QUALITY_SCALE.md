# Checkliste: Home Assistant Integration Quality Scale

Custom-Integrationen bekommen von Home Assistant keine offizielle Stufe. Die Regeln der
[Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
dienen hier als Checkliste. Der Status jeder Regel steht in
[`custom_components/trivum/quality_scale.yaml`](custom_components/trivum/quality_scale.yaml) im selben
Format wie bei Core-Integrationen. Diese Datei ist der Überblick dazu. Bitte beide gemeinsam aktualisieren.

**Stand (07.12.2026): Bronze ist erreicht. Nächstes Ziel: Silver.**

Legende: `[x]` erledigt · `[ ]` offen · `[-]` trifft nicht zu (exempt)

## 🥉 Bronze

- [-] action-setup: keine eigenen Actions
- [x] appropriate-polling: lokal alle 5 s
- [x] brands: `brand/` mit Icons und Logos
- [x] common-modules: Coordinator in `coordinator.py`
- [x] config-flow-test-coverage: `tests/test_config_flow.py`, 100 %
- [x] config-flow
- [-] dependency-transparency: keine externen Requirements, Client in `api.py`
- [-] docs-actions: keine eigenen Actions
- [x] docs-high-level-description
- [x] docs-installation-instructions
- [x] docs-removal-instructions
- [-] entity-event-setup: keine Event-Abos
- [x] entity-unique-id
- [x] has-entity-name
- [x] runtime-data
- [x] test-before-configure
- [x] test-before-setup
- [x] unique-config-entry

## 🥈 Silver

- [ ] action-exceptions: `TrivumError` wird nicht in `HomeAssistantError` umgewandelt; unbekannte Quellen werden stillschweigend ignoriert
- [x] config-entry-unloading
- [-] docs-configuration-parameters: kein Options-Flow
- [ ] docs-installation-parameters: Host und Port in der README erklären
- [x] entity-unavailable
- [ ] integration-owner: `codeowners` ist leer
- [x] log-when-unavailable
- [ ] parallel-updates: `PARALLEL_UPDATES` setzen
- [-] reauthentication-flow: keine Authentifizierung
- [ ] test-coverage: mindestens 95 %

## 🥇 Gold

- [x] devices: ein Gerät pro Zone
- [ ] diagnostics
- [ ] discovery: prüfen, ob trivum Zeroconf oder SSDP anbietet
- [ ] discovery-update-info
- [x] docs-data-update
- [ ] docs-examples
- [x] docs-known-limitations: Mute-Status
- [ ] docs-supported-devices
- [x] docs-supported-functions
- [ ] docs-troubleshooting
- [ ] docs-use-cases
- [ ] dynamic-devices: neue Zonen erst nach einem Reload sichtbar
- [-] entity-category
- [ ] entity-device-class: `SPEAKER`
- [-] entity-disabled-by-default
- [-] entity-translations: Entitätsname = Gerätename
- [ ] exception-translations
- [-] icon-translations
- [ ] reconfiguration-flow: Host und Port änderbar machen
- [-] repair-issues
- [ ] stale-devices: entfernte Zonen aufräumen

## 🏆 Platinum

- [x] async-dependency: aiohttp
- [x] inject-websession: `async_get_clientsession`
- [ ] strict-typing

## Weitere Befunde (nicht direkt Teil der Regeln)

- **Die Unique-ID des Config-Entries ist `host:port`.** Ändert sich die IP, entsteht ein Duplikat. Besser wäre eine Seriennummer oder MAC des Servers, falls die API eine liefert.
- **Die Unique-IDs der Entitäten basieren auf `entry_id`.** Wird die Integration neu eingerichtet, gehen deshalb Entitäts-IDs, Historie und Bereiche verloren. Auch hier wäre eine Geräte-ID stabiler.
- **Der Titel des Config-Entries enthält die Zonenzahl.** „Zonen“ ist dabei fest auf Deutsch, und nach einer Änderung der Zonen ist die Zahl veraltet.
- **Manche Quellennamen sind fest auf Deutsch**, z. B. „Tuner (UKW)“.
