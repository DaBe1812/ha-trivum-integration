"""Kleiner async-Client für die trivum HTTP/XML-Schnittstelle."""
from __future__ import annotations

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import unquote

import aiohttp
from yarl import URL

from .const import LIST_PATHS

_LOGGER = logging.getLogger(__name__)

NAME_TAGS = ("info1", "name", "title", "text", "description")

# getSelection.xml?grouped: Wert von <group> für "keine Gruppe"
NO_GROUP = 255

# Die Setup-Menüs (getMenu.xml) antworten nur mit einer Visu-ID; 10000 nutzt auch die Weboberfläche
MENU_VISU_ID = 10000


class TrivumError(Exception):
    """Allgemeiner Fehler."""


class TrivumConnectionError(TrivumError):
    """Server nicht erreichbar."""


def _is_on(value: str | None) -> bool:
    """Zonenstatus: get.xml liefert 'on'/'off', getAll.xml (ab Build 1313) '1'/'0'."""
    return (value or "").strip().lower() in ("on", "1")


def _int(value: str | None, default: int | None = None) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _decode(value: str | None) -> str:
    """Menütexte kodieren Sonderzeichen als _XX (Hex), z.B. '_3A' für ':'."""
    return re.sub(r"_([0-9A-Fa-f]{2})", lambda m: chr(int(m.group(1), 16)), value or "")


def _strip_html(value: str) -> str:
    """<br> in Zeilenumbrüche wandeln, übrige Tags und &nbsp; entfernen."""
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", "", value).replace("&nbsp;", " ")
    return value.strip()


def _format_version(version: str, build: str) -> str:
    return f"{version} build {build}"


