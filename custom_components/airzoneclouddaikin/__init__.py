"""DKN Cloud for Home Assistant integration setup.

Key points in this revision:
- Power switch delegates to the climate entity, inheriting away auto-exit and
  optimistic overlays while preserving a direct P1 fallback when needed.
- Post-write refreshes are coalesced per entry to avoid redundant refresh bursts
  after consecutive commands.
- All write paths share a per-device asyncio.Lock so concurrent commands from the
  UI and automations maintain deterministic ordering.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from math import ceil
from typing import Any, TypedDict

from aiohttp import ClientResponseError, ClientSession
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_USERNAME, EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .airzone_api import AirzoneAPI, prevent_device_put_replay, request_dispatch_trace
from .const import (
    CONF_ENABLE_HEAT_COOL,
    CONF_SLEEP_CLEANUP_ENABLED,
    DOMAIN,
    INTERNAL_STALE_AFTER_SEC,
    OFFLINE_DEBOUNCE_SEC,
    ONLINE_BANNER_TTL_SEC,
    PN_KEY_PREFIX,
    SCENARY_HOME,
    SCENARY_SLEEP,
    SCENARY_VACANT,
    SLEEP_TIMEOUT_GRACE_MINUTES,
)
from .device_state import confirm_power_read
from .helpers import (
    OptimisticEntry,
    SleepExitStatus,
    active_entry_runtime,
    async_auto_exit_sleep_if_needed,
    cancel_post_write_refresh,
    confirm_field_read,
    confirm_optimistic,
    device_supports_heat_cool,
    expire_optimistic,
    sleep_cleanup_candidate,
    sleep_off_power_is_certain,
    sleep_scope,
)
from .push_adapter import build_verified_adapter
from .sleep_estimate import SleepEstimateStore, async_remove_estimates
from .sync_manager import SyncManager

_LOGGER = logging.getLogger(__name__)

DEFAULT_SCAN_INTERVAL_SEC = 10
_OFFLINE_STALE_SECONDS = int(INTERNAL_STALE_AFTER_SEC)

PLATFORMS: tuple[Platform, ...] = (
    Platform.CLIMATE,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
)

# NOTE: These templates act only as a last-resort fallback; the localized
# translations under translations/*.json provide the polished copy at runtime.
_DEFAULT_NOTIFY_STRINGS: dict[str, dict[str, str]] = {
    "offline": {
        "title": "DKN Cloud offline notification",
        "message": "{name} lost the connection at {ts_local}.",
    },
    "online": {
        "title": "DKN Cloud connection restored",
        "message": "{name} reconnected at {ts_local}.",
    },
}

_NOTIFY_FMT_FALLBACK_LOGGED: set[str] = set()


@dataclass(slots=True)
class SleepTracking:
    """Track sleep scenary sessions per device."""

    last_scenary: str | None = None
    sleep_started_at_utc: datetime | None = None
    force_exit_requested: bool = False
    session_revision: int = 0
    off_observed: bool = False
    activation_until: datetime | None = None
    activation_wake: tuple[int, asyncio.Task] | None = None
    first_on_observation: datetime | None = None
    start_known: bool = False
    expected_minutes: int | None = None
    overdue_on_reports: int = 0
    last_confirmed_on_utc: datetime | None = None
    overdue_recorded: bool = False

    @property
    def end(self) -> datetime | None:
        if self.start_known and self.sleep_started_at_utc and self.expected_minutes:
            return self.sleep_started_at_utc + timedelta(minutes=self.expected_minutes)
        return None


def _update_sleep_tracking_for_device(tracking: SleepTracking, scenary: str) -> None:
    """Update sleep tracking state for the provided scenary."""

    now = dt_util.utcnow()

    if scenary == SCENARY_SLEEP:
        if (
            tracking.sleep_started_at_utc is None
            or tracking.last_scenary != SCENARY_SLEEP
        ):
            tracking.start_known = False
            tracking.session_revision += 1
            tracking.sleep_started_at_utc = now
            tracking.force_exit_requested = False
            tracking.off_observed = False
            tracking.activation_until = None
            tracking.activation_wake = None
            tracking.first_on_observation = None
            tracking.expected_minutes = None
            tracking.overdue_on_reports = 0
            tracking.last_confirmed_on_utc = None
            tracking.overdue_recorded = False
    else:
        tracking.sleep_started_at_utc = None
        tracking.off_observed = False
        tracking.activation_until = None
        tracking.activation_wake = None
        tracking.first_on_observation = None
        tracking.start_known = False
        tracking.expected_minutes = None
        tracking.overdue_on_reports = 0
        tracking.last_confirmed_on_utc = None
        tracking.overdue_recorded = False

    tracking.last_scenary = scenary


def _parse_sleep_time_minutes(device: dict[str, Any]) -> int | None:
    """Parse sleep_time minutes from a device snapshot."""

    raw = device.get("sleep_time")
    if raw is None:
        return None

    try:
        minutes = int(raw)
    except TypeError, ValueError:  # noqa: BLE001
        return None

    return minutes if minutes >= 0 else None


def _backend_power_is_off(device: dict[str, Any]) -> bool:
    """Return True if backend power (P1) indicates the unit is OFF."""

    raw = device.get("power")
    if raw is None:
        return False
    if isinstance(raw, bool):
        return not raw
    if isinstance(raw, str):
        sval = raw.strip().lower()
        if sval in {"off", "false", "0"}:
            return True
        if sval in {"on", "true", "1"}:
            return False
    try:
        return int(str(raw).strip()) == 0
    except TypeError, ValueError:  # noqa: BLE001
        return False


class AirzoneCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinator that aggregates installations and exposes device data.

    ``data`` is a mapping of device IDs (Airzone or MAC) to device dicts as
    returned by the API, refreshed on the coordinator interval. The coordinator
    owns the ``AirzoneAPI`` instance used across platforms. Home Assistant
    handles reauthentication on HTTP 401. The entry runtime holds state
    such as notification timers.
    """

    api: AirzoneAPI


class NotificationState(TypedDict, total=False):
    """Connection transition and banner timer for one device."""

    last: bool
    since_offline: datetime | None
    notified: bool
    online_cancel: Callable[[], None] | None


