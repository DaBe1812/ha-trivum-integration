# Checkliste: Home Assistant Integration Quality Scale

Custom-Integrationen bekommen von Home Assistant keine offizielle Stufe. Die Regeln der
[Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
dienen hier als Checkliste. Der Status jeder Regel steht in
[`custom_components/trivum/quality_scale.yaml`](custom_components/trivum/quality_scale.yaml) im selben
Format wie bei Core-Integrationen. Diese Datei ist der Überblick dazu. Bitte beide gemeinsam aktualisieren.

**Stand (07.12.2026): Silver ist erreicht. Nächstes Ziel: Gold.**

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

- [x] action-exceptions: Serverfehler als `HomeAssistantError`, unbekannte Quellen und fremde Gruppenmitglieder als `ServiceValidationError`
- [x] config-entry-unloading
- [-] docs-configuration-parameters: kein Options-Flow
- [x] docs-installation-parameters: README, Abschnitt „Einrichtung“
- [x] entity-unavailable
- [x] integration-owner: `@DaBe1812`
- [x] log-when-unavailable
- [x] parallel-updates: `PARALLEL_UPDATES = 0` (Coordinator-basiert)
- [-] reauthentication-flow: keine Authentifizierung
- [x] test-coverage: 99 %

## 🥇 Gold

- [x] devices: Server-Gerät mit Seriennummer und Firmware, Zonen per „Verbunden über“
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
- [x] entity-category: Firmware-Update als Konfiguration
- [ ] entity-device-class: Update hat `FIRMWARE`; für die Zonen fehlt `SPEAKER`
- [-] entity-disabled-by-default
- [x] entity-translations: Zonen = Gerätename, Update-Entität per `translation_key`
- [x] exception-translations: Deutsch und Englisch
- [-] icon-translations
- [x] reconfiguration-flow: Host und Port über „Neu konfigurieren“ änderbar
- [-] repair-issues
- [ ] stale-devices: entfernte Zonen aufräumen

## 🏆 Platinum

- [x] async-dependency: aiohttp
- [x] inject-websession: `async_get_clientsession`
- [ ] strict-typing

## Weitere Befunde (nicht direkt Teil der Regeln)

- **Manche Quellennamen sind fest auf Deutsch**, z. B. „Tuner (UKW)“.
