"""Tests for channel_volume module."""

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.denon_marantz_avr.channel_volume import (
    ChannelVolumeNumber,
    db_to_protocol,
    protocol_to_db,
)

try:
    from denonavr.const import POWER_ON
except ImportError:
    POWER_ON = "ON"


# ---------------------------------------------------------------------------
# protocol_to_db
# ---------------------------------------------------------------------------


class TestProtocolToDb:
    @pytest.mark.parametrize(
        ("protocol_value", "expected"),
        [
            ("50", 0.0),
            ("53", 3.0),
            ("535", 3.5),
            ("38", -12.0),
            ("62", 12.0),
            ("49", -1.0),
            ("495", -0.5),
            ("505", 0.5),
            ("51", 1.0),
        ],
    )
    def test_known_values(self, protocol_value, expected):
        assert protocol_to_db(protocol_value) == expected

    def test_strips_whitespace(self):
        assert protocol_to_db("  53  ") == 3.0

    def test_custom_offset(self):
        assert protocol_to_db("30", offset=30) == 0.0


# ---------------------------------------------------------------------------
# db_to_protocol
# ---------------------------------------------------------------------------


class TestDbToProtocol:
    @pytest.mark.parametrize(
        ("db_value", "expected"),
        [
            (0.0, "50"),
            (3.0, "53"),
            (3.5, "535"),
            (-12.0, "38"),
            (12.0, "62"),
            (-1.0, "49"),
            (-0.5, "495"),
            (0.5, "505"),
            (1.0, "51"),
        ],
    )
    def test_known_values(self, db_value, expected):
        assert db_to_protocol(db_value) == expected

    def test_custom_offset(self):
        assert db_to_protocol(0.0, offset=100) == "100"


# ---------------------------------------------------------------------------
# Roundtrip
# ---------------------------------------------------------------------------


class TestRoundtrip:
    @pytest.mark.parametrize(
        "db_value",
        [v / 2 for v in range(-24, 25)],  # -12.0 to +12.0 in 0.5 steps
    )
    def test_roundtrip(self, db_value):
        assert protocol_to_db(db_to_protocol(db_value)) == db_value


# ---------------------------------------------------------------------------
# ChannelVolumeManager._cv_callback
# ---------------------------------------------------------------------------