@dataclass(slots=True)
class AirzoneRuntimeData:
    """Own the resources and auxiliary state for one setup attempt."""

    api: AirzoneAPI
    coordinator: AirzoneCoordinator

    closing: bool = False
    sleep_estimates: SleepEstimateStore | None = None
    sync_manager: SyncManager | None = None
    scan_interval: int = DEFAULT_SCAN_INTERVAL_SEC
    heat_cool_supported: bool | None = None
    heat_cool_opt_in: bool = False
    notify_strings: dict[str, dict[str, str]] = field(default_factory=dict)

    last_devices_by_inst: dict[str, set[str]] = field(default_factory=dict)
    device_installation_map: dict[str, str] = field(default_factory=dict)

    last_data: dict[str, dict[str, Any]] | None = None
    has_successful_snapshot: bool = False
    last_update_had_install_errors: bool = False
    failed_installations_last_update: set[str] = field(default_factory=set)

    sync_maintenance_cancel: Callable[[], None] | None = None
    pending_refresh: Callable[[], None] | None = None

    optimistic: OptimisticEntry = field(default_factory=dict)
    uncertain_power: dict[str, object] = field(default_factory=dict)
    uncertain_scenes: dict[str, object] = field(default_factory=dict)
    uncertain_fields: dict[tuple[str, str], object] = field(default_factory=dict)

    device_locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    power_intents: dict[str, int] = field(default_factory=dict)
    scene_preset_intents: dict[str, int] = field(default_factory=dict)
    scene_revisions: dict[str, int] = field(default_factory=dict)
    scene_preset_last_write: dict[str, tuple[int, int]] = field(default_factory=dict)

    sleep_tracking: dict[str, SleepTracking] = field(default_factory=dict)
    sleep_exit_pending: dict[str, SleepExitStatus] = field(default_factory=dict)
    sleep_exit_retry_after: dict[str, float] = field(default_factory=dict)
    sleep_expiry_task: asyncio.Task[None] | None = None
    sleep_overdue_sessions: int = 0
    sleep_last_overdue_utc: str | None = None

    notify_state: dict[str, NotificationState] = field(default_factory=dict)


type AirzoneConfigEntry = ConfigEntry[AirzoneRuntimeData]


async def async_migrate_entry(
    hass: HomeAssistant, config_entry: AirzoneConfigEntry
) -> bool:
    """Migrate legacy config entries to the latest schema."""

    target_version = 3

    needs_unique_id = config_entry.version < 2 or not config_entry.unique_id

    if needs_unique_id:
        username = str(config_entry.data.get(CONF_USERNAME, "")).strip()
        normalized = username.casefold()
        # NOTE: We normalize the username only to compute the unique_id and detect
        # duplicates. We intentionally avoid rewriting entry.data[CONF_USERNAME]
        # during migration to preserve the original user-facing casing and to not
        # change any backend login semantics for existing entries.

        if not normalized:
            _LOGGER.warning(
                "Config entry %s lacks a username; skipping unique_id migration.",
                config_entry.entry_id,
            )
        elif config_entry.unique_id != normalized:
            duplicates = [
                entry
                for entry in hass.config_entries.async_entries(DOMAIN)
                if entry.entry_id != config_entry.entry_id
                and entry.unique_id == normalized
            ]

            if duplicates:
                _LOGGER.warning(
                    "Config entry %s skipped unique_id migration because the normalized ID is already in use.",
                    config_entry.entry_id,
                )
            else:
                hass.config_entries.async_update_entry(
                    config_entry, unique_id=normalized
                )
                _LOGGER.info(
                    "Migrated config entry %s to a normalized unique_id.",
                    config_entry.entry_id,
                )

    if config_entry.version != target_version:
        data, options = dict(config_entry.data), dict(config_entry.options)
        data.pop("scan_interval", None)
        options.pop("scan_interval", None)
        hass.config_entries.async_update_entry(
            config_entry, data=data, options=options, version=target_version
        )

    return True


def _sleep_get_context(runtime: AirzoneRuntimeData):
    return (
        dt_util.utcnow(),
        {device: sleep_scope(runtime, device) for device in runtime.sleep_tracking},
        runtime.sleep_exit_pending.copy(),
        runtime.uncertain_scenes.copy(),
        runtime.uncertain_fields.copy(),
    )


def _resolve_installation_id(relation: dict[str, Any]) -> str | None:
    """Resolve the first usable installation ID, retaining the legacy fallback."""
    installation = relation.get("installation")
    nested_id = (
        installation.get("id") or installation.get("installation_id")
        if isinstance(installation, dict)
        else None
    )
    installation_id = nested_id or relation.get("installation_id") or relation.get("id")
    return str(installation_id) if installation_id else None


