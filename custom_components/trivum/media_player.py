"""media_player-Plattform: eine Entität pro trivum-Zone."""
from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import const as c
from .api import TrivumError
from .coordinator import TrivumConfigEntry, TrivumCoordinator

# Alle Zonen hängen am selben Coordinator; Befehle dürfen parallel laufen
PARALLEL_UPDATES = 0

BUILTIN_SOURCES = {
    "Line-In": ("cmd", c.CMD_DEFAULT_LINEIN),
    "Tuner (UKW)": ("cmd", c.CMD_DEFAULT_TUNER),
    "Streaming": ("cmd", c.CMD_DEFAULT_STREAMING),
}

FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.GROUPING
)


def _via_hub(coordinator: TrivumCoordinator) -> dict[str, Any]:
    """Verknüpfung zum Server-Gerät als Schlüsselwörter für DeviceInfo(...).

    Ab HA 2026.10 per Registry-ID (via_device_id), davor per Identifier (via_device).
    Bewusst ein einfaches dict: DeviceInfo ist ab HA 2026.12 eine Datenklasse und darf
    nicht mehr entpackt werden.
    """
    if "via_device_id" in DeviceInfo.__annotations__ and coordinator.hub_device_id:
        return {"via_device_id": coordinator.hub_device_id}
    return {"via_device": (c.DOMAIN, coordinator.config_entry.unique_id)}


async def async_setup_entry(
    hass: HomeAssistant, entry: TrivumConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        TrivumZone(coordinator, zone_id) for zone_id in coordinator.data
    )