class TestCvCallback:
    def test_pending_counter_blocks_update(self, manager_with_entities):
        manager, entities = manager_with_entities
        manager.pending_counters["FL"] = 1

        manager._cv_callback("Main", "CV", "FL 53")

        entities["FL"].async_write_ha_state.assert_not_called()
        assert manager.pending_counters["FL"] == 0

    def test_counter_decremented_once(self, manager_with_entities):
        manager, entities = manager_with_entities
        manager.pending_counters["FL"] = 2

        manager._cv_callback("Main", "CV", "FL 53")
        assert manager.pending_counters["FL"] == 1
        entities["FL"].async_write_ha_state.assert_not_called()

        manager._cv_callback("Main", "CV", "FL 53")
        assert manager.pending_counters["FL"] == 0
        entities["FL"].async_write_ha_state.assert_not_called()

        # Third event goes through
        manager._cv_callback("Main", "CV", "FL 53")
        entities["FL"].async_write_ha_state.assert_called_once()

    def test_channel_specific_counters(self, manager_with_entities):
        manager, entities = manager_with_entities
        manager.pending_counters["FL"] = 1
        manager.pending_counters["FR"] = 0

        manager._cv_callback("Main", "CV", "FL 53")
        manager._cv_callback("Main", "CV", "FR 53")

        entities["FL"].async_write_ha_state.assert_not_called()
        entities["FR"].async_write_ha_state.assert_called_once()

    def test_wrong_zone_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Zone2", "CV", "FL 53")

        for entity in entities.values():
            entity.async_write_ha_state.assert_not_called()

    def test_all_zones_accepted(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("ALL_ZONES", "CV", "FL 53")

        entities["FL"].async_write_ha_state.assert_called_once()
        assert manager.channel_volumes["FL"] == 3.0

    def test_end_parameter_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Main", "CV", "END")

        for entity in entities.values():
            entity.async_write_ha_state.assert_not_called()

    def test_empty_parameter_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Main", "CV", "  ")

        for entity in entities.values():
            entity.async_write_ha_state.assert_not_called()

    def test_malformed_parameter_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Main", "CV", "FL")  # Missing value

        for entity in entities.values():
            entity.async_write_ha_state.assert_not_called()

    def test_unknown_channel_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Main", "CV", "XX 50")

        for entity in entities.values():
            entity.async_write_ha_state.assert_not_called()

    @pytest.mark.parametrize("code", ["SB", "SBL", "SBR", "FHL", "FHR", "TML"])
    def test_extra_channel_tracked_without_warning(
        self, manager_with_entities, caplog, code
    ):
        manager, entities = manager_with_entities

        with caplog.at_level(logging.DEBUG):
            manager._cv_callback("Main", "CV", f"{code} 535")

        assert manager.channel_volumes[code] == 3.5
        entities[code].async_write_ha_state.assert_called_once()
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]

    def test_disabled_entity_not_written(self, manager_with_entities):
        manager, entities = manager_with_entities
        # An entity disabled in the registry is never added: it has no hass.
        entities["TML"].hass = None

        manager._cv_callback("Main", "CV", "TML 50")

        assert manager.channel_volumes["TML"] == 0.0
        entities["TML"].async_write_ha_state.assert_not_called()

    def test_unknown_channel_warned_once(self, manager_with_entities, caplog):
        manager, _ = manager_with_entities

        with caplog.at_level(logging.DEBUG):
            manager._cv_callback("Main", "CV", "XX 50")
            manager._cv_callback("Main", "CV", "XX 50")
            manager._cv_callback("Main", "CV", "YY 50")

        warnings = [
            r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING
        ]
        assert len(warnings) == 2
        assert "XX" in warnings[0]
        assert "YY" in warnings[1]

    def test_half_db_value_parsed(self, manager_with_entities):
        manager, entities = manager_with_entities

        manager._cv_callback("Main", "CV", "FL 535")

        assert manager.channel_volumes["FL"] == 3.5
        entities["FL"].async_write_ha_state.assert_called_once()

    def test_volume_state_updated(self, manager_with_entities):
        manager, _ = manager_with_entities

        manager._cv_callback("Main", "CV", "FR 495")

        assert manager.channel_volumes["FR"] == -0.5

    def test_zone2_manager_accepts_zone2(self, manager_zone2):
        entity = MagicMock()
        entity.async_write_ha_state = MagicMock()
        manager_zone2.entities["FL"] = entity

        manager_zone2._cv_callback("Zone2", "CV", "FL 53")

        entity.async_write_ha_state.assert_called_once()
        assert manager_zone2.channel_volumes["FL"] == 3.0

    def test_zone2_manager_ignores_main(self, manager_zone2):
        entity = MagicMock()
        entity.async_write_ha_state = MagicMock()
        manager_zone2.entities["FL"] = entity

        manager_zone2._cv_callback("Main", "CV", "FL 53")

        entity.async_write_ha_state.assert_not_called()


# ---------------------------------------------------------------------------
# ChannelVolumeManager._power_callback
# ---------------------------------------------------------------------------


class TestPowerCallback:
    def test_power_change_triggers_entity_update(
        self, manager_with_entities, mock_receiver
    ):
        manager, entities = manager_with_entities
        mock_receiver.power = "STANDBY"
        manager._last_power_state = POWER_ON

        manager._power_callback("Main", "ZM", "STANDBY")

        for entity in entities.values():
            entity.async_schedule_update_ha_state.assert_called_once_with(
                force_refresh=True
            )

    def test_no_change_no_update(self, manager_with_entities, mock_receiver):
        manager, entities = manager_with_entities
        mock_receiver.power = POWER_ON
        manager._last_power_state = POWER_ON

        manager._power_callback("Main", "ZM", POWER_ON)

        for entity in entities.values():
            entity.async_schedule_update_ha_state.assert_not_called()

    def test_power_state_stored(self, manager, mock_receiver):
        mock_receiver.power = "STANDBY"
        manager._last_power_state = POWER_ON

        manager._power_callback("Main", "ZM", "STANDBY")

        assert manager._last_power_state == "STANDBY"

    def test_wrong_zone_ignored(self, manager_with_entities):
        manager, entities = manager_with_entities
        manager._last_power_state = POWER_ON

        manager._power_callback("Zone2", "Z2", "STANDBY")

        for entity in entities.values():
            entity.async_schedule_update_ha_state.assert_not_called()