async def _async_update_data(
    hass: HomeAssistant, entry: ConfigEntry, api: AirzoneAPI
) -> dict[str, dict[str, Any]]:
    """Fetch and aggregate device data.

    - On 401, raise ConfigEntryAuthFailed so Home Assistant handles reauth.
    """
    runtime = entry.runtime_data
    coordinator = runtime.coordinator

    def check_owner() -> None:
        if (
            coordinator is not None
            and active_entry_runtime(hass, entry.entry_id, coordinator) is not runtime
        ):
            raise asyncio.CancelledError

    try:
        data: dict[str, dict[str, Any]] = {}
        fresh_power_ids: set[str] = set()
        fresh_scenary_ids: set[str] = set()
        fresh_duration_ids: set[str] = set()
        relations = await api.fetch_installations()
        check_owner()
        # Malformed installation responses are transient failures, not an
        # authoritative empty account: preserve the last good device snapshot.
        if relations is None:
            raise UpdateFailed("Invalid installation relations response")

        installation_ids: list[str] = []
        for relation in relations:
            if installation_id := _resolve_installation_id(relation):
                installation_ids.append(installation_id)

        last_devices_by_inst: dict[str, set[str]] = runtime.last_devices_by_inst
        device_installation_map: dict[str, str] = runtime.device_installation_map

        current_installations = set(installation_ids)
        stale_installations = [
            inst_id
            for inst_id in list(last_devices_by_inst)
            if inst_id not in current_installations
        ]
        for stale_inst in stale_installations:
            stale_ids = last_devices_by_inst.pop(stale_inst, set())
            for stale_dev_id in stale_ids:
                if device_installation_map.get(stale_dev_id) == stale_inst:
                    device_installation_map.pop(stale_dev_id, None)

        uncertain_power: dict[str, object] = runtime.uncertain_power

        sleep_gets = {}

        async def fetch_devices(installation: str):
            markers: dict[str, object] = {}
            context = None

            def dispatched() -> None:
                nonlocal markers, context
                context = _sleep_get_context(runtime)
                markers = uncertain_power.copy()

            devices = await api.fetch_devices(installation, on_start=dispatched)
            return devices, markers, context

        fetches = [fetch_devices(inst_id) for inst_id in installation_ids]
        fetch_results = await asyncio.gather(*fetches, return_exceptions=True)
        check_owner()
        if any(
            isinstance(result, ClientResponseError) and result.status == 401
            for result in fetch_results
        ):
            raise ConfigEntryAuthFailed("Authentication required (401)")

        last_data: dict[str, dict[str, Any]] = (
            runtime.last_data if runtime.last_data is not None else {}
        )
        if not isinstance(last_data, dict):
            last_data = {}

        auth_error = False
        had_non_auth_install_errors = False
        failed_installations: set[str] = set()

        for inst_id, result in zip(installation_ids, fetch_results, strict=True):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, ClientResponseError):
                if result.status == 401:
                    auth_error = True
                    continue
                had_non_auth_install_errors = True
                failed_installations.add(inst_id)
                _LOGGER.warning(
                    "Skipping one installation due to HTTP %s while fetching devices.",
                    result.status,
                )
                continue
            if isinstance(result, Exception):
                had_non_auth_install_errors = True
                failed_installations.add(inst_id)
                _LOGGER.debug(
                    "Skipping one installation due to %s while fetching devices.",
                    type(result).__name__,
                )
                continue

            devices, markers, context = result
            # None indicates an invalid HTTP 200 device payload, not zero
            # devices. Handle it like an installation fetch failure so an
            # existing snapshot is retained and initial setup fails safely.
            if devices is None:
                had_non_auth_install_errors = True
                failed_installations.add(inst_id)
                _LOGGER.debug(
                    "Skipping an installation due to invalid devices response."
                )
                continue
            inst_device_ids: set[str] = set()
            for dev in devices or []:
                dev_id = dev.get("id")
                if not dev_id:
                    mac = str(dev.get("mac") or "").strip().lower()
                    if mac:
                        dev_id = mac
                        dev["id"] = dev_id
                    else:
                        continue

                dev_id_str = str(dev_id)
                data[dev_id_str] = dev
                if context is not None:
                    sleep_gets[dev_id_str] = context
                if dev.get("power") is not None:
                    fresh_power_ids.add(dev_id_str)
                if dev.get("sleep_time") is not None:
                    fresh_duration_ids.add(dev_id_str)
                if dev.get("scenary") is not None:
                    fresh_scenary_ids.add(dev_id_str)
                inst_device_ids.add(dev_id_str)
                device_installation_map[dev_id_str] = inst_id

            previous_ids = set(last_devices_by_inst.get(inst_id, set()))
            for stale_dev_id in previous_ids - inst_device_ids:
                if device_installation_map.get(stale_dev_id) == inst_id:
                    device_installation_map.pop(stale_dev_id, None)
            last_devices_by_inst[inst_id] = inst_device_ids
            if markers:
                confirm_power_read(
                    uncertain_power, markers, data, fresh_power_ids & inst_device_ids
                )

        if auth_error:
            raise ConfigEntryAuthFailed("Authentication required (401)")

        had_prior_snapshot = bool(runtime.has_successful_snapshot)
        if had_non_auth_install_errors and not had_prior_snapshot:
            runtime.last_update_had_install_errors = True
            raise UpdateFailed(
                "Failed to update Airzone data: partial installation refresh"
            )

        if had_prior_snapshot and failed_installations:
            for inst_id in failed_installations:
                for dev_id in last_devices_by_inst.get(inst_id, set()):
                    dev = last_data.get(dev_id)
                    if dev is not None:
                        # The new freshness marker is snapshot-local. Do not
                        # mutate the previous result via a reused cached dict.
                        data.setdefault(dev_id, dict(dev))

        runtime.last_update_had_install_errors = had_non_auth_install_errors
        runtime.failed_installations_last_update = set(failed_installations)
        runtime.has_successful_snapshot = True
        runtime.last_data = dict(data)
        _derive_state(
            hass,
            entry,
            data,
            had_non_auth_install_errors,
            fresh_power_ids=fresh_power_ids,
            fresh_scenary_ids=fresh_scenary_ids,
            sleep_gets=sleep_gets,
            fresh_duration_ids=fresh_duration_ids,
            fresh_fields={dev: set(data[dev]) for dev in sleep_gets},
        )

        return data

    except asyncio.CancelledError:
        raise
    except UpdateFailed, ConfigEntryAuthFailed:
        raise
    except ClientResponseError as cre:
        check_owner()
        status = cre.status
        if cre.status == 401:
            raise ConfigEntryAuthFailed("Authentication required (401)") from None
        raise UpdateFailed(f"Failed to update Airzone data: HTTP {status}") from None
    except Exception as err:  # noqa: BLE001
        raise UpdateFailed(
            f"Failed to update Airzone data: {type(err).__name__}"
        ) from err


