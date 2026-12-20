"""Install synthetic runtime owners through actual config entries."""

from pytest_homeassistant.common import MockConfigEntry

from custom_components.airzoneclouddaikin import AirzoneRuntimeData
from custom_components.airzoneclouddaikin.const import DOMAIN


def runtime_for(hass, entry_id):
    return getattr(hass.config_entries.async_get_entry(entry_id), "runtime_data", None)


def install_runtime(hass, entry_id, values):
    if not isinstance(entry_id, str):
        entry = entry_id
        entry_id = entry.entry_id
        if hass.config_entries.async_get_entry(entry_id) is None:
            entry.add_to_hass(hass)
    else:
        entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None:
        entry = MockConfigEntry(domain=DOMAIN, entry_id=entry_id)
        entry.add_to_hass(hass)
    runtime = AirzoneRuntimeData(values.get("api"), values.get("coordinator"))
    for name in runtime.__slots__:
        if name != "state" and name in values:
            setattr(runtime, name, values.pop(name))
    runtime.state = values
    entry.runtime_data = runtime
    return runtime


def retire_runtime(hass, entry_id):
    del hass.config_entries.async_get_entry(entry_id).runtime_data


def ensure_runtime(hass, entry):
    runtime = runtime_for(hass, entry.entry_id)
    if runtime is None:
        return install_runtime(hass, entry, {})
    entry.runtime_data = runtime
    return runtime
