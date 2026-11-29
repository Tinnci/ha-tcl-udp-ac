"""
Small Home Assistant stubs for unit tests.

These stubs are intentionally minimal. They let tests import the custom
integration entity modules without requiring Home Assistant as a test
dependency.
"""

from __future__ import annotations

import enum
import sys
import types


class _UnitOfTemperature(enum.StrEnum):
    CELSIUS = "°C"
    FAHRENHEIT = "°F"


class _StubClimateEntity:
    entity_id = "climate.tcl_air_conditioner"
    _attr_native_temperature_unit = _UnitOfTemperature.CELSIUS
    _attr_native_current_temperature = None
    _attr_native_target_temperature = None

    @property
    def native_temperature_unit(self):
        return self._attr_native_temperature_unit

    @property
    def temperature_unit(self):
        return self.native_temperature_unit

    @property
    def native_current_temperature(self):
        return self._attr_native_current_temperature

    @property
    def current_temperature(self):
        return self.native_current_temperature

    @property
    def native_target_temperature(self):
        return self._attr_native_target_temperature

    @property
    def target_temperature(self):
        return self.native_target_temperature


def install_homeassistant_stubs() -> None:
    """Install minimal Home Assistant modules into sys.modules."""
    if "homeassistant" in sys.modules:
        return

    ha = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    climate = types.ModuleType("homeassistant.components.climate")
    sensor = types.ModuleType("homeassistant.components.sensor")
    binary_sensor = types.ModuleType("homeassistant.components.binary_sensor")
    number = types.ModuleType("homeassistant.components.number")
    select = types.ModuleType("homeassistant.components.select")
    switch = types.ModuleType("homeassistant.components.switch")
    diagnostics = types.ModuleType("homeassistant.components.diagnostics")
    config_entries = types.ModuleType("homeassistant.config_entries")
    const = types.ModuleType("homeassistant.const")
    core = types.ModuleType("homeassistant.core")
    exceptions = types.ModuleType("homeassistant.exceptions")
    helpers = types.ModuleType("homeassistant.helpers")
    aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")
    issue_registry = types.ModuleType("homeassistant.helpers.issue_registry")
    entity = types.ModuleType("homeassistant.helpers.entity")
    event = types.ModuleType("homeassistant.helpers.event")
    restore_state = types.ModuleType("homeassistant.helpers.restore_state")
    loader = types.ModuleType("homeassistant.loader")

    def _async_redact_data(value, keys):
        if isinstance(value, dict):
            return {
                key: "**REDACTED**" if key in keys else _async_redact_data(item, keys)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [_async_redact_data(item, keys) for item in value]
        return value

    class HVACMode(enum.StrEnum):
        OFF = "off"
        AUTO = "auto"
        COOL = "cool"
        DRY = "dry"
        FAN_ONLY = "fan_only"
        HEAT = "heat"

    class HVACAction(enum.StrEnum):
        OFF = "off"
        IDLE = "idle"
        COOLING = "cooling"
        HEATING = "heating"
        DRYING = "drying"
        FAN = "fan"

    class ClimateEntityFeature(enum.IntFlag):
        TARGET_TEMPERATURE = 1
        TURN_ON = 2
        TURN_OFF = 4
        FAN_MODE = 8
        SWING_MODE = 16

    class UnitOfEnergy(enum.StrEnum):
        KILO_WATT_HOUR = "kWh"

    class UnitOfTime(enum.StrEnum):
        HOURS = "h"

    class Platform(enum.StrEnum):
        BINARY_SENSOR = "binary_sensor"
        CLIMATE = "climate"
        NUMBER = "number"
        SELECT = "select"
        SWITCH = "switch"
        SENSOR = "sensor"

    class EntityCategory(enum.StrEnum):
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    class SensorEntity:
        entity_id = "sensor.tcl_ac_outdoor_temperature"

    class SwitchEntity:
        entity_id = "switch.tcl_ac_power"

    class CoordinatorEntity:
        @classmethod
        def __class_getitem__(cls, _item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

        async def async_added_to_hass(self):
            pass

        async def async_will_remove_from_hass(self):
            pass

    class DataUpdateCoordinator:
        def __init__(self, **kwargs):
            self.hass = kwargs.get("hass")
            self.config_entry = kwargs.get("config_entry")
            self.data = None

        async def async_config_entry_first_refresh(self):
            self.data = await self._async_update_data()

        async def async_request_refresh(self):
            self.data = await self._async_update_data()

        def async_set_updated_data(self, data):
            self.data = data

    class UpdateFailed(Exception):
        pass

    class ConfigEntryNotReady(Exception):
        pass

    class ConfigEntryAuthFailed(Exception):
        pass

    class HomeAssistantError(Exception):
        pass

    class IssueSeverity(enum.StrEnum):
        ERROR = "error"
        WARNING = "warning"

    class ConfigFlow:
        def __init_subclass__(cls, **_kwargs):
            super().__init_subclass__()

        async def async_set_unique_id(self, unique_id):
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self):
            return None

        def async_show_form(self, **kwargs):
            return {"type": "form", **kwargs}

        def async_show_menu(self, **kwargs):
            return {"type": "menu", **kwargs}

        def async_abort(self, **kwargs):
            return {"type": "abort", **kwargs}

        def async_create_entry(self, **kwargs):
            return {"type": "create_entry", **kwargs}

    class OptionsFlow:
        @property
        def config_entry(self):
            return getattr(self, "_config_entry", None)

        def async_show_form(self, **kwargs):
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs):
            return {"type": "create_entry", **kwargs}

    class SensorDeviceClass(enum.StrEnum):
        TEMPERATURE = "temperature"
        ENERGY = "energy"
        DURATION = "duration"
        VOLTAGE = "voltage"
        CURRENT = "current"
        POWER = "power"
        FREQUENCY = "frequency"
        TIMESTAMP = "timestamp"

    class SensorStateClass(enum.StrEnum):
        MEASUREMENT = "measurement"
        TOTAL = "total"

    class BinarySensorDeviceClass(enum.StrEnum):
        PROBLEM = "problem"

    class BinarySensorEntity:
        entity_id = "binary_sensor.tcl_ac_diagnostic"

    class NumberEntity:
        entity_id = "number.tcl_ac_control"

    class SelectEntity:
        entity_id = "select.tcl_ac_beep_policy"
        available = True
        state_attributes = None
        extra_state_attributes = None

        @property
        def state(self):
            return getattr(self, "current_option", None)

    class RestoreEntity:
        async def async_get_last_state(self):
            return None

    class DeviceInfo(dict):
        pass

    climate.FAN_AUTO = "auto"
    climate.FAN_HIGH = "high"
    climate.FAN_LOW = "low"
    climate.FAN_MEDIUM = "medium"
    climate.SWING_BOTH = "both"
    climate.SWING_HORIZONTAL = "horizontal"
    climate.SWING_OFF = "off"
    climate.SWING_VERTICAL = "vertical"
    climate.ClimateEntity = _StubClimateEntity
    climate.ClimateEntityFeature = ClimateEntityFeature
    climate.HVACAction = HVACAction
    climate.HVACMode = HVACMode

    sensor.SensorDeviceClass = SensorDeviceClass
    sensor.SensorEntity = SensorEntity
    sensor.SensorStateClass = SensorStateClass

    switch.SwitchEntity = SwitchEntity
    binary_sensor.BinarySensorDeviceClass = BinarySensorDeviceClass
    binary_sensor.BinarySensorEntity = BinarySensorEntity
    number.NumberEntity = NumberEntity
    select.SelectEntity = SelectEntity
    restore_state.RestoreEntity = RestoreEntity

    const.ATTR_TEMPERATURE = "temperature"
    const.Platform = Platform
    const.UnitOfEnergy = UnitOfEnergy
    const.UnitOfTemperature = _UnitOfTemperature
    const.UnitOfTime = UnitOfTime

    config_entries.ConfigEntry = object
    config_entries.ConfigFlow = ConfigFlow
    config_entries.OptionsFlow = OptionsFlow
    config_entries.ConfigFlowResult = dict
    core.callback = lambda func: func
    event.async_call_later = lambda *_args: lambda: None
    core.HomeAssistant = object
    exceptions.ConfigEntryNotReady = ConfigEntryNotReady
    exceptions.ConfigEntryAuthFailed = ConfigEntryAuthFailed
    exceptions.HomeAssistantError = HomeAssistantError
    aiohttp_client.async_get_clientsession = lambda _hass: None
    entity.EntityCategory = EntityCategory
    device_registry.DeviceInfo = DeviceInfo
    issue_registry.IssueSeverity = IssueSeverity
    issue_registry.async_create_issue = lambda *_args, **_kwargs: None
    issue_registry.async_delete_issue = lambda *_args, **_kwargs: None
    diagnostics.async_redact_data = _async_redact_data
    update_coordinator.DataUpdateCoordinator = DataUpdateCoordinator
    update_coordinator.CoordinatorEntity = CoordinatorEntity
    update_coordinator.UpdateFailed = UpdateFailed
    loader.async_get_loaded_integration = lambda _hass, _domain: None

    sys.modules["homeassistant"] = ha
    sys.modules["homeassistant.helpers.event"] = event
    sys.modules["homeassistant.components"] = components
    sys.modules["homeassistant.components.climate"] = climate
    sys.modules["homeassistant.components.binary_sensor"] = binary_sensor
    sys.modules["homeassistant.components.number"] = number
    sys.modules["homeassistant.components.select"] = select
    sys.modules["homeassistant.components.sensor"] = sensor
    sys.modules["homeassistant.components.switch"] = switch
    sys.modules["homeassistant.components.diagnostics"] = diagnostics
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.const"] = const
    sys.modules["homeassistant.core"] = core
    sys.modules["homeassistant.exceptions"] = exceptions
    sys.modules["homeassistant.helpers"] = helpers
    sys.modules["homeassistant.helpers.aiohttp_client"] = aiohttp_client
    sys.modules["homeassistant.helpers.device_registry"] = device_registry
    sys.modules["homeassistant.helpers.issue_registry"] = issue_registry
    sys.modules["homeassistant.helpers.update_coordinator"] = update_coordinator
    sys.modules["homeassistant.helpers.entity"] = entity
    sys.modules["homeassistant.helpers.restore_state"] = restore_state
    sys.modules["homeassistant.loader"] = loader