def _derive_state(
    hass,
    entry,
    data,
    had_non_auth_install_errors=False,
    *,
    fresh_power_ids: set[str] | None = None,
    fresh_scenary_ids: set[str] | None = None,
    fresh_duration_ids: set[str] | None = None,
    sleep_gets=None,
    fresh_fields: dict[str, set[str]] | None = None,
    from_push: bool = False,
):
    """Recompute local scene state for snapshots, push and maintenance ticks."""
    runtime = entry.runtime_data
    sleep_tracking = runtime.sleep_tracking
    now = dt_util.utcnow()
    tracked_ids = set(sleep_tracking)
    active_ids = set(data)
    estimates = runtime.sleep_estimates
    if not had_non_auth_install_errors:
        for stale_id in tracked_ids - active_ids:
            sleep_tracking.pop(stale_id, None)
        if estimates is not None:
            estimates.retain_devices(active_ids)
    for dev_id, dev in data.items():
        failed_sites = runtime.failed_installations_last_update
        if runtime.device_installation_map.get(dev_id) in failed_sites:
            if (interrupted := sleep_tracking.get(dev_id)) is not None:
                interrupted.start_known = False
                interrupted.off_observed = False
        raw_scenary = str(dev.get("scenary") or "").strip().lower()
        context = (sleep_gets or {}).get(dev_id)
        if context is not None and fresh_fields is not None:
            confirm_field_read(
                runtime.uncertain_fields,
                context[4],
                dev_id,
                dev,
                fresh_fields.get(dev_id, set()),
            )
        uncertain_scenes = runtime.uncertain_scenes
        if (
            (marker := uncertain_scenes.get(dev_id)) is not None
            and context is not None
            and context[3].get(dev_id) is marker
            and fresh_scenary_ids is not None
            and dev_id in fresh_scenary_ids
            and raw_scenary in {SCENARY_HOME, SCENARY_VACANT, SCENARY_SLEEP}
        ):
            uncertain_scenes.pop(dev_id, None)
        pending = runtime.sleep_exit_pending
        pending_scene = pending.get(dev_id)
        confirmed_home = False
        if (
            (
                not isinstance(pending_scene, SleepExitStatus)
                or (context is not None and context[2].get(dev_id) is pending_scene)
            )
            and (
                raw_scenary == SCENARY_HOME
                or (
                    raw_scenary == SCENARY_VACANT
                    and (
                        pending_scene == "sleep"
                        or not isinstance(pending_scene, SleepExitStatus)
                    )
                )
                or (pending_scene == "sleep" and raw_scenary == SCENARY_SLEEP)
            )
            and fresh_scenary_ids is not None
            and dev_id in fresh_scenary_ids
        ):
            # Partial Pusher events or cached installation snapshots may
            # retain an old Home scene: only a newly observed scene resolves
            # an ambiguous scene write.
            runtime.sleep_exit_pending.pop(dev_id, None)
            confirmed_home = pending_scene is not None and raw_scenary == SCENARY_HOME

        tracking = sleep_tracking.setdefault(dev_id, SleepTracking())
        current_scope = sleep_scope(runtime, dev_id)
        previous_scene = tracking.last_scenary
        overlay = runtime.optimistic.get(dev_id, {}).get("scenary")
        overlay_value = None
        if overlay is not None:
            expires = overlay.get("expires")
            if isinstance(expires, (int, float)) and expires > hass.loop.time():
                overlay_value = str(overlay.get("value") or "").strip().lower()
        if (
            raw_scenary in {SCENARY_HOME, SCENARY_SLEEP, SCENARY_VACANT}
            and (fresh_scenary_ids is None or dev_id in fresh_scenary_ids)
            and (
                confirmed_home or overlay_value is None or overlay_value == raw_scenary
            )
        ):
            # A maintenance tick, partial push or an older remote scene cannot
            # erase a new, still-pending manual Sleep/scene selection.
            _update_sleep_tracking_for_device(tracking, raw_scenary)

        # A power-only patch can update the currently established Sleep scene.
        active_sleep = (
            tracking.last_scenary == SCENARY_SLEEP
            and tracking.sleep_started_at_utc is not None
        )
        if (
            active_sleep
            and previous_scene in {SCENARY_HOME, SCENARY_VACANT}
            and raw_scenary == SCENARY_SLEEP
            and _backend_power_is_off(dev)
            and sleep_off_power_is_certain(runtime, dev_id)
        ):
            tracking.activation_until = now + timedelta(seconds=60)
        sleep_time_minutes = _parse_sleep_time_minutes(dev)
        if active_sleep and sleep_time_minutes is not None:
            if tracking.expected_minutes is None:
                tracking.expected_minutes = sleep_time_minutes
            elif (
                tracking.expected_minutes != sleep_time_minutes
                and fresh_duration_ids is not None
                and dev_id in fresh_duration_ids
                and (
                    from_push
                    or (
                        context is not None
                        and (at_dispatch := context[1].get(dev_id)) is not None
                        and at_dispatch[0] == tracking.session_revision
                    )
                )
            ):
                # A changed timer may or may not reschedule the physical unit.
                # Do not infer an overdue physical timer from such a session.
                tracking.start_known = False
                tracking.overdue_on_reports = 0

        diagnostic_start = (
            tracking.sleep_started_at_utc
            if tracking.start_known
            else tracking.first_on_observation
        )
        due = (
            diagnostic_start
            + timedelta(minutes=tracking.expected_minutes + SLEEP_TIMEOUT_GRACE_MINUTES)
            if (
                active_sleep
                and diagnostic_start is not None
                and tracking.expected_minutes is not None
                and tracking.expected_minutes > 0
            )
            else None
        )
        # A fresh, conflicting scene report cannot corroborate power for
        # this locally selected Sleep session.
        conflicting_scene = (
            fresh_scenary_ids is not None
            and dev_id in fresh_scenary_ids
            and overlay_value is not None
            and raw_scenary != overlay_value
        )
        current_power_observation = from_push or (
            context is not None
            and (
                context[1].get(dev_id) == current_scope
                or (
                    previous_scene is None
                    and fresh_scenary_ids is not None
                    and dev_id in fresh_scenary_ids
                    and dev_id not in context[1]
                )
            )
        )
        fresh_power = (
            fresh_power_ids is not None
            and dev_id in fresh_power_ids
            and not conflicting_scene
        )
        if active_sleep and fresh_power:
            raw_power = dev.get("power")
            power_value = (
                str(raw_power if raw_power is not None else "").strip().lower()
            )
            if current_power_observation and power_value in {"1", "true", "on"}:
                if (
                    tracking.last_confirmed_on_utc is not None
                    and now - tracking.last_confirmed_on_utc > timedelta(seconds=60)
                ):
                    # A long telemetry gap starts a new corroboration window;
                    # one resumed ON report cannot reuse an old pair.
                    tracking.overdue_on_reports = 0
                tracking.off_observed = False
                tracking.activation_until = None
                tracking.activation_wake = None
                if tracking.first_on_observation is None:
                    tracking.first_on_observation = now
                tracking.last_confirmed_on_utc = now
                if due is not None and now >= due:
                    tracking.overdue_on_reports = min(
                        2, tracking.overdue_on_reports + 1
                    )
                else:
                    tracking.overdue_on_reports = 0
            elif power_value in {"0", "false", "off"}:
                tracking.overdue_on_reports = 0
                tracking.last_confirmed_on_utc = None
                if (
                    (
                        raw_scenary == SCENARY_SLEEP
                        # A local Sleep ACK can precede a separate scene report.
                        or (from_push and overlay_value == SCENARY_SLEEP)
                    )
                    and sleep_off_power_is_certain(runtime, dev_id)
                    and current_power_observation
                ):
                    tracking.off_observed = True
        end = tracking.end
        if estimates is not None:
            # A restored clock is display-only. Never copy it into tracking
            # or use it for activation, OFF evidence or the overdue diagnostic.
            valid_scene = (
                active_sleep
                and runtime.device_installation_map.get(dev_id) not in failed_sites
                and dev_id not in runtime.sleep_exit_pending
                and dev_id not in runtime.uncertain_scenes
                and (dev_id, "sleep_time") not in runtime.uncertain_fields
                and (
                    (
                        raw_scenary == SCENARY_SLEEP
                        and overlay_value in {None, SCENARY_SLEEP}
                    )
                    or (tracking.start_known and overlay_value == SCENARY_SLEEP)
                )
                and (
                    previous_scene is not None
                    or (
                        fresh_scenary_ids is not None
                        and dev_id in fresh_scenary_ids
                        and fresh_duration_ids is not None
                        and dev_id in fresh_duration_ids
                    )
                )
            )
            restored_end = estimates.estimate(
                dev_id,
                now,
                sleep_time_minutes,
                current_session_known=tracking.start_known,
                valid_scene=valid_scene,
            )
            if end is None:
                end = restored_end
        dev["sleep_estimated_end"] = end.isoformat() if end else None
        dev["sleep_remaining_estimated"] = (
            max(0, ceil((end - now).total_seconds() / 60)) if end else None
        )
        dev["sleep_start_known"] = bool(active_sleep and tracking.start_known)

        # This is a *remote-reported* ON anomaly, not physical proof.
        # Require two explicit post-deadline reports and do not keep an
        # overdue diagnostic alive on old cached state or lost connectivity.
        dev["sleep_overdue"] = bool(
            due is not None
            and now >= due
            and tracking.overdue_on_reports >= 2
            and tracking.last_confirmed_on_utc is not None
            and now - tracking.last_confirmed_on_utc <= timedelta(seconds=60)
            and not _backend_power_is_off(dev)
        )

        if dev["sleep_overdue"] and not tracking.overdue_recorded:
            # Record only one sanitized anomaly per session for later diagnostics.
            tracking.overdue_recorded = True
            runtime.sleep_overdue_sessions += 1
            runtime.sleep_last_overdue_utc = now.isoformat()


