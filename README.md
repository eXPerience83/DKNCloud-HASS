# ❄️ DKN Cloud for Home Assistant

**Control Daikin Airzone Cloud HVAC systems from Home Assistant** using your existing account at [dkn.airzonecloud.com](https://dkn.airzonecloud.com/). Built primarily for the **DAIKIN ES.DKNWSERVER Wi-Fi adapter**.

> **Unofficial integration:** Community-maintained; not affiliated with or endorsed by Daikin or Airzone. A working DKN Cloud account and internet connectivity are required.

**[Releases](https://github.com/eXPerience83/DKNCloud-HASS/releases)** · **[MIT license](./LICENSE)**

[![hassfest validation](https://github.com/eXPerience83/DKNCloud-HASS/actions/workflows/hassfest.yml/badge.svg)](https://github.com/eXPerience83/DKNCloud-HASS/actions/workflows/hassfest.yml)

![DKN Cloud in Home Assistant](./screenshot.png)

## Features

- **Climate control:** Power, cooling, heating, ventilation, dehumidification, target temperature and supported fan speeds.
- **Cloud presets:** `home`, `away` and `sleep` on each climate entity. No separate `select.scenary` entity.
- **Sleep and away settings:** Configurable Sleep duration and unoccupied limits. Sleep is a cloud-managed shutoff policy; Away can request heating or cooling according to its unoccupied limits and operating mode. Home Assistant can restore Home when a device that has been ON in Sleep reports OFF.
- **Status and diagnostics:** Room temperature, device power, connection status, last connection, and a per-device cloud PUSH/REST synchronization-mode sensor. Connection monitoring is passive (no additional pings).
- **Privacy by default:** Identifiers such as MAC, PIN and installation/location are only exposed by opting in; those entities remain disabled by default.
- **Localized UI:** English, Spanish, French, German, Italian and Portuguese.

Some features depend on your device and firmware. Experimental `HEAT_COOL` control is **disabled by default** and must be explicitly enabled.

## Requirements

Use Home Assistant **2026.11.0 or newer** (Python 3.14), a working
DKN Cloud account and internet connectivity. The primary target is the
DAIKIN ES.DKNWSERVER Wi-Fi adapter. Capabilities depend on hardware and
firmware. Check [GitHub Releases](https://github.com/eXPerience83/DKNCloud-HASS/releases)
for published builds. Changes on `main` may be unpublished.

## Installation

1. Open **Settings → Marketplace** in Home Assistant.
2. Find **DKN Cloud for Home Assistant** and install it.
3. Restart if prompted, then go to **Settings → Devices & Services → Add Integration** and select **DKN Cloud for Home Assistant**.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=eXPerience83&repository=DKNCloud-HASS&category=integration)

## Configuration

In **Settings → Devices & Services**, add **DKN Cloud for Home Assistant** and enter your DKN Cloud email/username and password. **No YAML is required.**

Optional settings in the Home Assistant UI:

- **Automatic synchronization:** The integration owns its fixed nominal cadence and recovery; no scan interval option is exposed.
- **Expose PII identifiers:** Add sensitive identifier entities (off by default; the entities themselves are disabled by default).
- **Experimental HEAT_COOL:** Only when the device advertises support; this mode is not broadly validated on hardware.
- **Automatic Sleep cleanup:** Enabled by default and configurable. Cleanup requests Home without changing power. An OFF report after ON in the same Sleep session ends the running Sleep cycle for Home Assistant. Selecting Sleep while OFF gives you one minute to turn the device on.

## Available entities

| Entity | Purpose |
| --- | --- |
| **Climate** | Modes `COOL`, `HEAT`, `FAN_ONLY`, `DRY`; supported fan speeds, setpoints and `home/away/sleep` presets |
| **Switch** | Power on/off for each device |
| **Number** | Sleep timer (`sleep_time`), away minimum (`min_temp_unoccupied`, **12–22 °C**) and away maximum (`max_temp_unoccupied`, **24–34 °C**) |
| **Sensor** | Current temperature, last connection, and diagnostic data including per-device Synchronization Mode |
| **Binary sensor** | Device power state and passive WServer connectivity |

The exact entities and available controls vary by device capabilities and configuration.

### PUSH/REST synchronization diagnostic

Go to **Settings → Devices & Services → DKN Cloud for Home Assistant → Devices**, open a device, and show its **Diagnostic** entities to find **Synchronization Mode** (you can also search Entities for `sync_mode`). The sensor is enabled by default, read-only, and can be disabled in the entity registry.

- `push` — the cloud Pusher/INFO subscription is active.
- `rest_fallback` — automatic REST GET fallback is being used because PUSH is inactive.
- `resyncing` — the subscription is being restored and reconciled.
- `auth_required` — the cloud account needs reauthentication.
- `stopped` — transient teardown state; the entity normally becomes unavailable or is removed on unload.

These are **cloud synchronization transport modes**, not HVAC operating modes or proof that the **physical WServer** is online. The separate WServer connectivity binary sensor and its offline notifications are unchanged. This diagnostic only observes the existing synchronization manager; it adds no requests or polling.

## Updating and migration

**Back up Home Assistant before upgrading.** Record the installed version and
options, keep a known-good restore path and verify entities, automations,
synchronization and normal controls afterward.

When upgrading from releases before 0.6.0, update Home Assistant to the
supported minimum first. The legacy `scan_interval` and
`sleep_timeout_enabled` options are retired. Existing device and entity
identifiers and unrelated options are preserved. The later maintenance
update from 0.6.0 requires no additional config-entry or Sleep estimate
migration.

Update in place. If recovery is needed, restore the pre-upgrade Home Assistant
backup. Installing an older integration alone may leave migrated options in
place. The [compatibility checklist](./docs/ha-2026.11-smoke.md) records
the tested upgrade paths and the limits of the HACS migration evidence.

## Compatibility and limitations

- **Primary target:** DAIKIN ES.DKNWSERVER (Cloud). Other Daikin/Airzone adapters are not guaranteed to work.
- **Supported climate modes** depend on the device capability bitmask. `HEAT_COOL` is experimental and opt-in; some reported backend modes are telemetry-only.
- **Ventilation and dehumidification** do not expose a target temperature; fan controls in `DRY` are generally unavailable.
- **Slat position** may appear in diagnostic sensors, but slat control is not implemented.
- **Cloud dependency:** State and commands use the DKN Cloud backend, so outages or connectivity problems can temporarily interrupt control.

For the API commands, device modes, capabilities and detailed backend behavior, see [the technical reference](./info.md). For future features, see [open issues](https://github.com/eXPerience83/DKNCloud-HASS/issues).

## Security and privacy

Use the DKN Cloud account setup and reauthentication dialogs in Home Assistant.
The account password is not persisted. Home Assistant stores the authentication
token in config-entry options without encryption by default. Keep backups private.
Sensitive identifier entities such as MAC, PIN and installation/location require
opt-in and remain disabled by default. Share only sanitized logs and diagnostics.

The DKN WSS endpoint requires a scoped static-RSA TLS compatibility exception,
which lacks forward secrecy. Certificate and hostname verification remain
mandatory, and REST TLS is unchanged. See the [technical reference](./info.md)
and [#60](https://github.com/eXPerience83/DKNCloud-HASS/issues/60).

## FAQ / Troubleshooting

**How do I change Home/Away/Sleep?** Use the climate entity's presets or the Home Assistant `climate.set_preset_mode` service. The old `select.scenary` entity was removed.

**How does Sleep end?** Sleep is a DKN Cloud control policy, not a physical HVAC mode or a Home Assistant shutoff timer. With automatic cleanup enabled, an applied OFF report after the unit has been ON in Sleep can restore Home. Selecting Sleep while OFF gives you one minute to turn it on. Outside that window, a manual ON from OFF/Sleep confirms Home before turning the device on, even with automatic cleanup disabled. The countdown is a local estimate. A matching, unexpired locally acknowledged estimate can be restored after reload or restart; otherwise it is unknown. A restored estimate is not evidence of the physical timer and cannot authorize cleanup or control. If the device still reports ON past the diagnostic window, Home Assistant records a possible anomaly without issuing a command. See [#243](https://github.com/eXPerience83/DKNCloud-HASS/issues/243).

**Why can't I select HEAT_COOL?** Both the device capability bit and the **Enable experimental HEAT_COOL mode** option are required. Even then, its physical behavior is not fully validated across devices.

**Why might a wall-controller change appear late in Home Assistant?**
The backend's GET snapshot can temporarily lag the physical equipment.
The integration sends bounded `infomaquina` information requests and
consumes incoming Pusher updates; GET remains useful for initial state and
recovery, but a successful GET alone is not proof of physical freshness.

**Can I change the fan speed or slats in every mode?** No. Fan settings are capability- and mode-dependent; slat control is not implemented.

**Why is the WServer offline or a command rejected?** Check that the official DKN Cloud service and device are reachable. A failed command can report `DKN WServer not connected (422)`; the integration also exposes passive connectivity sensors.

**What happens when authentication expires?** Follow the reauthentication prompt in Home Assistant to restore synchronization.

If a problem persists, [open an issue](https://github.com/eXPerience83/DKNCloud-HASS/issues) with your HA/integration versions and **sanitized** logs (never include credentials, MAC addresses or PINs).

## Documentation

- [Technical reference and DKN API](./info.md)
- [Development, testing and CI](./docs/development.md)
- [Contributing](./CONTRIBUTING.md)
- [Releasing](./RELEASING.md)
- [Home Assistant 2026.11 compatibility checklist](./docs/ha-2026.11-smoke.md)
- [Changelog](./CHANGELOG.md)

## Support and credits

Contributions and translations are welcome. If you find this useful, you can support the project via [Ko-fi](https://ko-fi.com/experience83) or [PayPal](https://paypal.me/eXPerience83).

Inspired by [AirzoneCloudDaikin](https://pypi.org/project/AirzoneCloudDaikin/) and the [original Home Assistant integration by max13fr](https://github.com/max13fr/AirzoneCloudDaikin). Thanks to their authors.

## License

[MIT](./LICENSE) © eXPerience83. Daikin and Airzone are trademarks of their respective owners.
