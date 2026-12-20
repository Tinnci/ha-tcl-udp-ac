"""Select platform for TCL UDP AC."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.restore_state import RestoreEntity

from .config_settings import capabilities_for_entry
from .const import (
    BEEP_POLICIES,
    BEEP_POLICY_ALWAYS_SILENT,
    COMMAND_NOT_SENT_MESSAGE,
    LOGGER,
)
from .entity import TclUdpEntity
from .log_utils import log_info

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import TclUdpDataUpdateCoordinator
    from .data import TclUdpConfigEntry


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: TclUdpConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up select entities for capabilities that expose beep controls."""
    coordinator = entry.runtime_data.coordinator
    capabilities = capabilities_for_entry(coordinator.config_entry)
    if "beep" not in capabilities.switches:
        return
    async_add_entities([TclUdpBeepPolicySelect(coordinator)])


def _device_api(coordinator: TclUdpDataUpdateCoordinator) -> Any:
    """Return the migrated device session or the compatibility client."""
    runtime = coordinator.config_entry.runtime_data
    return getattr(runtime, "session", None) or runtime.client


async def _async_after_command(
    coordinator: TclUdpDataUpdateCoordinator,
    command_id: str | None = None,
    *,
    entity_id: str | None = None,
    context_id: str | None = None,
) -> None:
    """Confirm command application when the coordinator supports it."""
    client = _device_api(coordinator)
    annotate = getattr(client, "annotate_pending_command", None)
    if annotate is not None:
        annotate(command_id, entity_id=entity_id, context_id=context_id)
    confirm = getattr(coordinator, "async_confirm_pending_command", None)
    if confirm is not None:
        if command_id is not None:
            await confirm(command_id=command_id)
        elif (
            getattr(coordinator.config_entry.runtime_data, "session", None) is not None
        ):
            reporter = getattr(
                coordinator, "async_report_command_delivery_failure", None
            )
            if reporter is not None and await reporter(
                entity_id=entity_id,
                context_id=context_id,
            ):
                raise HomeAssistantError(COMMAND_NOT_SENT_MESSAGE)
            await coordinator.async_request_refresh()
        else:
            await confirm()
        return
    await coordinator.async_request_refresh()


class TclUdpBeepPolicySelect(TclUdpEntity, RestoreEntity, SelectEntity):
    """Persistent beep policy selector for TCL air conditioners."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "beep_policy"
    _attr_icon = "mdi:volume-off"
    _attr_options = list(BEEP_POLICIES)  # noqa: RUF012

    def __init__(self, coordinator: TclUdpDataUpdateCoordinator) -> None:
        """Initialize the beep policy selector."""
        super().__init__(coordinator)
        self._attr_unique_id = self._entity_unique_id("beep_policy")

    @property
    def current_option(self) -> str:
        """Return the active beep policy."""
        return self.coordinator.beep_policy

    async def async_added_to_hass(self) -> None:
        """Restore previously selected beep policy and enforce always_silent."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state in BEEP_POLICIES:
            self.coordinator.set_beep_policy(last_state.state)

    async def async_select_option(self, option: str) -> None:
        """Change beep policy and latch beep off when entering always_silent."""
        if option not in BEEP_POLICIES:
            msg = f"Unsupported beep policy option: {option}"
            raise ValueError(msg)

        log_info(
            LOGGER,
            "entity_select_beep_policy",
            entity=self.entity_id,
            option=option,
        )
        self.coordinator.set_beep_policy(option)
        if getattr(self, "hass", None) is not None:
            self.async_write_ha_state()

        if option != BEEP_POLICY_ALWAYS_SILENT:
            return

        client = _device_api(self.coordinator)
        context = getattr(self, "_context", None)
        context_id = getattr(context, "id", None)
        reported = self._reported_state()
        switches = capabilities_for_entry(self.coordinator.config_entry).switches

        if reported.get("beep") is not False:
            command_id = await client.async_set_beep(enabled=False)
            await _async_after_command(
                self.coordinator,
                command_id,
                entity_id=self.entity_id,
                context_id=context_id,
            )

        if (
            "beep_temperature" in switches
            and reported.get("beep_temperature") is True
        ):
            command_id = await client.async_set_feature(
                "beep_temperature", enabled=False
            )
            await _async_after_command(
                self.coordinator,
                command_id,
                entity_id=self.entity_id,
                context_id=context_id,
            )