async def _async_prepare_notify_strings(
    hass: HomeAssistant,
) -> dict[str, dict[str, str]]:
    """Build notification templates from translations with English fallbacks."""

    result = {kind: dict(strings) for kind, strings in _DEFAULT_NOTIFY_STRINGS.items()}

    lang_raw = (getattr(hass.config, "language", None) or "").strip()
    preferred: list[str] = []
    if lang_raw:
        preferred.append(lang_raw.lower())
        base = lang_raw.split("-")[0].lower()
        if base and base not in preferred:
            preferred.append(base)
    if "en" not in preferred:
        preferred.append("en")

    prefix = f"component.{DOMAIN}."
    for lang in preferred:
        try:
            translations = await async_get_translations(
                hass,
                lang,
                category="component",
                integration=DOMAIN,
            )
        except Exception:  # noqa: BLE001
            continue

        for key, value in translations.items():
            if not key.startswith(prefix):
                continue
            path = key[len(prefix) :]
            parts = path.split(".")
            if len(parts) != 3:
                continue
            category, kind, field = parts
            if category != "issues":
                continue
            target_field = "message" if field == "description" else field
            if kind not in result or target_field not in result[kind]:
                continue
            if value:
                result[kind][target_field] = value

    return result


class _SafeMissing:
    """Placeholder for missing values that formats safely."""

    def __repr__(self) -> str:
        return "—"

    def __str__(self) -> str:
        return "—"

    def __format__(self, _spec: str) -> str:
        return "—"


class _SafeFormatDict(dict[str, Any]):
    """Format mapping that substitutes missing keys with a neutral fallback."""

    def __missing__(self, key: str) -> _SafeMissing:
        return _SafeMissing()


def _fmt(
    strings: dict[str, dict[str, str]],
    kind: str,  # "offline" | "online"
    name: str,
    ts_local: str,
    last_iso: str | None,
    mins: int | None,
) -> tuple[str, str]:
    """Render title & message with localization; no PII in these strings."""

    templates = strings.get(kind) or _DEFAULT_NOTIFY_STRINGS[kind]
    title_tpl = templates.get("title") or _DEFAULT_NOTIFY_STRINGS[kind]["title"]
    msg_tpl = templates.get("message") or _DEFAULT_NOTIFY_STRINGS[kind]["message"]

    values = _SafeFormatDict(
        name=name,
        ts_local=ts_local,
        last_iso=last_iso if last_iso is not None else _SafeMissing(),
        mins=mins if mins is not None else _SafeMissing(),
    )

    try:
        title = title_tpl.format_map(values)
        message = msg_tpl.format_map(values)
    except Exception as err:  # noqa: BLE001
        if kind not in _NOTIFY_FMT_FALLBACK_LOGGED:
            _LOGGER.warning(
                "Notification templates fell back to defaults for %s (%s).",
                kind,
                type(err).__name__,
            )
            _NOTIFY_FMT_FALLBACK_LOGGED.add(kind)
        fallback = _DEFAULT_NOTIFY_STRINGS[kind]
        title = fallback["title"].format_map(values)
        message = fallback["message"].format_map(values)
    return title, message


def _is_online(dev: dict[str, Any], now: datetime) -> bool:
    """Compute online state based on connection_date age.

    If the timestamp cannot be parsed, assume online to prevent false alarms.
    If absent, treat as offline because we lack evidence of connectivity.
    """
    s = dev.get("connection_date")
    if not s:
        return False
    if isinstance(s, datetime):
        dt = dt_util.as_utc(s)
    else:
        dt = dt_util.parse_datetime(str(s))
    if dt is None:
        return True
    dt = dt_util.as_utc(dt)
    age = (now - dt).total_seconds()
    return age <= _OFFLINE_STALE_SECONDS


@callback
def async_create_runtime_session(hass: HomeAssistant) -> ClientSession:
    """Use entry-scoped middleware on HA's shared connector."""
    return async_create_clientsession(
        hass,
        connector_owner=False,
        middlewares=(prevent_device_put_replay,),
        trace_configs=[request_dispatch_trace()],
    )