# ---------------------------------------------------------------------------
# ChannelVolumeNumber.available
# ---------------------------------------------------------------------------


class TestChannelVolumeNumberAvailable:
    def test_available_all_conditions_met(self, channel_entity, manager):
        manager.receiver_available = True
        manager.receiver.power = POWER_ON
        manager.channel_volumes["FL"] = 0.0

        assert channel_entity.available is True

    def test_unavailable_receiver_down(self, channel_entity, manager):
        manager.receiver_available = False
        manager.receiver.power = POWER_ON
        manager.channel_volumes["FL"] = 0.0

        assert channel_entity.available is False

    def test_unavailable_powered_off(self, channel_entity, manager):
        manager.receiver_available = True
        manager.receiver.power = "STANDBY"
        manager.channel_volumes["FL"] = 0.0

        assert channel_entity.available is False

    def test_unavailable_no_value(self, channel_entity, manager):
        manager.receiver_available = True
        manager.receiver.power = POWER_ON
        manager.channel_volumes["FL"] = None

        assert channel_entity.available is False


# ---------------------------------------------------------------------------
# ChannelVolumeNumber.native_value
# ---------------------------------------------------------------------------


class TestChannelVolumeNumberNativeValue:
    def test_returns_current_value(self, channel_entity, manager):
        manager.channel_volumes["FL"] = 3.5
        assert channel_entity.native_value == 3.5

    def test_returns_none_when_not_set(self, channel_entity, manager):
        manager.channel_volumes["FL"] = None
        assert channel_entity.native_value is None

    def test_returns_zero(self, channel_entity, manager):
        manager.channel_volumes["FL"] = 0.0
        assert channel_entity.native_value == 0.0


# ---------------------------------------------------------------------------
# ChannelVolumeNumber properties
# ---------------------------------------------------------------------------


class TestChannelVolumeNumberProperties:
    def test_min_value(self, channel_entity):
        assert channel_entity.native_min_value == -12.0

    def test_max_value(self, channel_entity):
        assert channel_entity.native_max_value == 12.0

    def test_step(self, channel_entity):
        assert channel_entity.native_step == 0.5

    def test_unit(self, channel_entity):
        assert channel_entity.native_unit_of_measurement == "dB"

    def test_icon_speaker(self, channel_entity):
        assert channel_entity._attr_icon == "mdi:speaker"

    def test_icon_subwoofer(self, manager):
        sw_entity = ChannelVolumeNumber(
            manager=manager,
            channel="SW",
            zone="Main",
            device_info={},
            unique_id_base="test-serial",
            device_name="Test Device",
        )
        # Documents current (possibly surprising) icon choice for subwoofer
        assert sw_entity._attr_icon == "mdi:smoke-detector"

    @pytest.mark.parametrize(
        ("channel", "enabled"),
        [
            ("FL", True),
            ("C", True),
            ("SW", True),
            ("SW2", False),
            ("SB", False),
            ("TML", False),
        ],
    )
    def test_enabled_by_default(self, manager, channel, enabled):
        entity = ChannelVolumeNumber(
            manager=manager,
            channel=channel,
            zone="Main",
            device_info={},
            unique_id_base="test-serial",
            device_name="Test Device",
        )
        assert entity._attr_entity_registry_enabled_default is enabled

    def test_name_extra_channel(self, manager):
        entity = ChannelVolumeNumber(
            manager=manager,
            channel="TMR",
            zone="Main",
            device_info={},
            unique_id_base="test-serial",
            device_name="Test Device",
        )
        assert entity._attr_name == "Test Device Top Middle Right Volume"
        assert entity._attr_unique_id == "test-serial_top_middle_right_volume"

    def test_name_main_zone(self, channel_entity):
        assert channel_entity._attr_name == "Test Device Front Left Volume"

    def test_name_zone2(self, manager_zone2):
        entity = ChannelVolumeNumber(
            manager=manager_zone2,
            channel="FL",
            zone="Zone2",
            device_info={},
            unique_id_base="test-serial",
            device_name="Test Device",
        )
        assert entity._attr_name == "Test Device Zone2 Front Left Volume"

    def test_unique_id_main_zone(self, channel_entity):
        assert channel_entity._attr_unique_id == "test-serial_front_left_volume"

    def test_unique_id_zone2(self, manager_zone2):
        entity = ChannelVolumeNumber(
            manager=manager_zone2,
            channel="FL",
            zone="Zone2",
            device_info={},
            unique_id_base="test-serial",
            device_name="Test Device",
        )
        assert entity._attr_unique_id == "test-serial_zone2_front_left_volume"


