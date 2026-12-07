<p align="center">
  <img src="custom_components/trivum/brand/logo.png" alt="trivum" width="320">
</p>

# trivum für Home Assistant

Inoffizielle Integration für trivum-Multiroom-Audiosysteme über die lokale HTTP/XML-Schnittstelle.
Jede Zone erscheint als `media_player` (Ein/Aus, Lautstärke, Mute, Transport, Quellenauswahl mit
Favoriten, Playlists und TuneIn) und lässt sich mit anderen Zonen gruppieren. Der Server selbst erscheint als Gerät „trivum <Seriennummer>“ mit
einer Update-Entität, die neue Firmware samt Änderungsliste anzeigt.

> Nicht von trivum technologies GmbH entwickelt oder unterstützt. „trivum“ ist eine Marke der jeweiligen Inhaber.

## Installation über HACS

1. HACS → ⋮ → *Benutzerdefinierte Repositories* → URL dieses Repos, Kategorie *Integration*
2. „trivum“ installieren, Home Assistant neu starten
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → *trivum* → IP/Hostname eingeben

## Entfernen

1. Einstellungen → Geräte & Dienste → *trivum* → ⋮ beim Eintrag → *Löschen*.
   Damit werden alle Zonen-Geräte und Entitäten entfernt.
2. Optional: In HACS „trivum“ → ⋮ → *Entfernen* wählen und Home Assistant neu starten,
   um auch die Integrationsdateien zu löschen.

Auf dem trivum-Server selbst bleibt nichts zurück, die Integration ändert dort keine Konfiguration.

## Hinweise

- Abfrage per Polling alle 5 Sekunden, keine Authentifizierung (wie die trivum-API selbst)
- Der Mute-Status wird von der API nicht geliefert und daher nur angenommen
- Firmware-Updates werden alle 6 Stunden geprüft, aber nicht aus Home Assistant installiert.
  Das Update selbst startest du in der trivum-Weboberfläche (Setup → Software-Update).