async def async_setup_entry(hass: HomeAssistant, entry: AirzoneConfigEntry) -> bool:
    """Set up DKN Cloud for Home Assistant from a config entry."""
    cfg = entry.data
    opts = entry.options

    raw_username = cfg.get(CONF_USERNAME)
    username = raw_username.strip() if isinstance(raw_username, str) else ""
    if not username:
        raise ConfigEntryAuthFailed("Account identity required; reauth triggered")

    # Read token exclusively from options (no fallback to data).
    token = opts.get("user_token")

    if not token:
        _LOGGER.warning(
            "No token available in options; raising ConfigEntryAuthFailed to trigger reauth."
        )
        raise ConfigEntryAuthFailed("Token required; reauth triggered")

    # Runtime API: token-only
    session = async_create_runtime_session(hass)
    api = AirzoneAPI(username, session, password=None, token=token)

    # Commands do not run inside the coordinator's refresh task. Trigger
    # native reauth directly if a write returns 401 (HA de-duplicates flows).
    auth_requested = False

    def entry_active() -> bool:
        return (
            getattr(entry, "runtime_data", None) is runtime
            and not runtime.closing
            and not hass.is_stopping
        )

    async def update_data() -> dict[str, dict[str, Any]]:
        if not entry_active():
            raise asyncio.CancelledError
        return await _async_update_data(hass, entry, api)

    def request_write_reauth() -> None:
        nonlocal auth_requested
        if not entry_active():
            return
        api.suspend()
        if manager := runtime.sync_manager:
            manager._auth_failed = True
            manager._notify_mode_changes()
        if not auth_requested and entry.state in {
            ConfigEntryState.LOADED,
            ConfigEntryState.FAILED_UNLOAD,
        }:
            auth_requested = True
            entry.async_start_reauth_if_available(hass)

    api.request_allowed = lambda: (
        entry_active() and not getattr(runtime.sync_manager, "_auth_failed", False)
    )
    api.on_write_auth_failure = request_write_reauth
    entry.async_on_unload(lambda: setattr(api, "on_write_auth_failure", None))

    scan_interval = DEFAULT_SCAN_INTERVAL_SEC
    adapter = build_verified_adapter(api, session)
    connector = adapter.connect if adapter is not None else None

    coordinator: AirzoneCoordinator = AirzoneCoordinator(
        hass,
        _LOGGER,
        name="airzone_data",
        config_entry=entry,
        update_method=update_data,
        update_interval=None
        if connector is not None
        else timedelta(seconds=scan_interval),
    )
    coordinator.api = api
    runtime = AirzoneRuntimeData(
        api=api, coordinator=coordinator, scan_interval=scan_interval
    )
    entry.runtime_data = runtime
    try:
        return await _async_finish_setup(
            hass, entry, runtime, connector, entry_active, request_write_reauth
        )
    except Exception, asyncio.CancelledError:
        runtime.closing = True
        try:
            api.suspend(auth=False)
            cancel_post_write_refresh(runtime)
            _cancel_online_timers(entry, runtime)
            if task := runtime.sleep_expiry_task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            if runtime.sync_manager is not None:
                await runtime.sync_manager.close()
        except Exception, asyncio.CancelledError:
            _LOGGER.exception("Error retiring a failed DKN setup")
        try:
            if (
                getattr(entry, "runtime_data", None) is runtime
                and runtime.sleep_estimates is not None
            ):
                await runtime.sleep_estimates.async_flush()
        except Exception, asyncio.CancelledError:
            _LOGGER.exception("Error draining Sleep estimates after failed DKN setup")
        finally:
            if getattr(entry, "runtime_data", None) is runtime:
                del entry.runtime_data
                _clear_notification_fallback_if_idle(hass, entry)
        raise


