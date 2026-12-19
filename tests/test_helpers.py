"""Tests for helper utilities covering optimistic overlay behavior."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.airzoneclouddaikin import helpers
from custom_components.airzoneclouddaikin.helpers import (
    acquire_device_lock,
    async_auto_exit_sleep_if_needed,
    build_device_info,
    optimistic_get,
    optimistic_invalidate,
    optimistic_set,
    parse_float,
)
from tests.runtime_fixtures import install_runtime, retire_runtime, runtime_for


def test_optimistic_overlay_value_before_expiration(hass: HomeAssistant) -> None:
    """Overlay reads should return the optimistic value prior to expiring."""
    install_runtime(hass, "entry", {})
    optimistic_set(hass, "entry", "device", "temp", 23, ttl=5)

    result = optimistic_get(hass, "entry", "device", "temp", backend_value=18)

    assert result == 23


def test_optimistic_overlay_expires_after_ttl(hass: HomeAssistant) -> None:
    """Overlay should fall back to backend once the TTL has elapsed."""
    install_runtime(hass, "entry", {})
    optimistic_set(hass, "entry", "device", "temp", 22, ttl=0)

    result = optimistic_get(hass, "entry", "device", "temp", backend_value=17)

    assert result == 17
    optimistic_bucket = runtime_for(hass, "entry").state.get("optimistic", {})
    assert "device" not in optimistic_bucket


def test_optimistic_overlay_invalidate_removes_value(hass: HomeAssistant) -> None:
    """Explicit invalidation should clear overlays immediately."""
    install_runtime(hass, "entry", {})
    optimistic_set(hass, "entry", "device", "mode", "cool", ttl=5)
    optimistic_invalidate(hass, "entry", "device", "mode")

    result = optimistic_get(hass, "entry", "device", "mode", backend_value="auto")

    assert result == "auto"


def test_optimistic_overlay_malformed_expiration(hass: HomeAssistant) -> None:
    """Malformed overlay metadata should fall back to the backend and self-heal."""
    install_runtime(hass, "entry", {})
    optimistic_set(hass, "entry", "device", "temp", 21, ttl=5)

    optimistic_bucket = runtime_for(hass, "entry").state.setdefault("optimistic", {})
    overlay = optimistic_bucket.setdefault("device", {}).setdefault("temp", {})
    overlay["expires"] = "bad"

    result = optimistic_get(hass, "entry", "device", "temp", backend_value=19)

    assert result == 19
    optimistic_bucket = runtime_for(hass, "entry").state.get("optimistic", {})
    assert "device" not in optimistic_bucket


@pytest.mark.parametrize("entry_status", ["removed", "closing", "active"])
def test_ambiguous_control_readback_only_uses_live_entry(
    hass: HomeAssistant,
    entry_status: str,
) -> None:
    """Do not revive an entry bucket or schedule recovery after HA unload."""
    from unittest.mock import Mock

    coordinator = Mock()
    manager = Mock()
    runtime = {
        "coordinator": coordinator,
        "closing": entry_status == "closing",
        "sync_manager": manager,
    }
    if entry_status != "removed":
        install_runtime(hass, "retired", runtime)

    helpers.request_ambiguous_control_readback(
        hass,
        coordinator,
        entry_id="retired",
        device_id="device",
        bucket=runtime,
    )

    if entry_status == "removed":
        assert runtime_for(hass, "retired") is None
    else:
        assert runtime_for(hass, "retired").state is runtime
    if entry_status == "active":
        manager.request_recovery.assert_called_once_with("device", require_fresh=True)
    else:
        manager.request_recovery.assert_not_called()
    coordinator.async_request_refresh.assert_not_called()


class DummyApi:
    """Stub API to capture scenary writes."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def async_set_scenary(
        self,
        device_id: str,
        scenary: str,
        *,
        retry=True,
        on_start=None,
        on_in_flight=None,
    ) -> None:
        """Record a scenary write."""
        if on_start:
            on_start()
        if on_in_flight:
            on_in_flight(True)
        self.calls.append((device_id, scenary))


class DummyCoordinator:
    """Minimal coordinator stub with an API handle."""

    def __init__(self, api: DummyApi) -> None:
        self.api = api
        self.refreshes = 0

    async def async_request_refresh(self) -> None:
        """Record refresh requests."""
        self.refreshes += 1


