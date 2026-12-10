# Changelog

Alle nennenswerten Änderungen an der Integration. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [SemVer](https://semver.org/lang/de/).

Der Abschnitt einer Version wird beim Veröffentlichen automatisch als Release-Beschreibung
übernommen und im Home-Assistant-Marketplace beim Update angezeigt.
Neue Einträge zuerst unter „Unveröffentlicht“ sammeln.

## [Unveröffentlicht]

## [0.4.2] – 2026-12-10

### Neu
- IP-Adresse und Port lassen sich nachträglich ändern: Einstellungen → Geräte & Dienste → *trivum* →
  ⋮ → *Neu konfigurieren*. Antwortet unter der neuen Adresse ein anderer trivum-Server, wird die
  Änderung abgelehnt.

## [0.4.1] – 2026-12-07

### Geändert
- Schlägt ein Befehl fehl (z.B. weil der trivum-Server nicht erreichbar ist), zeigt Home Assistant
  jetzt eine verständliche Fehlermeldung auf Deutsch oder Englisch statt eines internen Fehlers.
- Eine unbekannte Quelle (z.B. ein gelöschter Favorit in einer Automation) wird nicht mehr
  stillschweigend ignoriert, sondern mit einer Fehlermeldung abgelehnt.
- README: Abschnitt „Einrichtung“ erklärt Host und Port.

### Behoben
- Schlug das Stummschalten fehl, zeigte Home Assistant die Zone trotzdem als stumm an.
- Warnung im Log ab Home Assistant 2026.12 („calls `DeviceInfo.keys()` or unpacks it“) beseitigt.
  Ohne Korrektur hätte die Integration ab Home Assistant 2027.12 nicht mehr geladen.

## [0.4.0] – 2026-12-07

### Neu
- Zonen lassen sich gruppieren: Im Dialog eines Players weitere Zonen dazuschalten oder per
  `media_player.join` / `media_player.unjoin` in Automationen. Gekoppelte Zonen spielen synchron
  dasselbe wie die Hauptzone. Gruppen, die am trivum-Bedienpanel oder in der App gebildet
  wurden, erscheinen ebenfalls im Attribut `group_members` (Hauptzone zuerst).
- Eine Zone, die die Gruppe verlässt, wird dabei ausgeschaltet. Löst man die Hauptzone,
  werden alle anderen Zonen herausgelöst und die Hauptzone spielt weiter.

### Behoben
- Mit Firmware ab Build 1313 meldet die Zonenliste den Status als `1`/`0` statt `on`/`off`;
  beides wird jetzt erkannt.

## [0.3.1] – 2026-12-07

### Behoben
- Nach einem Firmware-Update des trivum-Servers zeigten die Update-Entität und das
  Server-Gerät bis zu 6 Stunden lang noch die alte Firmware an. Kommt der Server nach
  einem Neustart zurück, wird die Firmware jetzt sofort neu abgefragt; die Angabe am
  Server-Gerät wird dabei mit aktualisiert. Regulär wird stündlich statt alle 6 Stunden geprüft.

## [0.3.0] – 2026-12-07

### Neu
- Der trivum-Server erscheint als eigenes Gerät „trivum <Seriennummer>“ mit Seriennummer,
  installierter Firmware-Version und Link zur Weboberfläche. So lassen sich mehrere
  trivum-Anlagen auseinanderhalten.
- Die Zonen sind mit ihrem Server verknüpft („Verbunden über …“).
- Neue Update-Entität „Firmware“ am Server-Gerät: zeigt an, ob für den trivum-Server eine
  neue Firmware bereitsteht, inklusive der Änderungsliste des Herstellers.
  Abgefragt wird alle 6 Stunden. Installiert wird bewusst weiterhin in der trivum-Weboberfläche,
  nicht aus Home Assistant heraus.

### Hinweis
- Die Update-Entität liest die Angaben aus dem Setup-Menü der trivum-Weboberfläche, da die
  offizielle API dafür keine Abfrage bietet. Ändert trivum dieses Menü, kann die Entität
  vorübergehend „nicht verfügbar“ sein; die übrige Integration ist davon nicht betroffen.

## [0.2.1] – 2026-12-07

### Geändert
- Der Integrationseintrag heißt jetzt „trivum“ statt „trivum (IP) – n Zonen“.
  Bestehende Einträge werden beim Start automatisch umbenannt. Selbst vergebene Namen bleiben erhalten.

### Behoben
- Auf der Seite der Integration wurde ein Lautsprecher-Platzhalter statt des trivum-Logos angezeigt.
  Alle Logo-Varianten zeigen jetzt das offizielle Logo, auch im Dark Mode.

## [0.2.0] – 2026-12-07

### Geändert
- Der trivum-Server wird jetzt über seine Seriennummer erkannt statt über IP und Port.
  Ändert sich die IP, wird der Server beim erneuten Einrichten wiedererkannt und die Adresse
  übernommen, statt ihn doppelt anzulegen.
- Entitäten und Geräte behalten ihre IDs jetzt auch, wenn die Integration gelöscht und neu
  eingerichtet wird.
- Der Einrichtungsdialog erklärt die Felder Host und Port.

### Migration
- Bestehende Einträge werden beim ersten Start automatisch umgestellt. Entity-IDs, Namen,
  Bereiche und Historie bleiben erhalten.
- Dafür muss der trivum-Server beim Start erreichbar sein. Ist er es nicht, steht der Eintrag
  auf „Migrationsfehler“; dann Server erreichbar machen und die Integration neu laden.

## 0.1.0 – 2026-10-11

### Neu
- Erste Version: Jede trivum-Zone erscheint als Media-Player mit Ein/Aus, Lautstärke,
  Stummschaltung, Wiedergabesteuerung und Quellenauswahl (Favoriten, Playlists, TuneIn).

[Unveröffentlicht]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.4.2...main
[0.4.2]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.4.1...v0.4.2
[0.4.1]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.4.0...v0.4.1
[0.4.0]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.3.1...v0.4.0
[0.3.1]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.3.0...v0.3.1
[0.3.0]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.2.1...v0.3.0
[0.2.1]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/v0.2.0...v0.2.1
[0.2.0]: https://codeberg.org/DaBe1812/ha-trivum-integration/compare/f0ca5f5...v0.2.0