# ---------------------------------------------------------------------------
# async_send_cv_command
# ---------------------------------------------------------------------------


class TestSendCvCommand:
    """CV commands go through the library's telnet link, never a 2nd socket."""

    @staticmethod
    def _wire(receiver):
        receiver.async_send_telnet_commands = AsyncMock()
        receiver.async_get_command = AsyncMock()

    async def test_counter_incremented_on_success(self, manager, mock_receiver):
        self._wire(mock_receiver)
        await manager.async_send_cv_command("FL", 3.0)
        assert manager.pending_counters["FL"] == 1

    async def test_main_zone_command_format(self, manager, mock_receiver):
        self._wire(mock_receiver)
        await manager.async_send_cv_command("FL", 3.0)
        mock_receiver.async_send_telnet_commands.assert_awaited_once_with("CVFL 53")

    async def test_zone2_command_format(self, manager_zone2, mock_receiver):
        self._wire(mock_receiver)
        await manager_zone2.async_send_cv_command("FL", 3.0)
        mock_receiver.async_send_telnet_commands.assert_awaited_once_with("Z2CVFL 53")

    async def test_half_db_command_format(self, manager, mock_receiver):
        self._wire(mock_receiver)
        await manager.async_send_cv_command("FL", 3.5)
        mock_receiver.async_send_telnet_commands.assert_awaited_once_with("CVFL 535")

    async def test_never_opens_a_second_telnet_connection(self, manager, mock_receiver):
        self._wire(mock_receiver)
        with patch("asyncio.open_connection", new=AsyncMock()) as opened:
            await manager.async_send_cv_command("FL", 3.0)
        opened.assert_not_called()

    async def test_http_fallback_when_telnet_down(self, manager, mock_receiver):
        self._wire(mock_receiver)
        mock_receiver.telnet_healthy = False
        await manager.async_send_cv_command("FL", 3.0)
        mock_receiver.async_send_telnet_commands.assert_not_awaited()
        mock_receiver.async_get_command.assert_awaited_once_with(
            "/goform/formiPhoneAppDirect.xml?CVFL%2053"
        )
        # No telnet echo is expected, so nothing is pending.
        assert manager.pending_counters["FL"] == 0

    async def test_counter_decremented_on_os_error(self, manager, mock_receiver):
        self._wire(mock_receiver)
        mock_receiver.async_send_telnet_commands.side_effect = OSError("down")
        await manager.async_send_cv_command("FL", 3.0)
        assert manager.pending_counters["FL"] == 0

    async def test_counter_decremented_on_timeout(self, manager, mock_receiver):
        self._wire(mock_receiver)
        mock_receiver.async_send_telnet_commands.side_effect = TimeoutError
        await manager.async_send_cv_command("FL", 3.0)
        assert manager.pending_counters["FL"] == 0


class TestInitialQuery:
    async def test_query_goes_through_library_telnet(self, manager, mock_receiver):
        mock_receiver.async_send_telnet_commands = AsyncMock()
        with patch("asyncio.open_connection", new=AsyncMock()) as opened:
            await manager._query_initial_values()
        mock_receiver.async_send_telnet_commands.assert_awaited_once_with("CV?")
        opened.assert_not_called()

    async def test_short_lived_connection_is_closed(self, manager, mock_receiver):
        mock_receiver.telnet_connected = False
        reader = MagicMock()
        reader.read = AsyncMock(return_value=b"CVFL 50\rCVFR 535\rCVC 48\r")
        writer = MagicMock()
        writer.drain = AsyncMock()
        writer.wait_closed = AsyncMock()
        with patch(
            "asyncio.open_connection", new=AsyncMock(return_value=(reader, writer))
        ):
            await manager._query_initial_values()
        writer.write.assert_called_once_with(b"CV?\r")
        writer.close.assert_called_once()
        assert manager.channel_volumes["FL"] == 0.0
        assert manager.channel_volumes["FR"] == 3.5
        assert manager.channel_volumes["C"] == -2.0