@pytest.mark.parametrize("state", ["removed", "closing"])
async def test_sleep_exit_after_unload_does_not_recreate_entry_or_write(
    hass: HomeAssistant, state: str
) -> None:
    """A stale wake helper must not create a new entry or emit scene writes."""
    api = DummyApi()
    coordinator = DummyCoordinator(api)
    runtime = {"coordinator": coordinator, "closing": True}
    if state == "closing":
        install_runtime(hass, "old-entry", runtime)
    await async_auto_exit_sleep_if_needed(
        hass,
        entry_id="old-entry",
        device_id="device",
        device={"scenary": "sleep", "power": "0"},
        coordinator=coordinator,
        reason="turn_on",
    )
    assert api.calls == []
    if state == "removed":
        assert runtime_for(hass, "old-entry") is None
    else:
        assert runtime_for(hass, "old-entry").coordinator is coordinator
        assert runtime_for(hass, "old-entry").closing


@pytest.mark.asyncio
async def test_wake_preparation_alone_does_not_exit_sleep(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An elapsed clock alone must not authorize a scene write."""
    scheduled: list[Callable[[], None]] = []

    def _schedule_stub(_hass: Any, _delay: float, _callback: Any) -> Callable[[], None]:
        def _cancel() -> None:
            return None

        scheduled.append(_cancel)
        return _cancel

    monkeypatch.setattr(helpers, "async_call_later", _schedule_stub)

    api = DummyApi()
    coordinator = DummyCoordinator(api)
    device_id = "device-1"
    entry_id = "entry-1"
    device = {"scenary": "sleep", "sleep_expired": True}
    # Production creates the entry bucket during setup; the helper must not.
    install_runtime(hass, entry_id, {"coordinator": coordinator})

    await async_auto_exit_sleep_if_needed(
        hass,
        entry_id=entry_id,
        device_id=device_id,
        device=device,
        coordinator=coordinator,
        reason="test",
    )

    assert api.calls == []
    assert not scheduled


@pytest.mark.asyncio
async def test_auto_exit_sleep_skips_active_session(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Active sleep sessions should not auto-exit."""
    scheduled: list[Callable[[], None]] = []

    def _schedule_stub(_hass: Any, _delay: float, _callback: Any) -> Callable[[], None]:
        def _cancel() -> None:
            return None

        scheduled.append(_cancel)
        return _cancel

    monkeypatch.setattr(helpers, "async_call_later", _schedule_stub)

    api = DummyApi()
    coordinator = DummyCoordinator(api)
    device_id = "device-2"
    entry_id = "entry-2"
    device = {"scenary": "sleep", "sleep_expired": False}
    install_runtime(hass, entry_id, {"coordinator": coordinator})

    await async_auto_exit_sleep_if_needed(
        hass,
        entry_id=entry_id,
        device_id=device_id,
        device=device,
        coordinator=coordinator,
        reason="test",
    )

    assert api.calls == []
    optimistic_bucket = runtime_for(hass, entry_id).state.get("optimistic", {})
    assert device_id not in optimistic_bucket
    assert "pending_refresh" not in runtime_for(hass, entry_id).state
    assert not scheduled


def test_build_device_info_uses_snapshot_id_when_present() -> None:
    """Identifiers should use device["id"] when available, not the coordinator key."""
    device = {"id": "snap-1", "name": "Room", "mac": "AA:BB:CC:DD:EE:01"}
    info = build_device_info(device, "coordinator-key-mac")

    identifiers = info.get("identifiers")
    assert identifiers is not None
    assert ("airzoneclouddaikin", "snap-1") in identifiers
    assert ("airzoneclouddaikin", "coordinator-key-mac") not in identifiers


def test_build_device_info_falls_back_to_device_id() -> None:
    """When device["id"] is missing, identifiers must fall back to the coordinator key."""
    device: dict[str, str] = {"name": "Room", "mac": "AA:BB:CC:DD:EE:02"}
    info = build_device_info(device, "fallback-key")

    identifiers = info.get("identifiers")
    assert identifiers is not None
    assert ("airzoneclouddaikin", "fallback-key") in identifiers


@pytest.mark.parametrize(
    "value,precision,expected",
    [
        (None, None, None),
        ("23.5", None, 23.5),
        ("23,5", None, 23.5),
        ("abc", None, None),
        (23, None, 23.0),
        (23.5, None, 23.5),
        ("23.456", 1, 23.5),
        ("23.4567894", 6, 23.456789),
    ],
)
def test_parse_float(value: Any, precision: int | None, expected: float | None) -> None:
    """parse_float should handle None, strings, comma decimals, and optional rounding."""
    result = parse_float(value, precision=precision)
    assert result == expected


def test_parse_float_no_precision_preserves_full_float() -> None:
    """Without precision, the full parsed float is returned unchanged."""
    assert parse_float("23.456789") == 23.456789


def test_parse_float_unparseable_collections_return_none() -> None:
    """Values that cannot be converted to float must return None."""
    assert parse_float([]) is None
    assert parse_float({}) is None


def test_sync_overlays_confirm_only_explicit_received_fields(hass):
    from custom_components.airzoneclouddaikin.helpers import confirm_optimistic

    install_runtime(hass, "synthetic-entry", {"sync_manager": object()})
    optimistic_set(hass, "synthetic-entry", "fake", "power", "1")
    optimistic_set(hass, "synthetic-entry", "fake", "mode", "2")
    data = {"fake": {"power": "1", "mode": "2"}}
    assert confirm_optimistic(hass, "synthetic-entry", data, {"fake": {"power"}})
    assert optimistic_get(hass, "synthetic-entry", "fake", "power", "0") == "0"
    assert optimistic_get(hass, "synthetic-entry", "fake", "mode", "0") == "2"


async def test_entity_expiry_requests_recovery_before_local_maintenance(hass):
    from unittest.mock import Mock

    from custom_components.airzoneclouddaikin.helpers import (
        expire_optimistic,
        optimistic_get,
        optimistic_set,
    )

    manager = Mock()
    install_runtime(hass, "expiry-test", {"sync_manager": manager})
    optimistic_set(hass, "expiry-test", "fake", "power", "1", ttl=-1)
    assert optimistic_get(hass, "expiry-test", "fake", "power", "0") == "0"
    expire_optimistic(hass, "expiry-test")
    manager.request_recovery.assert_called_once_with("fake")


async def test_rearmed_sleep_ignores_cached_previous_session_off(hass):
    """A stale coordinator flag is not session-owned evidence after rearm."""
    from unittest.mock import AsyncMock

    from homeassistant.util import dt as dt_util

    from custom_components.airzoneclouddaikin import SleepTracking

    api = DummyApi()
    api.async_set_scenary = AsyncMock()
    coordinator = DummyCoordinator(api)
    device = {"scenary": "sleep", "power": "0", "sleep_off_confirmed": True}
    coordinator.data = {"device": device}
    tracking = SleepTracking(
        last_scenary="sleep",
        sleep_started_at_utc=dt_util.utcnow(),
        start_known=True,
    )
    install_runtime(
        hass,
        "entry",
        {
            "sleep_tracking": {"device": tracking},
            "coordinator": coordinator,
        },
    )

    # A new manual Sleep resets tracking before a coordinator refresh.
    optimistic_set(hass, "entry", "device", "scenary", "sleep")
    assert device["sleep_off_confirmed"]
    assert tracking.off_observed
    await async_auto_exit_sleep_if_needed(
        hass,
        entry_id="entry",
        device_id="device",
        device=device,
        coordinator=coordinator,
        reason="expiry",
    )
    api.async_set_scenary.assert_not_awaited()
    assert not runtime_for(hass, "entry").state.get("sleep_exit_pending")


@pytest.mark.parametrize("manual", [False, True])
async def test_sleep_exit_serializes_pending_and_manual_scene(
    hass, manual, monkeypatch
):
    """An old decision cannot overwrite a later command or repeat an unknown write."""
    import asyncio
    from unittest.mock import AsyncMock

    device = {"scenary": "sleep", "sleep_expired": True}

    async def reject(*args, on_start, on_in_flight, **kwargs):
        on_start()
        on_in_flight(True)
        raise TimeoutError

    api = DummyApi()
    api.async_set_scenary = AsyncMock(side_effect=reject)
    coordinator = DummyCoordinator(api)
    from datetime import timedelta

    from custom_components.airzoneclouddaikin import SleepTracking

    coordinator.data = {"device": {"scenary": "sleep", "power": "0"}}
    tracking = SleepTracking(
        last_scenary="sleep",
        start_known=True,
        expected_minutes=5,
        sleep_started_at_utc=helpers.dt_util.utcnow() - timedelta(minutes=6),
    )

    coordinator.data = {"device": {**device, "power": "0"}}
    install_runtime(
        hass,
        "entry",
        {
            "coordinator": coordinator,
            "sleep_tracking": {"device": tracking},
        },
    )
    tracking.off_observed = True
    lock = helpers.acquire_device_lock(hass, "entry", "device")
    await lock.acquire()
    lock_reached = asyncio.Event()
    original_acquire = helpers.acquire_device_lock

    def observed_lock(*args, **kwargs):
        acquired = original_acquire(*args, **kwargs)
        lock_reached.set()
        return acquired

    monkeypatch.setattr(helpers, "acquire_device_lock", observed_lock)

    async def exit_sleep():
        await async_auto_exit_sleep_if_needed(
            hass,
            entry_id="entry",
            device_id="device",
            device=device,
            coordinator=coordinator,
            reason="expiry",
        )

    task = asyncio.create_task(exit_sleep())
    await asyncio.wait_for(lock_reached.wait(), timeout=2)
    assert not task.done()
    if manual:
        helpers.optimistic_set(hass, "entry", "device", "scenary", "vacant")
    lock.release()
    await task
    if manual:
        api.async_set_scenary.assert_not_awaited()
    else:
        # Old GET scene plus unrelated partial push must not replay HOME.
        device["local_temp"] = "23"
        await exit_sleep()
        api.async_set_scenary.assert_awaited_once()
        assert api.async_set_scenary.await_args.args == ("device", "occupied")
        assert (
            runtime_for(hass, "entry").state["sleep_exit_pending"]["device"]
            == "unverified"
        )
    if cancel := runtime_for(hass, "entry").state.get("pending_refresh"):
        cancel()


async def test_new_observed_sleep_session_rearms_after_convergence(hass):
    """Only a newly observed Home scene retires an ambiguous session marker."""

    from custom_components.airzoneclouddaikin import _derive_state

    install_runtime(hass, "entry", {"sleep_exit_pending": {"device": "unverified"}})
    entry = hass.config_entries.async_get_entry("entry")
    _derive_state(hass, entry, {"device": {"scenary": "sleep", "power": "0"}})
    assert "device" in runtime_for(hass, "entry").state["sleep_exit_pending"]
    _derive_state(
        hass,
        entry,
        {"device": {"scenary": "occupied"}},
        fresh_scenary_ids=set(),
    )
    # Retained Home (e.g. a partial power-only push) cannot unlock ambiguity.
    assert "device" in runtime_for(hass, "entry").state["sleep_exit_pending"]
    _derive_state(
        hass,
        entry,
        {"device": {"scenary": "occupied"}},
        fresh_scenary_ids={"device"},
    )
    assert not runtime_for(hass, "entry").state["sleep_exit_pending"]
    _derive_state(hass, entry, {"device": {"scenary": "sleep"}})
    tracking = runtime_for(hass, "entry").state["sleep_tracking"]["device"]
    assert tracking.sleep_started_at_utc is not None
    assert not tracking.force_exit_requested


async def test_local_sleep_survives_retained_scene_on_maintenance_and_partial_push(
    hass,
):
    """Only an explicitly received scenary may replace a new local session."""

    from custom_components.airzoneclouddaikin import _derive_state

    install_runtime(hass, "entry", {})
    entry = hass.config_entries.async_get_entry("entry")
    occupied = {"device": {"scenary": "occupied", "power": "1", "sleep_time": 30}}

    _derive_state(
        hass,
        entry,
        occupied,
        fresh_scenary_ids={"device"},
        fresh_power_ids={"device"},
    )
    optimistic_set(hass, "entry", "device", "scenary", "sleep")
    tracking = runtime_for(hass, "entry").state["sleep_tracking"]["device"]
    started = tracking.sleep_started_at_utc
    revision = tracking.session_revision
    assert started is not None

    # Simulate SyncManager.maintenance() retaining the prior REST scene.
    _derive_state(
        hass,
        entry,
        occupied,
        fresh_scenary_ids=set(),
        fresh_power_ids=set(),
    )
    assert tracking.sleep_started_at_utc == started
    assert tracking.session_revision == revision
    assert tracking.last_scenary == "sleep"

    # A genuine power-only patch is no scene confirmation either.
    _derive_state(
        hass,
        entry,
        {"device": {"scenary": "occupied", "power": "0", "sleep_time": 30}},
        fresh_scenary_ids=set(),
        fresh_power_ids={"device"},
    )
    assert tracking.sleep_started_at_utc == started
    assert tracking.last_scenary == "sleep"

    _derive_state(
        hass,
        entry,
        {"device": {"scenary": "sleep", "power": "1", "sleep_time": 30}},
        fresh_scenary_ids={"device"},
        fresh_power_ids={"device"},
    )
    assert tracking.sleep_started_at_utc == started
    assert tracking.session_revision == revision

    # Even a newly fetched occupied scene may predate a recent manual Sleep.
    # Keep local intent until the optimistic acknowledgement window ends.
    _derive_state(
        hass,
        entry,
        occupied,
        fresh_scenary_ids={"device"},
        fresh_power_ids={"device"},
    )
    assert tracking.sleep_started_at_utc == started
    optimistic_invalidate(hass, "entry", "device", "scenary")

    # Once the pending scene is no longer active, explicit Home ends tracking.
    _derive_state(
        hass,
        entry,
        occupied,
        fresh_scenary_ids={"device"},
        fresh_power_ids={"device"},
    )
    assert tracking.sleep_started_at_utc is None
    assert tracking.last_scenary == "occupied"


async def test_sleep_overdue_uses_known_start_or_observation_and_two_on_reports(
    hass,
    freezer,
):
    """Five-minute threshold is transport-independent, never a power command."""
    from datetime import timedelta
    from types import SimpleNamespace
    from unittest.mock import Mock

    from custom_components.airzoneclouddaikin import _derive_state

    manager = Mock()
    install_runtime(hass, "known", {"sync_manager": manager})
    entry = hass.config_entries.async_get_entry("known")
    home = {"device": {"scenary": "occupied", "power": "1", "sleep_time": 30}}
    sleep = {"device": {"scenary": "sleep", "power": "1", "sleep_time": 30}}

    _derive_state(
        hass,
        entry,
        home,
        fresh_power_ids={"device"},
        fresh_scenary_ids={"device"},
        from_push=True,
    )
    runtime_for(hass, "known").coordinator = SimpleNamespace(data=home)
    optimistic_set(hass, "known", "device", "scenary", "sleep")
    _derive_state(
        hass,
        entry,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids={"device"},
        from_push=True,
    )
    tracking = runtime_for(hass, "known").state["sleep_tracking"]["device"]
    assert tracking.start_known
    assert tracking.expected_minutes == 30

    freezer.tick(timedelta(minutes=34, seconds=59))
    _derive_state(hass, entry, sleep, fresh_power_ids=set(), fresh_scenary_ids=set())
    assert sleep["device"]["sleep_overdue"] is False
    manager.request_recovery.assert_not_called()

    freezer.tick(timedelta(seconds=2))
    _derive_state(hass, entry, sleep, fresh_power_ids=set(), fresh_scenary_ids=set())
    manager.request_recovery.assert_not_called()
    assert sleep["device"]["sleep_overdue"] is False

    # Two new power reports after +5, not repeated local maintenance data.
    _derive_state(
        hass,
        entry,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids=set(),
        from_push=True,
    )
    assert sleep["device"]["sleep_overdue"] is False
    _derive_state(
        hass,
        entry,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids=set(),
        from_push=True,
    )
    assert sleep["device"]["sleep_overdue"] is True
    assert runtime_for(hass, "known").state["sleep_overdue_sessions"] == 1
    assert "T" in runtime_for(hass, "known").state["sleep_last_overdue_utc"]

    freezer.tick(timedelta(seconds=61))
    _derive_state(hass, entry, sleep, fresh_power_ids=set(), fresh_scenary_ids=set())
    assert sleep["device"]["sleep_overdue"] is False

    # A single new ON after the gap cannot reuse the previous two reports.
    _derive_state(
        hass,
        entry,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids=set(),
        from_push=True,
    )
    assert sleep["device"]["sleep_overdue"] is False
    _derive_state(
        hass,
        entry,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids=set(),
        from_push=True,
    )
    assert sleep["device"]["sleep_overdue"] is True
    assert runtime_for(hass, "known").state["sleep_overdue_sessions"] == 1

    # A Sleep already active at HA startup has no reliable start timestamp.
    install_runtime(hass, "unknown", {"sync_manager": Mock()})
    unknown = hass.config_entries.async_get_entry("unknown")
    _derive_state(
        hass,
        unknown,
        sleep,
        fresh_power_ids={"device"},
        fresh_scenary_ids={"device"},
        from_push=True,
    )
    other = runtime_for(hass, "unknown").state["sleep_tracking"]["device"]
    assert not other.start_known
    assert sleep["device"]["sleep_overdue"] is False
    freezer.tick(timedelta(minutes=35, seconds=1))
    for _ in range(2):
        _derive_state(
            hass,
            unknown,
            sleep,
            fresh_power_ids={"device"},
            fresh_scenary_ids=set(),
            from_push=True,
        )
    assert sleep["device"]["sleep_overdue"] is True
    assert sleep["device"]["sleep_remaining_estimated"] is None
    assert sleep["device"]["sleep_estimated_end"] is None
    runtime_for(hass, "unknown").sync_manager.request_recovery.assert_not_called()


async def test_sleep_overdue_does_not_survive_timer_edit_or_confirmed_off(
    hass,
    freezer,
):
    """Changing sleep_time invalidates clock inference; OFF clears anomaly."""
    from datetime import timedelta
    from unittest.mock import Mock

    from custom_components.airzoneclouddaikin import _derive_state

    install_runtime(hass, "entry", {"sync_manager": Mock()})
    entry = hass.config_entries.async_get_entry("entry")
    state = {"device": {"scenary": "occupied", "power": "1", "sleep_time": 30}}
    _derive_state(
        hass, entry, state, fresh_power_ids={"device"}, fresh_scenary_ids={"device"}
    )
    optimistic_set(hass, "entry", "device", "scenary", "sleep")
    state["device"]["scenary"] = "sleep"
    _derive_state(
        hass, entry, state, fresh_power_ids={"device"}, fresh_scenary_ids={"device"}
    )

    state["device"]["sleep_time"] = 40
    _derive_state(
        hass,
        entry,
        state,
        fresh_power_ids={"device"},
        fresh_scenary_ids=set(),
        fresh_duration_ids={"device"},
        from_push=True,
    )
    tracking = runtime_for(hass, "entry").state["sleep_tracking"]["device"]
    assert tracking.start_known is False

    freezer.tick(timedelta(minutes=60))
    _derive_state(
        hass, entry, state, fresh_power_ids={"device"}, fresh_scenary_ids=set()
    )
    assert state["device"]["sleep_overdue"] is False
    state["device"]["power"] = "0"
    _derive_state(
        hass, entry, state, fresh_power_ids={"device"}, fresh_scenary_ids=set()
    )
    assert state["device"]["sleep_overdue"] is False


async def test_explicit_new_sleep_rearms_local_tracking(hass):
    from datetime import UTC, datetime

    from custom_components.airzoneclouddaikin import SleepTracking

    tracking = SleepTracking(
        last_scenary="sleep",
        sleep_started_at_utc=datetime(2020, 1, 1, tzinfo=UTC),
        force_exit_requested=True,
    )
    install_runtime(
        hass,
        "entry",
        {
            "sleep_tracking": {"device": tracking},
            "sleep_exit_pending": {"device": "unverified"},
        },
    )
    helpers.optimistic_set(hass, "entry", "device", "scenary", "sleep")
    assert not tracking.force_exit_requested
    assert tracking.sleep_started_at_utc.year > 2020
    assert not runtime_for(hass, "entry").state["sleep_exit_pending"]


async def test_sleep_rejection_is_distinct_and_not_replayed(hass):
    from unittest.mock import AsyncMock

    from aiohttp import ClientResponseError

    async def reject(*args, on_start, on_in_flight, **kwargs):
        on_start()
        on_in_flight(True)
        raise ClientResponseError(None, (), status=422)

    api = DummyApi()
    api.async_set_scenary = AsyncMock(side_effect=reject)
    coordinator = DummyCoordinator(api)
    from datetime import timedelta

    from custom_components.airzoneclouddaikin import SleepTracking

    coordinator.data = {"device": {"scenary": "sleep", "power": "0"}}
    tracking = SleepTracking(
        last_scenary="sleep",
        start_known=True,
        expected_minutes=5,
        sleep_started_at_utc=helpers.dt_util.utcnow() - timedelta(minutes=6),
    )

    install_runtime(
        hass,
        "entry",
        {
            "coordinator": coordinator,
            "sleep_tracking": {"device": tracking},
        },
    )
    tracking.off_observed = True
    for _ in range(2):
        await async_auto_exit_sleep_if_needed(
            hass,
            entry_id="entry",
            device_id="device",
            device={"scenary": "sleep", "sleep_expired": True},
            coordinator=coordinator,
            reason="expiry",
        )
    assert (
        runtime_for(hass, "entry").state["sleep_exit_pending"]["device"] == "rejected"
    )
    api.async_set_scenary.assert_awaited_once()
    if cancel := runtime_for(hass, "entry").state.get("pending_refresh"):
        cancel()


@pytest.mark.parametrize("replacement", ["removed", "bucket", "coordinator", "none"])
async def test_post_write_refresh_rechecks_entry_when_timer_fires(
    hass, monkeypatch, replacement
) -> None:
    """A queued timer must only refresh the runtime that scheduled it."""
    from unittest.mock import Mock

    coordinator = DummyCoordinator(DummyApi())
    bucket = {"coordinator": coordinator}
    install_runtime(hass, "entry", bucket)
    timer = Mock(return_value=Mock())
    monkeypatch.setattr(helpers, "async_call_later", timer)
    helpers.schedule_post_write_refresh(hass, coordinator, entry_id="entry")

    if replacement == "removed":
        retire_runtime(hass, "entry")
    elif replacement == "bucket":
        install_runtime(hass, "entry", {"coordinator": coordinator})
    elif replacement == "coordinator":
        runtime_for(hass, "entry").coordinator = DummyCoordinator(DummyApi())
    await timer.call_args.args[2](None)
    await hass.async_block_till_done()

    assert coordinator.refreshes == (1 if replacement == "none" else 0)
    assert bucket.get("pending_refresh") is None


def test_uncertain_field_keeps_other_overlays_and_known_unsent_marker(hass):
    """Only ambiguity invalidates its own overlay and renews its marker."""
    from aiohttp import ConnectionTimeoutError

    install_runtime(hass, "entry", {})
    optimistic_set(hass, "entry", "dev", "mode", "2")
    optimistic_set(hass, "entry", "dev", "sleep_time", 60)
    bucket = runtime_for(hass, "entry").state
    old_overlay = bucket["optimistic"]["dev"]["mode"]
    helpers.mark_field_write_uncertain(
        hass, "entry", bucket, "dev", "mode", ConnectionTimeoutError("unsent")
    )
    assert not bucket.get("uncertain_fields")
    assert bucket["optimistic"]["dev"]["mode"] is old_overlay
    helpers.mark_field_write_uncertain(
        hass, "entry", bucket, "dev", "mode", TimeoutError("ambiguous")
    )
    marker = bucket["uncertain_fields"]["dev", "mode"]
    assert "mode" not in bucket["optimistic"]["dev"]
    assert optimistic_get(hass, "entry", "dev", "sleep_time", 30) == 60
    helpers.mark_field_write_uncertain(
        hass, "entry", bucket, "dev", "mode", ConnectionTimeoutError("unsent")
    )
    assert bucket["uncertain_fields"]["dev", "mode"] is marker
    helpers.confirm_field_read(
        bucket["uncertain_fields"],
        {("dev", "mode"): marker},
        "other",
        {"mode": "1"},
        {"mode"},
    )
    assert bucket["uncertain_fields"]["dev", "mode"] is marker


@pytest.mark.parametrize("value", [None, "unknown", float("nan"), float("inf")])
def test_invalid_number_read_does_not_resolve_uncertainty(value):
    """A received but invalid number cannot authorize stale-value deduplication."""
    key = ("dev", "sleep_time")
    marker = object()
    uncertain = {key: marker}
    helpers.confirm_field_read(
        uncertain, {key: marker}, "dev", {"sleep_time": value}, {"sleep_time"}
    )
    assert uncertain[key] is marker


def test_entries_with_same_device_id_keep_separate_overlays(hass):
    first = install_runtime(hass, "first", {})
    second = install_runtime(hass, "second", {})
    optimistic_set(hass, "first", "shared", "power", "1")
    optimistic_set(hass, "second", "shared", "power", "0")

    assert optimistic_get(hass, "first", "shared", "power", None) == "1"
    assert optimistic_get(hass, "second", "shared", "power", None) == "0"
    assert first.state["optimistic"] is not second.state["optimistic"]
    assert acquire_device_lock(hass, "first", "shared") is not acquire_device_lock(
        hass, "second", "shared"
    )