async def _async_finish_setup(
    hass: HomeAssistant,
    entry: AirzoneConfigEntry,
    runtime: AirzoneRuntimeData,
    connector: Callable[[SyncManager], Awaitable[None]] | None,
    entry_active: Callable[[], bool],
    request_write_reauth: Callable[[], None],
) -> bool:
    api, coordinator = runtime.api, runtime.coordinator
    opts = entry.options
    scan_interval = runtime.scan_interval
    estimates = SleepEstimateStore(hass, entry.entry_id)
    runtime.sleep_estimates = estimates
    await estimates.async_load(dt_util.utcnow())
    if not entry_active():
        raise asyncio.CancelledError
    await coordinator.async_config_entry_first_refresh()
    if not entry_active():
        raise asyncio.CancelledError

    data_snapshot = coordinator.data or {}
    supports_heat_cool: bool | None
    if not data_snapshot:
        supports_heat_cool = None
    else:
        try:
            supports_heat_cool = any(
                device_supports_heat_cool(dev) for dev in data_snapshot.values()
            )
        except Exception:  # noqa: BLE001
            supports_heat_cool = None

    notify_strings = await _async_prepare_notify_strings(hass)
    if not entry_active():
        raise asyncio.CancelledError
    runtime.notify_strings = notify_strings
    runtime.heat_cool_supported = supports_heat_cool
    heat_cool_opt_in = bool(
        opts.get(CONF_ENABLE_HEAT_COOL, False) and supports_heat_cool is not False
    )
    runtime.heat_cool_opt_in = heat_cool_opt_in

    if opts.get(CONF_ENABLE_HEAT_COOL, False) and supports_heat_cool is False:
        _LOGGER.warning(
            "HEAT_COOL opt-in ignored: no devices expose bitmask index 3 (P2=4)."
        )

    async def _async_handle_sleep_expiry() -> None:
        if not entry_active() or not entry.options.get(
            CONF_SLEEP_CLEANUP_ENABLED, True
        ):
            return
        for dev_id, dev in (coordinator.data or {}).items():
            if not entry_active() or getattr(
                runtime.sync_manager, "_auth_failed", False
            ):
                return
            if sleep_cleanup_candidate(runtime, dev_id, dev):
                await async_auto_exit_sleep_if_needed(
                    hass,
                    entry_id=entry.entry_id,
                    device_id=dev_id,
                    device=dev,
                    coordinator=coordinator,
                    reason="expiry",
                )

    def _on_sleep_candidate() -> None:
        if not entry.options.get(CONF_SLEEP_CLEANUP_ENABLED, True):
            return
        if not entry_active() or getattr(runtime.sync_manager, "_auth_failed", False):
            return
        existing: asyncio.Task[None] | None = runtime.sleep_expiry_task
        if existing is not None and not existing.done():
            return
        data = coordinator.data or {}
        if not data:
            return
        has_candidate = False
        for dev_id, dev in data.items():
            if hass.loop.time() < runtime.sleep_exit_retry_after.get(dev_id, 0):
                continue
            if sleep_cleanup_candidate(runtime, dev_id, dev):
                has_candidate = True
                break
        if not has_candidate:
            return
        runtime.sleep_expiry_task = hass.async_create_task(_async_handle_sleep_expiry())

    def _cancel_sleep_expiry_task() -> None:
        if getattr(entry, "runtime_data", None) is not runtime:
            return
        task: asyncio.Task[None] | None = runtime.sleep_expiry_task
        if task is not None and not task.done():
            task.cancel()

    unsub_sleep = coordinator.async_add_listener(_on_sleep_candidate)

    # ---------------- Connectivity notifications listener ----------------
    notify_state = runtime.notify_state

    def _on_coordinator_update() -> None:
        if not entry_active():
            return
        now = dt_util.utcnow()
        raw_data = coordinator.data
        data = raw_data or {}
        strings = runtime.notify_strings or _DEFAULT_NOTIFY_STRINGS

        for dev_id, dev in data.items():
            try:
                name = str(dev.get("name") or dev_id)
                online = _is_online(dev, now)
                st = notify_state.setdefault(
                    dev_id,
                    {
                        "last": True,
                        "since_offline": None,
                        "notified": False,
                        "online_cancel": None,
                    },
                )
                last = bool(st["last"])

                # Transition: ONLINE -> OFFLINE
                if last and not online:
                    st["last"] = False
                    st["since_offline"] = now
                    st["notified"] = False
                    nid = f"{PN_KEY_PREFIX}{entry.entry_id}:{dev_id}"
                    nid_online = f"{nid}:online"
                    persistent_notification.async_dismiss(hass, nid_online)
                    cancel = st.get("online_cancel")
                    try:
                        if callable(cancel):
                            cancel()
                    finally:
                        st["online_cancel"] = None
                    _LOGGER.debug("WServer offline debounce started")
                    continue

                # While OFFLINE: check debounce and notify once
                if not last and not online:
                    since = st.get("since_offline")
                    if since is None:
                        st["since_offline"] = now
                        continue
                    if (
                        not st.get("notified")
                        and (now - since).total_seconds() >= OFFLINE_DEBOUNCE_SEC
                    ):
                        nid = f"{PN_KEY_PREFIX}{entry.entry_id}:{dev_id}"
                        ts_local = dt_util.as_local(now).strftime("%H:%M")
                        connection_date_raw = dev.get("connection_date")
                        if isinstance(connection_date_raw, datetime):
                            dt_last = dt_util.as_utc(connection_date_raw)
                            last_iso = dt_last.isoformat()
                        else:
                            connection_date_str = (
                                connection_date_raw
                                if isinstance(connection_date_raw, str)
                                else None
                            )
                            dt_last = dt_util.parse_datetime(connection_date_str or "")
                            last_iso = (
                                connection_date_str if dt_last is not None else None
                            )
                        mins = (
                            int(
                                max(
                                    0,
                                    (now - dt_util.as_utc(dt_last)).total_seconds()
                                    // 60,
                                )
                            )
                            if dt_last is not None
                            else None
                        )
                        title, message = _fmt(
                            strings, "offline", name, ts_local, last_iso, mins
                        )
                        persistent_notification.async_create(
                            hass,
                            message=message,
                            title=title,
                            notification_id=nid,
                        )
                        st["notified"] = True
                        _LOGGER.warning("WServer offline (notified).")
                    continue

                # Transition: OFFLINE -> ONLINE
                if not last and online:
                    st["last"] = True
                    st["since_offline"] = None
                    st["notified"] = False

                    nid = f"{PN_KEY_PREFIX}{entry.entry_id}:{dev_id}"
                    persistent_notification.async_dismiss(hass, nid)

                    ts_local = dt_util.as_local(now).strftime("%H:%M")
                    title, message = _fmt(strings, "online", name, ts_local, None, None)
                    nid_online = f"{nid}:online"
                    persistent_notification.async_create(
                        hass,
                        message=message,
                        title=title,
                        notification_id=nid_online,
                    )
                    _LOGGER.info("WServer back online.")

                    cancel = st.get("online_cancel")
                    try:
                        if callable(cancel):
                            cancel()
                    finally:
                        st["online_cancel"] = None

                    cancel = async_call_later(
                        hass,
                        ONLINE_BANNER_TTL_SEC,
                        lambda _now, _nid=nid_online: (
                            persistent_notification.async_dismiss(hass, _nid)
                            if entry_active()
                            else None
                        ),
                    )
                    if callable(cancel):
                        st["online_cancel"] = cancel
                    continue

                # No transition
                st["last"] = online
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug(
                    "Notification evaluation failed (%s).",
                    type(err).__name__,
                )

        if raw_data is None:
            return
        if not getattr(coordinator, "last_update_success", True):
            return

        removed = set(notify_state) - set(data)
        if runtime.last_update_had_install_errors:
            failed_installations = set(runtime.failed_installations_last_update)
            device_installation_map = runtime.device_installation_map
            if failed_installations and isinstance(device_installation_map, dict):
                removed = {
                    dev_id
                    for dev_id in removed
                    if device_installation_map.get(dev_id) not in failed_installations
                }
        for dev_id in removed:
            st = notify_state.pop(dev_id, None)
            if st is None:
                continue
            cancel = st.get("online_cancel")
            if callable(cancel):
                cancel()
            nid = f"{PN_KEY_PREFIX}{entry.entry_id}:{dev_id}"
            persistent_notification.async_dismiss(hass, nid)
            persistent_notification.async_dismiss(hass, f"{nid}:online")

    unsub = coordinator.async_add_listener(_on_coordinator_update)
    entry.async_on_unload(unsub_sleep)
    entry.async_on_unload(unsub)
    entry.async_on_unload(_cancel_sleep_expiry_task)

    if connector is not None:

        def publish_sync(data, remote):
            if not entry_active():
                return
            touched = manager.touched if remote else {}
            context = manager.applied_get_context if remote else None
            _derive_state(
                hass,
                entry,
                data,
                fresh_power_ids={
                    dev for dev, keys in touched.items() if "power" in keys
                },
                fresh_scenary_ids={
                    dev for dev, keys in touched.items() if "scenary" in keys
                },
                fresh_duration_ids={
                    dev for dev, keys in touched.items() if "sleep_time" in keys
                },
                sleep_gets=dict.fromkeys(touched, context) if context else None,
                fresh_fields=touched,
                from_push=remote and context is None,
            )
            runtime.last_data = data
            if remote:
                confirmed = confirm_optimistic(
                    hass, entry.entry_id, data, manager.touched
                )
                if (
                    confirmed
                    or data != coordinator.data
                    or not coordinator.last_update_success
                ):
                    coordinator.async_set_updated_data(data)
                else:
                    # A repeated payload may supply the first eligible OFF.
                    _on_sleep_candidate()
            else:
                coordinator.data = data
                coordinator.async_update_listeners()

        async def fetch_sync(installation, on_start=None):
            return await api.fetch_devices(installation, retry=False, on_start=on_start)

        async def discover_sync():
            async def request(operation):
                async def send():
                    async with manager._limit:
                        if manager._stopped or manager._auth_failed:
                            raise asyncio.CancelledError
                        manager._budget.mark_started()
                        return await operation()

                return await manager._budget.run(send)

            relations = await request(lambda: api.fetch_installations(retry=False))
            if relations is None:
                raise ValueError("Invalid installation discovery")
            mapping = {}
            for relation in relations:
                installation_id = _resolve_installation_id(relation)
                if not installation_id:
                    continue
                devices = await request(
                    lambda i=installation_id: api.fetch_devices(i, retry=False)
                )
                if devices is None:
                    raise ValueError("Invalid device discovery")
                for device in devices:
                    device_id = (
                        device.get("id") or str(device.get("mac") or "").strip().lower()
                    )
                    if device_id:
                        mapping[str(device_id)] = installation_id
            return mapping

        @callback
        def topology_changed():
            if entry_active():
                hass.config_entries.async_schedule_reload(entry.entry_id)

        observed_generation = 0

        @callback
        def sync_mode_changed():
            nonlocal observed_generation
            if entry_active():
                if manager.state.generation != observed_generation:
                    observed_generation = manager.state.generation
                    estimates.clear()
                    for tracking in runtime.sleep_tracking.values():
                        tracking.start_known = False
                        tracking.off_observed = False
                        tracking.activation_until = None
                        tracking.activation_wake = None
                        tracking.first_on_observation = None
                        tracking.last_scenary = None
                coordinator.async_update_listeners()

        manager = SyncManager(
            coordinator.data or {},
            runtime.device_installation_map,
            api.request_information,
            fetch_sync,
            publish_sync,
            request_write_reauth,
            connect=connector,
            timed_fetch=fetch_sync,
            discover=discover_sync,
            on_topology_change=topology_changed,
            on_mode_change=sync_mode_changed,
            uncertain_power=runtime.uncertain_power,
            get_context=lambda: _sleep_get_context(runtime),
        )
        runtime.sync_manager = manager

        def information_started(device):
            if device in manager.schedulers:
                manager.schedulers[device].status.last_information = manager._clock()

        api.on_information_started = information_started
        coordinator.update_interval = None

        async def refresh_sync():
            # Reuse the publication derived with the GET's dispatch context.
            if not entry_active():
                raise asyncio.CancelledError
            data = await manager.refresh()
            if not entry_active():
                raise asyncio.CancelledError
            return deepcopy(runtime.last_data or data)

        coordinator.update_method = refresh_sync

        @callback
        def maintain(_now):
            if not entry_active():
                return
            expire_optimistic(hass, entry.entry_id)
            manager.maintenance()

        cancel_maintenance = async_track_time_interval(
            hass, maintain, timedelta(seconds=10)
        )
        entry.async_on_unload(cancel_maintenance)
        runtime.sync_maintenance_cancel = cancel_maintenance

        async def stop_sync(_event):
            api.suspend(auth=False)
            if getattr(entry, "runtime_data", None) is runtime:
                runtime.closing = True
                _cancel_sleep_expiry_task()
                if task := runtime.sleep_expiry_task:
                    await asyncio.gather(task, return_exceptions=True)
            cancel_maintenance()
            await manager.close()

        cancel_stop = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop_sync)
        entry.async_on_unload(cancel_stop)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if not entry_active():
        raise asyncio.CancelledError

    if connector is not None:
        manager.start()
    _on_sleep_candidate()

    entry.async_on_unload(
        entry.add_update_listener(partial(_update_listener, runtime=runtime))
    )

    _LOGGER.info(
        "DKN Cloud for Home Assistant configured (scan_interval=%ss; token from options).",
        scan_interval,
    )
    return True


