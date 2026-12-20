"""Allowlisted integration health diagnostics without backend objects."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from . import push_tls
from .const import CONF_SLEEP_CLEANUP_ENABLED


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (sanitized)."""
    runtime = getattr(entry, "runtime_data", None)
    coordinator = runtime.coordinator if runtime else None

    result = {
        "entry": {"version": getattr(entry, "version", None)},
        "transport_policy": {
            "static_rsa_compatibility_enabled": push_tls.STATIC_RSA_COMPATIBILITY_ENABLED
        },
    }
    device_data = (coordinator.data or {}) if coordinator is not None else {}
    result["sleep"] = {
        "automatic_cleanup_enabled": bool(
            getattr(entry, "options", {}).get(CONF_SLEEP_CLEANUP_ENABLED, True)
        ),
        "overdue_devices_now": sum(
            1 for device in device_data.values() if device.get("sleep_overdue") is True
        ),
        "overdue_sessions_since_restart": runtime.sleep_overdue_sessions
        if runtime is not None
        else 0,
        "last_overdue_utc": runtime.sleep_last_overdue_utc
        if runtime is not None
        else None,
    }
    if coordinator is not None:
        result["coordinator"] = {
            "devices_count": len(coordinator.data or {}),
            "last_update_success": coordinator.last_update_success,
        }
    if runtime and (manager := runtime.sync_manager):
        result["synchronization"] = manager.diagnostics()
        result["synchronization"]["overlays_pending"] = sum(
            len(fields) for fields in runtime.optimistic.values()
        )
    return result