class TrivumApi:
    """Zugriff auf einen trivum-Server."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int = 80) -> None:
        self._session = session
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"

    async def _get(self, path: str) -> str:
        # encoded=True: '@' und flag-artige Parameter (&now) unverändert senden
        url = URL(self.base_url + path, encoded=True)
        try:
            async with asyncio.timeout(10):
                async with self._session.get(url) as resp:
                    resp.raise_for_status()
                    return await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TrivumConnectionError(f"Verbindung zu {self.host} fehlgeschlagen: {err}") from err

    async def _get_xml(self, path: str) -> ET.Element:
        text = await self._get(path)
        try:
            return ET.fromstring(text)
        except ET.ParseError as err:
            raise TrivumError(f"Ungültige XML-Antwort von {path}") from err

    # ---------- System ----------
    async def get_serial(self) -> str:
        """Seriennummer des Servers (steht im <head> von getMenu.xml)."""
        root = await self._get_xml("/xml/system/getMenu.xml")
        serial = (root.findtext(".//head/snr") or "").strip()
        if not serial:
            raise TrivumError("Keine Seriennummer in getMenu.xml gefunden")
        return serial

    async def get_firmware_version(self) -> str | None:
        """Installierte Firmware, z.B. 'V11.01 Beta build 1261' (aus getStatus.xml)."""
        root = await self._get_xml("/xml/system/getStatus.xml")
        raw = next(
            (el.text or "" for el in root.iter("userdata") if el.get("name") == "version"), ""
        ).strip()
        if not raw:
            return None
        # "trivum V11.01 Beta build 1261 Oct  9 2026 11:25:25 TC:bbb OS:linux"
        match = re.search(r"V\d+(?:\.\d+)*(?: [A-Za-z]+)?(?: build \d+)?", raw)
        return match.group(0) if match else raw

    async def get_software_update(self) -> dict[str, str]:
        """Installierte und verfügbare Firmware laut Setup-Menü 'softwareUpdate'.

        Ergebnis z.B. {"installed": "11.01 build 1261", "latest": "11.01 build 1313"};
        ohne verfügbares Update ist latest == installed.
        """
        root = await self._get_xml(
            f"/xml/system/getMenu.xml?which=softwareUpdate&visuID={MENU_VISU_ID}"
        )
        # Steht im help-Text: "Installed: v11.01 (Build 1261)<br>Available: v11.01 (Build 1313)"
        for row in root.iter("row"):
            versions = re.findall(
                r"v?(\d+(?:\.\d+)+)\s*\(Build\s*(\d+)\)", _decode(row.findtext("help"))
            )
            if versions:
                installed = _format_version(*versions[0])
                latest = _format_version(*versions[1]) if len(versions) > 1 else installed
                return {"installed": installed, "latest": latest}
        raise TrivumError("Keine Versionsangaben im Menü softwareUpdate gefunden")

    async def get_release_notes(self) -> tuple[str, list[tuple[str, str]]]:
        """Änderungen des verfügbaren Updates: (Überschrift, [(Titel, Text), ...])."""
        root = await self._get_xml(
            f"/xml/system/getMenu.xml?which=infoSoftwareUpdatePackage&visuID={MENU_VISU_ID}"
        )
        heading = ""
        changes: list[tuple[str, str]] = []
        for row in root.iter("row"):
            text = _strip_html(_decode(row.findtext("text")))
            help_text = _strip_html(_decode(row.findtext("help")))
            if row.findtext("type") == "text" and not heading:
                heading = text  # "Update from V11.01 build 1261 to V11.01 build 1313"
            elif text and help_text and text != help_text:
                changes.append((text, help_text))
        return heading, changes

    # ---------- Zonen ----------
    async def get_zones(self) -> list[dict[str, Any]]:
        """/xml/zone/getAll.xml"""
        root = await self._get_xml("/xml/zone/getAll.xml")
        zones: list[dict[str, Any]] = []
        for z in root.iter("zone"):
            zid = _int(z.findtext("id"))
            if zid is None:
                continue
            zones.append(
                {
                    "id": zid,
                    "name": (z.findtext("description") or f"Zone {zid + 1}").strip(),
                    "power": _is_on(z.findtext("status")),
                    "volume": _int(z.findtext("volume"), 0),
                }
            )
        if not zones:
            raise TrivumError("Keine Zonen in getAll.xml gefunden")
        return zones

    async def get_zone(self, zone_id: int) -> dict[str, Any]:
        """/xml/zone/get.xml mit Quelleninfos."""
        root = await self._get_xml(
            f"/xml/zone/get.xml?zone=@{zone_id}&addSourceBasicData&addSourceStatusData"
        )
        rt = root.find(".//runtime")
        if rt is None:
            rt = root
        src = rt.find("source/status")
        data: dict[str, Any] = {
            "power": _is_on(rt.findtext("status")),
            "volume": _int(rt.findtext("volume"), 0),
        }
        if src is not None:
            data.update(
                {
                    "artist": src.findtext("artist") or None,
                    "album": src.findtext("album") or None,
                    "track": src.findtext("track") or None,
                    "service": src.findtext("service") or None,
                    "image_url": src.findtext("imageURL") or None,
                    "stream_status": _int(src.findtext("streamStatus")),
                    "stream_length": _int(src.findtext("streamLength")),
                    "stream_position": _int(src.findtext("streamPosition")),
                }
            )
        return data

    # ---------- Gruppen ----------
    async def get_groups(self) -> dict[int, int]:
        """Zone -> Hauptzone ihrer Gruppe; nicht gruppierte Zonen fehlen.

        getSelection.xml?grouped listet nur eingeschaltete Zonen; <group> ist die
        Hauptzone, 255 bedeutet "keine Gruppe".
        """
        root = await self._get_xml("/xml/zone/getSelection.xml?grouped")
        groups: dict[int, int] = {}
        for row in root.iter("row"):
            if (row.findtext("type") or "").strip() != "zone":
                continue
            zone_id = _int(row.findtext("id"))
            master = _int(row.findtext("group"))
            if zone_id is not None and master is not None and master != NO_GROUP:
                groups[zone_id] = master
        return groups

    async def set_group(self, zone_id: int, master_id: int, members: set[int]) -> None:
        """Gruppe von master_id auf members setzen, ausgelöst von zone_id.

        Neue Mitglieder spielen dasselbe wie die Hauptzone; wer herausfällt, wird ausgeschaltet.
        members ist ein Zeichen je Zone: '+' gehört dazu, '-' nicht.
        """
        size = max(members | {zone_id, master_id}) + 1
        flags = "".join("+" if zone in members else "-" for zone in range(size))
        await self._get(
            f"/xml/zone/createGroup.xml?zone={zone_id}&oldgroup={master_id}&members={flags}"
        )

    # ---------- Steuerung ----------
    async def run_command(self, zone_id: int, command: int) -> None:
        await self._get(f"/xml/zone/runCommand.xml?zone=@{zone_id}&command={command}")

    async def set_volume(self, zone_id: int, volume: int) -> None:
        volume = max(0, min(100, volume))
        await self._get(f"/xml/zone/set.xml?zone=@{zone_id}&volume={volume}")

    async def set_source(self, zone_id: int, short_name: str) -> None:
        """short_name z.B. 'f2', 'y1', 'i5', 'a1', 'p3'."""
        await self._get(f"/xml/zone/set.xml?zone=@{zone_id}&source=@{short_name}")

    # ---------- Quellenlisten ----------
    async def get_list(self, kind: str) -> list[tuple[str, str]]:
        """Favoriten/Playlists/TuneIn -> Liste aus (Anzeigename, Kurzname für set.xml)."""
        path, prefix = LIST_PATHS[kind]
        try:
            root = await self._get_xml(path)
        except TrivumError as err:
            _LOGGER.debug("Liste %s nicht abrufbar: %s", kind, err)
            return []
        items: list[tuple[str, str]] = []
        for row in root.iter("row"):
            name = next((row.findtext(t) for t in NAME_TAGS if row.findtext(t)), None)
            name = unquote((name or "").strip()).strip()
            # Kurzname bevorzugt aus der action-URL (z.B. ".../set.xml?source=@f1")
            match = re.search(r"source=@(\w+)", row.findtext("action") or "")
            number = _int(row.findtext("number"), len(items))
            short = match.group(1) if match else f"{prefix}{number + 1}"
            items.append((name or f"{kind} {len(items) + 1}", short))
        return items
