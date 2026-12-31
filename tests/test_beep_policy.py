"""Tests for beep policy select entity, inline wire mute, and drift guard."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from tests.ha_stubs import install_homeassistant_stubs
from tests.test_protocol_commands import load_integration_module

install_homeassistant_stubs()

from homeassistant.const import Platform


class _FakeContext:
    def __init__(self, *, context_id: str = "ctx-1", user_id: str | None = None, parent_id: str | None = None) -> None:
        self.id = context_id
        self.user_id = user_id
        self.parent_id = parent_id


class BeepPolicyTests(unittest.TestCase):
    """Verify 3-mode beep policy, inline mute, select restore, and drift guard."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.init_mod = load_integration_module("__init__")
        cls.api_mod = load_integration_module("api")
        cls.bundles_mod = load_integration_module("command_bundles")
        cls.const_mod = load_integration_module("const")
        cls.coord_mod = load_integration_module("coordinator")
        cls.climate_mod = load_integration_module("climate")
        cls.entity_mod = load_integration_module("entity")
        cls.profiles_mod = load_integration_module("protocol_profiles")
        cls.select_mod = load_integration_module("select")
        cls.switch_mod = load_integration_module("switch")

    def test_platform_select_registered_and_unrecorded_attrs(self) -> None:
        self.assertIn(Platform.SELECT, self.init_mod.PLATFORMS)
        self.assertIn("beep_policy", self.entity_mod.TclUdpEntity._unrecorded_attributes)
        self.assertIn(
            "silent_control_supported",
            self.entity_mod.TclUdpEntity._unrecorded_attributes,
        )
        self.assertIn(
            "tsl_query_time",
            self.entity_mod.TclUdpEntity._unrecorded_attributes,
        )

    def test_apply_inline_beep_mute_legacy_and_tsl(self) -> None:
        legacy = self.profiles_mod.Legacy2743138Profile("2743138")
        temp_bundle = legacy.build_temperature_command(25.0, current_mode="cool")
        muted_legacy = legacy.apply_inline_beep_mute(temp_bundle)
        self.assertEqual(muted_legacy.payload["beepEn"], "0")
        self.assertNotIn("beep", muted_legacy.expected_status)
        self.assertNotIn("beepEn", temp_bundle.payload)

        beep_bundle = legacy.build_feature_command("beep", enabled=True)
        self.assertIs(legacy.apply_inline_beep_mute(beep_bundle), beep_bundle)

        tsl = self.profiles_mod.Tsl1112013595NProfile("tid-1")
        tsl_temp = tsl.build_temperature_command(25.5, current_mode="cool")
        muted_tsl = tsl.apply_inline_beep_mute(tsl_temp)
        self.assertEqual(muted_tsl.payload["beepSwitch"], 0)
        self.assertEqual(muted_tsl.payload["beepTempEn"], 0)
        self.assertNotIn("beep", muted_tsl.expected_status)

        tsl_beep = tsl.build_feature_command("beep_temperature", enabled=True)
        self.assertIs(tsl.apply_inline_beep_mute(tsl_beep), tsl_beep)

    def test_coordinator_should_mute_command_policies(self) -> None:
        entry = SimpleNamespace(entry_id="e1", data={}, options={}, domain="tcl_udp_ac", runtime_data=None)
        coord = self.coord_mod.TclUdpDataUpdateCoordinator(
            hass=SimpleNamespace(), logger=MagicMock(), name="tcl_udp_ac", config_entry=entry
        )

        self.assertEqual(coord.beep_policy, "always_on")
        self.assertFalse(coord.should_mute_command(_FakeContext(parent_id="roommind")))

        coord.set_beep_policy("silent_automations")
        self.assertTrue(coord.should_mute_command(_FakeContext(parent_id="roommind", user_id="u1")))
        self.assertTrue(coord.should_mute_command(_FakeContext(user_id=None)))
        self.assertFalse(coord.should_mute_command(_FakeContext(user_id="manual-user", parent_id=None)))
        self.assertFalse(coord.should_mute_command(None))

        coord.set_beep_policy("always_silent")
        self.assertTrue(coord.should_mute_command(_FakeContext(user_id="manual-user")))
        self.assertTrue(coord.should_mute_command(None))

        with self.assertRaises(ValueError):
            coord.set_beep_policy("invalid_mode")

    def test_api_client_async_send_command_bundle_injects_inline_mute(self) -> None:
        async def _run() -> None:
            client = self.api_mod.TclUdpApiClient(
                cloud_tid="tid-legacy",
                cloud_enabled=False,
                cloud_control=False,
            )
            sent_items: list[list[tuple[str, str]]] = []

            async def _fake_send_commands(items):
                sent_items.append(list(items))
                return self.bundles_mod.TransportDelivery(
                    udp=self.bundles_mod.TransportAttempt.ACCEPTED
                )

            client.async_send_commands = _fake_send_commands  # type: ignore[method-assign]
            bundle = client._protocol_profile.build_temperature_command(24.0, current_mode="cool")

            # Policy always_on, outside mute scope -> no BeepEnable injected
            await client.async_send_command_bundle(bundle)
            self.assertNotIn(("BeepEnable", "0"), sent_items[-1])

            # Inside silent_automations mute scope -> BeepEnable=0 injected atomically
            with self.bundles_mod.inline_beep_mute_scope(mute=True):
                await client.async_send_command_bundle(bundle)
            self.assertIn(("BeepEnable", "0"), sent_items[-1])

            # Policy always_silent even without context scope -> BeepEnable=0 injected
            client.set_beep_policy("always_silent")
            await client.async_send_command_bundle(bundle)
            self.assertIn(("BeepEnable", "0"), sent_items[-1])

            # Explicit beep turn-on must NOT be overridden even when always_silent
            beep_on_bundle = client._protocol_profile.build_feature_command("beep", enabled=True)
            await client.async_send_command_bundle(beep_on_bundle)
            self.assertIn(("BeepEnable", "on"), sent_items[-1])
            self.assertNotIn(("BeepEnable", "0"), sent_items[-1])

        asyncio.run(_run())

    def test_climate_dispatch_under_silent_automations_respects_context(self) -> None:
        async def _run() -> None:
            seen_scopes: list[bool] = []
            client = MagicMock()

            async def _fake_set_temp(_temp: float) -> str:
                seen_scopes.append(self.bundles_mod.is_inline_beep_mute_active())
                return "cmd-1"

            client.async_set_temperature = _fake_set_temp
            entry = SimpleNamespace(
                entry_id="e1",
                domain="tcl_udp_ac",
                data={},
                options={},
                runtime_data=SimpleNamespace(session=None, client=client),
            )
            coord = self.coord_mod.TclUdpDataUpdateCoordinator(
                hass=SimpleNamespace(), logger=MagicMock(), name="tcl_udp_ac", config_entry=entry
            )
            coord.data = {"power": True, "mode": "cool", "target_temp": 25.0}
            coord.async_request_refresh = AsyncMock()
            coord.set_beep_policy("silent_automations")

            climate = self.climate_mod.TclUdpClimate(coord)
            climate.entity_id = "climate.test_ac"

            climate._context = _FakeContext(parent_id="roommind", user_id="u1")
            await climate.async_set_temperature(temperature=24.5)
            climate._context = _FakeContext(user_id="human-1", parent_id=None)
            await climate.async_set_temperature(temperature=24.0)

            self.assertEqual(seen_scopes, [True, False])
            self.assertEqual(climate.extra_state_attributes["beep_policy"], "silent_automations")
            self.assertTrue(climate.extra_state_attributes["silent_control_supported"])

        asyncio.run(_run())

    def test_select_entity_restore_and_immediate_mute(self) -> None:
        async def _run() -> None:
            client = MagicMock()
            client.async_set_beep = AsyncMock(return_value="cmd-beep")
            client.async_set_feature = AsyncMock(return_value="cmd-temp-beep")
            client.set_beep_policy = MagicMock()
            runtime = SimpleNamespace(session=None, client=client)
            entry = SimpleNamespace(
                entry_id="e2",
                domain="tcl_udp_ac",
                data={"cloud_product_key": "1112013595N"},
                options={},
                runtime_data=runtime,
            )
            coord = self.coord_mod.TclUdpDataUpdateCoordinator(
                hass=SimpleNamespace(), logger=MagicMock(), name="tcl_udp_ac", config_entry=entry
            )
            coord.data = {"beep": True, "beep_temperature": True}
            coord.async_request_refresh = AsyncMock()
            coord.async_confirm_pending_command = None

            sel = self.select_mod.TclUdpBeepPolicySelect(coord)
            sel.entity_id = "select.test_ac_beep_policy"
            sel.async_write_ha_state = MagicMock()
            sel.async_get_last_state = AsyncMock(return_value=SimpleNamespace(state="silent_automations"))
            await sel.async_added_to_hass()
            self.assertEqual(sel.current_option, "silent_automations")
            client.set_beep_policy.assert_called_with("silent_automations")

            # Selecting always_silent while beep=True and beep_temperature=True mutes both immediately
            await sel.async_select_option("always_silent")
            self.assertEqual(sel.current_option, "always_silent")
            client.async_set_beep.assert_awaited_once_with(enabled=False)
            client.async_set_feature.assert_awaited_once_with("beep_temperature", enabled=False)

            # Selecting always_silent again when already muted avoids redundant packets
            client.async_set_beep.reset_mock()
            client.async_set_feature.reset_mock()
            coord.data = {"beep": False, "beep_temperature": False}
            await sel.async_select_option("always_silent")
            client.async_set_beep.assert_not_awaited()
            client.async_set_feature.assert_not_awaited()

        asyncio.run(_run())

    def test_drift_guard_triggers_once_within_cooldown(self) -> None:
        async def _run() -> None:
            client = MagicMock()
            client.async_set_beep = AsyncMock(return_value=None)
            client.async_set_feature = AsyncMock(return_value=None)
            client.set_beep_policy = MagicMock()
            entry = SimpleNamespace(
                entry_id="e3",
                domain="tcl_udp_ac",
                data={"cloud_product_key": "1112013595N"},
                options={},
                runtime_data=SimpleNamespace(session=None, client=client),
            )
            created_tasks: list[asyncio.Task[None]] = []
            hass = SimpleNamespace(
                async_create_task=lambda coro: created_tasks.append(asyncio.create_task(coro)) or created_tasks[-1]
            )
            coord = self.coord_mod.TclUdpDataUpdateCoordinator(
                hass=hass, logger=MagicMock(), name="tcl_udp_ac", config_entry=entry
            )
            coord.async_set_updated_data = MagicMock()
            coord.set_beep_policy("always_silent")

            clock = 100.0
            with patch.object(self.coord_mod.time, "monotonic", side_effect=lambda: clock):
                await coord.async_handle_status_update({"beep": True, "beep_temperature": True})
                self.assertEqual(len(created_tasks), 1)
                await created_tasks[-1]
                client.async_set_beep.assert_awaited_once_with(enabled=False)
                client.async_set_feature.assert_awaited_once_with("beep_temperature", enabled=False)

                # Within 120s cooldown -> suppressed
                clock = 130.0
                await coord.async_handle_status_update({"beep": True, "beep_temperature": False})
                self.assertEqual(len(created_tasks), 1)

                # Past 120s cooldown -> fires again
                clock = 250.0
                await coord.async_handle_status_update({"beep": True, "beep_temperature": False})
                self.assertEqual(len(created_tasks), 2)
                await created_tasks[-1]
                self.assertEqual(client.async_set_beep.await_count, 2)

        asyncio.run(_run())

    def test_drift_guard_skips_when_power_is_off(self) -> None:
        async def _run() -> None:
            client = MagicMock()
            client.async_set_beep = AsyncMock(return_value=None)
            client.async_set_feature = AsyncMock(return_value=None)
            client.set_beep_policy = MagicMock()
            entry = SimpleNamespace(
                entry_id="e4",
                domain="tcl_udp_ac",
                data={"cloud_product_key": "d5Vvdz7VpPWEXmcm"},
                options={},
                runtime_data=SimpleNamespace(session=None, client=client),
            )
            created_tasks: list[asyncio.Task[None]] = []
            hass = SimpleNamespace(
                async_create_task=lambda coro: created_tasks.append(asyncio.create_task(coro)) or created_tasks[-1]
            )
            coord = self.coord_mod.TclUdpDataUpdateCoordinator(
                hass=hass, logger=MagicMock(), name="tcl_udp_ac", config_entry=entry
            )
            coord.async_set_updated_data = MagicMock()
            coord.set_beep_policy("always_silent")

            await coord.async_handle_status_update({"power": False, "beep": True})
            self.assertEqual(len(created_tasks), 0)
            client.async_set_beep.assert_not_awaited()

        asyncio.run(_run())