class TestLayoutRequery:
    """Levels are re-asked when the sound mode / speaker preset changes."""

    def test_sound_mode_change_schedules_one_requery(self, manager):
        manager._layout_callback("Main", "MS", "STEREO")
        manager._layout_callback("Main", "MS", "DTS NEURAL:X")
        assert manager.hass.loop.call_later.call_count == 2

    def test_repeated_same_value_is_ignored(self, manager):
        manager._layout_callback("Main", "MS", "DTS NEURAL:X")
        manager._layout_callback("Main", "MS", "DTS NEURAL:X")
        assert manager.hass.loop.call_later.call_count == 1

    def test_pending_requery_is_coalesced(self, manager):
        manager._layout_callback("Main", "MS", "STEREO")
        first = manager._requery_handle
        manager._layout_callback("Main", "SP", "PR 2")
        first.cancel.assert_called_once()

    def test_other_zone_sound_mode_ignored(self, manager_zone2):
        manager_zone2._layout_callback("Main", "MS", "STEREO")
        manager_zone2.hass.loop.call_later.assert_not_called()

    async def test_requery_sends_cv_query_over_telnet(self, manager, mock_receiver):
        mock_receiver.async_send_telnet_commands = AsyncMock()
        with patch("asyncio.open_connection", new=AsyncMock()) as opened:
            await manager._async_requery_levels()
        mock_receiver.async_send_telnet_commands.assert_awaited_once_with("CV?")
        opened.assert_not_called()

    async def test_no_requery_without_telnet(self, manager, mock_receiver):
        mock_receiver.async_send_telnet_commands = AsyncMock()
        mock_receiver.telnet_healthy = False
        await manager._async_requery_levels()
        mock_receiver.async_send_telnet_commands.assert_not_awaited()

    def test_power_on_schedules_requery(self, manager, mock_receiver):
        manager._last_power_state = "STANDBY"
        mock_receiver.power = "ON"
        manager._power_callback("Main", "ZM", "ON")
        manager.hass.loop.call_later.assert_called_once()


class TestRequeryPrunesUnusedChannels:
    """Channels not reported after a re-query become unavailable again."""

    @staticmethod
    def _answer(manager, *lines):
        async def send(_command):
            for line in lines:
                manager._cv_callback("Main", "CV", line)

        return send

    async def test_back_to_stereo_drops_center_and_surrounds(
        self, manager_with_entities, mock_receiver
    ):
        manager, entities = manager_with_entities
        for channel in ("FL", "FR", "C", "SL", "SR"):
            manager.channel_volumes[channel] = 0.0
        mock_receiver.async_send_telnet_commands = AsyncMock(
            side_effect=self._answer(manager, "FL 50", "FR 50")
        )
        with patch(
            "custom_components.denon_marantz_avr.channel_volume.asyncio.sleep",
            new=AsyncMock(),
        ):
            await manager._async_requery_levels()
        assert manager.channel_volumes["FL"] == 0.0
        assert manager.channel_volumes["FR"] == 0.0
        for channel in ("C", "SL", "SR"):
            assert manager.channel_volumes[channel] is None
            entities[channel].async_write_ha_state.assert_called()

    async def test_no_answer_keeps_levels(self, manager, mock_receiver):
        manager.channel_volumes["C"] = 3.0
        mock_receiver.async_send_telnet_commands = AsyncMock()
        with patch(
            "custom_components.denon_marantz_avr.channel_volume.asyncio.sleep",
            new=AsyncMock(),
        ):
            await manager._async_requery_levels()
        assert manager.channel_volumes["C"] == 3.0
