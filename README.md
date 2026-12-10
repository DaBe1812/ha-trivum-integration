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

## Einrichtung

Beim Hinzufügen fragt die Integration zwei Werte ab:

| Feld | Bedeutung | Beispiel |
|---|---|---|
| **Host / IP-Adresse** | Adresse des trivum-Servers im lokalen Netz. Am besten eine feste IP (DHCP-Reservierung im Router), damit Home Assistant den Server nach einem Neustart des Routers wiederfindet. Ein Hostname funktioniert ebenfalls. | `192.168.178.25` |
| **Port** | Port der trivum-Weboberfläche. Nur ändern, wenn der Server nicht unter Port 80 erreichbar ist. | `80` |

Die Integration prüft beim Einrichten, ob unter der Adresse ein trivum-Server antwortet, und
erkennt ihn an seiner Seriennummer.

### IP-Adresse oder Port ändern

Ändert sich später die IP-Adresse des Servers: Einstellungen → Geräte & Dienste → *trivum* →
⋮ beim Eintrag → *Neu konfigurieren* und die neue Adresse eingeben. Die Integration prüft, ob dort
derselbe Server (gleiche Seriennummer) antwortet, übernimmt die Adresse und lädt sich neu.
Zonen, Entitäten und Automationen bleiben erhalten.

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