class TrivumZone(CoordinatorEntity[TrivumCoordinator], MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = FEATURES
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, coordinator: TrivumCoordinator, zone_id: int) -> None:
        super().__init__(coordinator)
        self._zone_id = zone_id
        # Seriennummer des Servers (Unique-ID des Config-Entries) + Zonennummer
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_{zone_id}"
        self._muted: bool | None = None  # API liefert keinen Mute-Status -> optimistisch
        zone = coordinator.data[zone_id]
        self._attr_device_info = DeviceInfo(
            identifiers={(c.DOMAIN, self._attr_unique_id)},
            name=zone["name"],
            manufacturer=c.MANUFACTURER,
            model="Multiroom-Zone",
            configuration_url=coordinator.api.base_url,
            **_via_hub(coordinator),
        )

    # ---------- Zustand ----------
    @property
    def _data(self) -> dict[str, Any]:
        return self.coordinator.data.get(self._zone_id, {})

    @property
    def available(self) -> bool:
        return super().available and self._zone_id in self.coordinator.data

    @property
    def state(self) -> MediaPlayerState:
        d = self._data
        if not d.get("power"):
            return MediaPlayerState.OFF
        if d.get("stream_status") == 5:
            return MediaPlayerState.PLAYING
        return MediaPlayerState.ON

    @property
    def volume_level(self) -> float | None:
        vol = self._data.get("volume")
        return None if vol is None else vol / 100

    @property
    def is_volume_muted(self) -> bool | None:
        return self._muted

    @property
    def media_artist(self) -> str | None:
        return self._data.get("artist")

    @property
    def media_album_name(self) -> str | None:
        return self._data.get("album")

    @property
    def media_title(self) -> str | None:
        return self._data.get("track")

    @property
    def media_image_url(self) -> str | None:
        url = self._data.get("image_url")
        if url and url.startswith("/"):
            url = self.coordinator.api.base_url + url
        return url

    @property
    def media_duration(self) -> int | None:
        return self._data.get("stream_length") or None

    @property
    def media_position(self) -> int | None:
        return self._data.get("stream_position") if self._data.get("stream_length") else None

    # ---------- Gruppen ----------
    @property
    def _group_master(self) -> int | None:
        return self._data.get("group_master")

    def _group_zone_ids(self, master: int) -> list[int]:
        """Alle Zonen der Gruppe von master, Hauptzone zuerst."""
        members = sorted(
            zone_id
            for zone_id, data in self.coordinator.data.items()
            if data.get("group_master") == master
        )
        return [master, *(zone for zone in members if zone != master)]

    def _entity_id_for_zone(self, zone_id: int) -> str | None:
        return er.async_get(self.hass).async_get_entity_id(
            "media_player", c.DOMAIN, f"{self.coordinator.config_entry.unique_id}_{zone_id}"
        )

    def _zone_for_entity_id(self, entity_id: str) -> int:
        """Zone zu einer Entität dieses trivum-Servers; sonst ServiceValidationError."""
        entry = er.async_get(self.hass).async_get(entity_id)
        prefix = f"{self.coordinator.config_entry.unique_id}_"
        if (
            entry is None
            or entry.platform != c.DOMAIN
            or entry.config_entry_id != self.coordinator.config_entry.entry_id
            or not entry.unique_id.startswith(prefix)
            or not entry.unique_id.removeprefix(prefix).isdigit()
        ):
            raise ServiceValidationError(
                translation_domain=c.DOMAIN,
                translation_key="not_a_trivum_zone",
                translation_placeholders={"entity_id": entity_id},
            )
        return int(entry.unique_id.removeprefix(prefix))

    @property
    def group_members(self) -> list[str]:
        """Entitäten der eigenen Gruppe, Hauptzone zuerst; leer ohne Gruppe."""
        if (master := self._group_master) is None:
            return []
        return [
            entity_id
            for zone in self._group_zone_ids(master)
            if (entity_id := self._entity_id_for_zone(zone)) is not None
        ]

    async def async_join_players(self, group_members: list[str]) -> None:
        """Weitere Zonen in die Gruppe dieser Zone holen; sie spielen dann dasselbe."""
        new_zones = [self._zone_for_entity_id(entity_id) for entity_id in group_members]
        master = self._group_master if self._group_master is not None else self._zone_id
        members = set(self._group_zone_ids(master))
        for zone in new_zones:
            if zone in members:
                continue
            members.add(zone)
            await self._call(self.coordinator.api.set_group(zone, master, set(members)))

    async def async_unjoin_player(self) -> None:
        """Zone aus ihrer Gruppe lösen (wird dabei ausgeschaltet).

        Bei der Hauptzone wird die Gruppe aufgelöst: die übrigen Zonen werden
        herausgelöst, die Hauptzone spielt weiter.
        """
        if (master := self._group_master) is None:
            return
        members = set(self._group_zone_ids(master))
        if self._zone_id == master:
            leaving = [zone for zone in members if zone != master]
        else:
            leaving = [self._zone_id]
        for zone in leaving:
            members.discard(zone)
            await self._call(self.coordinator.api.set_group(zone, master, set(members)))

    @property
    def source_list(self) -> list[str]:
        return [*BUILTIN_SOURCES, *self.coordinator.sources]

    # ---------- Steuerung ----------
    async def _call(self, request: Awaitable[None]) -> None:
        """Befehl an den Server schicken; Fehler als verständliche Meldung in HA zeigen."""
        try:
            await request
        except TrivumError as err:
            raise HomeAssistantError(
                translation_domain=c.DOMAIN,
                translation_key="command_failed",
                translation_placeholders={
                    "zone": self._data.get("name") or str(self._zone_id),
                    "error": str(err),
                },
            ) from err
        await self.coordinator.async_request_refresh()

    async def _cmd(self, command: int) -> None:
        await self._call(self.coordinator.api.run_command(self._zone_id, command))

    async def async_turn_on(self) -> None:
        await self._cmd(c.CMD_POWER_ON)

    async def async_turn_off(self) -> None:
        await self._cmd(c.CMD_POWER_OFF)

    async def async_set_volume_level(self, volume: float) -> None:
        await self._call(self.coordinator.api.set_volume(self._zone_id, round(volume * 100)))

    async def async_volume_up(self) -> None:
        await self._cmd(c.CMD_VOLUME_INC)

    async def async_volume_down(self) -> None:
        await self._cmd(c.CMD_VOLUME_DEC)

    async def async_mute_volume(self, mute: bool) -> None:
        await self._cmd(c.CMD_MUTE_ON if mute else c.CMD_MUTE_OFF)
        # Erst nach erfolgreichem Befehl merken; die API liefert keinen Mute-Status
        self._muted = mute
        self.async_write_ha_state()

    async def async_media_next_track(self) -> None:
        await self._cmd(c.CMD_NEXT)

    async def async_media_previous_track(self) -> None:
        await self._cmd(c.CMD_PREV)

    async def async_media_play(self) -> None:
        await self._cmd(c.CMD_PLAY)

    async def async_media_pause(self) -> None:
        await self._cmd(c.CMD_PAUSE)

    async def async_media_stop(self) -> None:
        await self._cmd(c.CMD_STOP)

    async def async_select_source(self, source: str) -> None:
        if source in BUILTIN_SOURCES:
            await self._cmd(BUILTIN_SOURCES[source][1])
            return
        short = self.coordinator.sources.get(source)
        if short is None:
            raise ServiceValidationError(
                translation_domain=c.DOMAIN,
                translation_key="unknown_source",
                translation_placeholders={"source": source},
            )
        await self._call(self.coordinator.api.set_source(self._zone_id, short))