async def _update_listener(
    hass: HomeAssistant, entry: AirzoneConfigEntry, *, runtime: AirzoneRuntimeData
) -> None:
    """Reload only while the listener's runtime still owns the entry."""
    if (
        getattr(entry, "runtime_data", None) is runtime
        and not runtime.closing
        and not hass.is_stopping
    ):
        await hass.config_entries.async_reload(entry.entry_id)


def _clear_notification_fallback_if_idle(
    hass: HomeAssistant, retiring_entry: AirzoneConfigEntry
) -> None:
    if not any(
        entry is not retiring_entry
        and (runtime := getattr(entry, "runtime_data", None)) is not None
        and not runtime.closing
        for entry in hass.config_entries.async_entries(DOMAIN)
    ):
        _NOTIFY_FMT_FALLBACK_LOGGED.clear()


def _cancel_online_timers(
    entry: AirzoneConfigEntry, runtime: AirzoneRuntimeData
) -> None:
    for state in runtime.notify_state.values():
        cancel = state.get("online_cancel")
        if callable(cancel):
            try:
                cancel()
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug(
                    "Cancel handle failed for config entry %s: %s", entry.entry_id, err
                )
        state["online_cancel"] = None


async def async_unload_entry(hass: HomeAssistant, entry: AirzoneConfigEntry) -> bool:
    """Unload a config entry."""
    runtime = getattr(entry, "runtime_data", None)
    manager = runtime.sync_manager if runtime else None
    try:
        unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    except Exception:  # noqa: BLE001
        unload_ok = False
        _LOGGER.exception(
            "Unexpected error unloading platforms for config entry %s.",
            entry.entry_id,
        )

    if not unload_ok:
        _LOGGER.warning(
            "Not all platforms unloaded cleanly for config entry %s.",
            entry.entry_id,
        )

    # Tear down the captured runtime. A replacement may have appeared while
    # platform unload or manager shutdown awaited its own tasks.
    if getattr(entry, "runtime_data", None) is not runtime:
        return unload_ok
    if unload_ok and runtime is not None:
        runtime.closing = True
        cancel_post_write_refresh(runtime)
        if api := runtime.api:
            api.suspend(auth=False)
        if task := runtime.sleep_expiry_task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    if manager is not None:
        if not unload_ok:
            return False
        if runtime is not None and (cancel := runtime.sync_maintenance_cancel):
            runtime.sync_maintenance_cancel = None
            cancel()
        await manager.close()

    if getattr(entry, "runtime_data", None) is not runtime:
        return unload_ok
    notify_state = runtime.notify_state if runtime is not None else {}
    if runtime is not None:
        _cancel_online_timers(entry, runtime)
    for dev_id in notify_state:
        if unload_ok and getattr(entry, "runtime_data", None) is runtime:
            offline_nid = f"{PN_KEY_PREFIX}{entry.entry_id}:{dev_id}"
            persistent_notification.async_dismiss(hass, offline_nid)
            persistent_notification.async_dismiss(hass, f"{offline_nid}:online")

    if unload_ok:
        if (
            getattr(entry, "runtime_data", None) is runtime
            and runtime is not None
            and (estimates := runtime.sleep_estimates) is not None
        ):
            await estimates.async_flush()
        if getattr(entry, "runtime_data", None) is not runtime:
            return unload_ok
        if runtime is not None:
            runtime.device_locks = {}
            runtime.uncertain_power.clear()
        notify_state.clear()
        _clear_notification_fallback_if_idle(hass, entry)

    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: AirzoneConfigEntry) -> None:
    """Remove persisted Sleep display estimates with the config entry."""
    runtime = getattr(entry, "runtime_data", None)
    if runtime and (estimates := runtime.sleep_estimates) is not None:
        await estimates.async_remove()
    else:
        await async_remove_estimates(hass, entry.entry_id)
