# Changelog

## [0.6.1] - 2026-12-20

### Changed

- Complete the move of temporary integration state to each config entry's
  typed runtime. Home Assistant 2026.11.0 or newer (Python 3.14) is still
  required. Back up Home Assistant before upgrading. An upgrade from 0.6.0
  preserves entity and device identifiers, config entries, and the Sleep
  estimate storage format without an additional migration (#58, #288, #289).

### Fixed

- Keep late callbacks and command results bound to the runtime that started
  them. Drain pending Sleep estimate writes during runtime retirement so an
  old Store cannot overwrite its successor after a failed setup or reload
  (#58, #288).

## [0.6.0] - 2026-11-29

> **Stable release candidate, promoting the validated 0.6.0b3 runtime.**
> This section summarizes changes since the previous stable release, 0.4.8.
> No runtime changes or additional migration from 0.6.0b3 are introduced
> by this version preparation. Publication remains a separate manual gate.
> Back up Home Assistant before upgrading.

### Added
- Automatic INFO-driven Pusher synchronization with an initial REST snapshot,
  nominal 10-second information cadence and bounded INFO/GET fallback.
  Apply incoming cloud device events without a GET after every INFO
  (#190, #101).
- Per-device Synchronization Mode diagnostic for PUSH, REST fallback,
  resynchronization and authentication state, without extra polling
  (#227, #228).
- Session-aware, default-enabled automatic Sleep cleanup after corroborated
  OFF following ON in the same session; retain an explicit opt-out.
  Persist matching, unexpired locally acknowledged Sleep estimates across
  reload/restart without restoring control authority (#171, #190, #243).
- Validated Marketplace-compatible packaging, local brand assets and native
  catalog metadata; immutable ZIP and draft-first release workflow (#141).
- Independent hash-locked minimum HA test lane, official pytest-homeassistant
  harness, compatibility canary and reviewed dependency-baseline automation
  (#109, #163, #170, #264).

### Changed
- **Breaking change:** Require Home Assistant **2026.11.0 or newer** and
  Python 3.14. Older HA versions must retain a compatible earlier release.
- **Breaking change:** Retire user-configurable `scan_interval` in favor of
  integration-owned synchronization and recovery. Remove the legacy
  `sleep_timeout_enabled` local Home-display behavior; presets reflect the
  backend scene subject to pending local writes. Preserve unrelated options
  and existing entity identifiers. Restore the pre-upgrade HA backup if
  rolling back the configuration migration (#190).
- Selecting Sleep while OFF allows a one-minute activation window. Outside
  that window confirm Home before manual wake from OFF/Sleep, even when
  automatic cleanup is disabled. Overdue estimates remain diagnostic-only
  (#244).
- Rename the visible integration to DKN Cloud for Home Assistant, retain
  the domain and existing identifiers, and clarify its unofficial status
  (#146).
- Consolidate shared device information, entity helpers and command paths;
  use typed runtime API/coordinator data and bulk platform lifecycle handling.
  Retain the independent minimum HA lane and locked development baseline
  (HA/official pytest-homeassistant 2026.11.3).

### Fixed
- Recover native HA reauthentication after password changes using the exact
  entry, normalized stored identity, verified replacement token and runtime
  reload; preserve options and existing entities without storing passwords
  (#105, #142, #144).
- Improve externally initiated state convergence and prevent older reads
  from overwriting newer applied PUSH state (#101, #190, #233).
- Preserve explicit power, HVAC mode, Home/Away and Number intent across
  ambiguous responses, concurrent commands and lifecycle changes; recover
  with fresh readback rather than replaying uncertain writes
  (#197, #238, #249, #260).
- Unify Climate and Switch Away exit, direct power fallback and command
  ordering. Preserve independent Away temperature limits and Sleep duration
  (#160, #246, #248).
- Validate supported HVAC modes before writes. Keep HEAT_COOL opt-in and
  capability-gated; reported mode aliases 6/7 remain display-only and
  ventilation uses supported P2=3 rather than writing P2=8 (#139, #154).
- Validate Away limits, preserve healthy snapshots during malformed or
  partial backend responses, and resolve installation identities consistently
  during refresh and rediscovery (#144, #252).
- Keep late callbacks and writes scoped to their original runtime; safely
  remove private Sleep estimate storage with its owning config entry (#262).

### Security
- Preserve CA/hostname verification, TLS 1.2 minimum and redirect rejection
  for the service-specific WSS compatibility context. Static-RSA compatibility
  lacks forward secrecy and is an explicitly accepted limitation; REST TLS
  is unchanged (#60).
- Redact credentials and identifiers from diagnostics and HTTP errors.
  Retain bounded cloud requests and avoid ambiguous command replay.
- Require reviewed exact-source CI, CodeQL, Gitleaks PR and reachable-history
  scanning, workflow-security validation, pinned actions, reproducible locks
  and immutable published assets (#197, #256).

> **Acceptance evidence:** Published 0.6.0b3 at `d2ed690` passed 1,164 tests
> in each official HA lane (2026.11.3 and independently locked 2026.11.0).
> On one owner's HA 2026.12.0b2 installation, upgrade/load, external ON/OFF
> and setpoint convergence, HA controls, Away/Home, Sleep restart persistence
> and real password-change reauthentication passed. History remained available
> across reauth and PUSH recovered approximately 10 seconds after resync
> (#191, #101, #105). This is scoped owner evidence, not universal firmware
> certification. Fresh Marketplace installation and direct legacy HACS
> migration on a separate instance were not tested in this round; neither
> was a deliberately induced fallback or a full natural Sleep cycle.
> The stable artifact has its own exact-source CI, ZIP and installation
> acceptance gates. HEAT_COOL remains experimental and opt-in.

## [0.6.0b3] - 2026-11-29

> **Experimental third beta; final planned functional beta before stable.**
> Requires Home Assistant **2026.11.0+** (Python 3.14). No new configuration
> migration from 0.6.0b2; the earlier 0.6.0a1 migration still applies to
> older installations. Back up Home Assistant and keep a rollback path.
> Publication and installed-device acceptance are separate gates.

### Added
- Persist the estimated start and duration of locally acknowledged Sleep
  sessions in private, entry-scoped Home Assistant storage. Restore the
  estimated end and remaining minutes after reload or restart only when
  the current Sleep scene and duration match an unexpired record (#243, #262).
- Keep restored estimates display-only. Do not restore control evidence,
  activation windows or overdue diagnostics, or issue new cloud requests.
  Discard incompatible records and remove storage when the entry is deleted,
  including after a failed unload (#262).

### Fixed
- Resolve installation identifiers consistently during initial refresh and
  synchronization rediscovery, preferring the nested installation identity
  over an outer relationship identifier (#197, #252).
- Preserve an explicit Home or Away selection after an ambiguous scene
  write, even if the requested value matches stale displayed state. Keep
  uncertainty scoped to the affected device and reconcile it through applied
  fresh readback without replaying the earlier write (#249, #254).
- Preserve explicit HVAC mode and Number settings after ambiguous writes,
  including Sleep duration and both Away limits. Distinguish known-unsent
  commands, definitive HTTP rejection and cancellation before dispatch from
  potentially accepted writes. Invalidate only the affected overlay and
  reconcile with fresh applied GET evidence (#260, #261).
- Retain the distinction between connection timeout and response timeout
  through the API error boundary, without exposing credentials (#254).

### Changed
- Remove unused synchronization lock injection and consolidate helper imports
  without changing runtime lock ownership or synchronization cadence (#251).
- Complete the staged code-audit remediation and archive the reviewed
  evidence and deferred work (#197, #255).
- Update the locked development test baseline to HA and official
  pytest-homeassistant 2026.11.3, retaining the independent hash-locked
  HA 2026.11.0 minimum. Harden provenance and refresh of the reviewed
  baseline proposal; retain manual review and required CI (#263, #265–#267).

### Security
- Add mandatory Gitleaks PR scanning and a separate reachable-history audit,
  including safeguards against incomplete scanner-owned Git traversal
  (#256, #257–#259).
- Document the accepted WebSocket-only static-RSA TLS compatibility
  limitation for stable as well as prereleases (#60). Certificate and
  hostname verification, minimum TLS 1.2, redirect rejection and normal
  REST TLS remain unchanged. Static RSA lacks forward secrecy; disabling
  this compatibility on the observed server would leave REST fallback.

> **Validation boundary:** Before this version-only preparation, main
> `bb70fc9` passed 1,164 tests per HA lane (92% current, 91% minimum rounded
> coverage), smoke, security and package checks. The staged code audit is
> closed, but these results do not certify the installed b3 ZIP or physical
> equipment. Fresh Marketplace installation, legacy HACS migration, physical
> control/external state convergence and real password-change reauthentication
> remain pending (#121, #191, #101, #105). A restored Sleep estimate cannot
> detect a silent external rearm during downtime. HEAT_COOL remains
> experimental and opt-in. Stable publication requires successful acceptance;
> an additional RC is optional if b3 passes without blocking defects.

## [0.6.0b2] - 2026-11-24

> **Experimental second beta; not stable or fully device-certified.**
> Requires Home Assistant **2026.11.0+** (Python 3.14). No new configuration
> migration is required from 0.6.0b1; the earlier 0.6.0a1 migration still
> applies to older installations. Back up Home Assistant and keep a rollback
> path before upgrading. Publication is a separate manual decision.

### Fixed
- Do not replay potentially accepted device-field PUTs after ambiguous
  responses; retain bounded readback recovery (#197).
- Keep command completions and delayed callbacks scoped to their original
  config-entry runtime, including unload and reload (#197).
- Honor fresh GET recovery demands using evidence captured at dispatch,
  rather than satisfying a new demand with an older in-flight read (#197).
- Preserve power-command order across Climate and Switch, including
  cancellation, superseding requests and uncertain partial wakes (#238).
- End a Sleep session after an eligible OFF observation following ON in
  that session. Selecting Sleep while OFF allows a one-minute activation
  window. Outside it, confirm Home before waking from OFF/Sleep, even if
  automatic cleanup is disabled. Keep the overdue timer diagnostic-only
  (#244).
- Use acknowledged Away overlays when deciding whether to request Home;
  share manual Away exit across Climate and Switch, including direct
  fallback and redundant power requests. Send a necessary OFF first,
  publish its accepted state immediately, and respect newer manual scene
  selections. Preserve independent Away limits and Sleep duration (#246,
  #248).
- Revalidate power and setpoint limits after Home preparation. Keep refresh
  scheduling coalesced and preserve strict Sleep-exit confirmation without
  indefinitely blocking Sleep entry after ambiguous automatic Away exit
  (#248).

### Changed
- Clarify that Away and Sleep are cloud-managed control policies, not
  physical HVAC modes. Distinguish local countdown estimates, cloud
  responses and physical-device validation (#247).
- Remove duplicated control helpers and unused Sleep-helper arguments
  without changing entity identifiers or synchronization cadence (#197,
  #248).
- Update the locked HA/official pytest-homeassistant development baseline
  to 2026.11.2, uv to 0.13.9 and Ruff to 0.17.6. Update pinned CI actions
  and security tooling; retain the independent minimum-HA 2026.11.0 suite
  (#235, #239–#242).

> **Validation boundary:** The integrated functional changes passed 1,050
> tests in each HA suite (91% coverage), security and package checks, and
> independent simulated regression audits. These results concern the code
> before the version-only preparation PR, not an installed beta ZIP.
> Fresh Marketplace installation, legacy HACS migration, broad physical
> control acceptance and real password-change reauthentication remain
> pending (#121, #191). Sleep-session persistence (#243), physical
> cancellation of an earlier cloud Sleep policy (#245), and the narrow
> ordinary scene ACK-loss case (#249) remain separate follow-ups.
> HEAT_COOL remains experimental and opt-in.

## [0.6.0b1] - 2026-11-17

> **Experimental first beta; not stable or fully device-certified.**
> Compared with the published `0.6.0a1` alpha, this candidate changes
> observability only: no new configuration-option migrations, command formats,
> polling defaults or WServer notification thresholds. The inherited
> `0.6.0a1` migration from older versions still applies; back up Home
> Assistant before upgrading. Minimum Home Assistant **2026.11.0**
> (Python 3.14). Publication is a separate manual decision.

### Added
- Expose one enabled-by-default, disableable, read-only diagnostic
  **Synchronization Mode** sensor per cloud device, matching the authoritative
  sanitized SyncManager diagnostics: `push`, `rest_fallback`, `resyncing`,
  `auth_required` and transient `stopped` (#227, #228).
- Update the diagnostic locally on transport, resynchronization and
  reauthentication changes, including a write-side HTTP 401. Use no extra
  REST requests, timers, polling or physical-telemetry freshness updates.
  Localize the sensor name and state labels in all six supported languages.

### Changed
- Document the distinction between cloud PUSH/REST synchronization, HVAC
  operating mode and physical WServer online/offline status; retain
  existing entity IDs, cloud request policy and WServer offline alerts.

> **Validation boundary:** The new sensor's transitions, HA entity lifecycle,
> localization and packaging are covered by automated tests, not by a
> real-device beta installation yet. The owner's previously installed
> `0.6.0a1` on HA 2026.11.2 recovered healthy PUSH after a reported
> reload/restart and Marketplace update, but this is **not** proof of the
> `0.6.0b1` ZIP, fresh Marketplace install, legacy HACS migration,
> physical device convergence or real password-change reauthentication
> (#101, #105, #121, #191). Experimental HEAT_COOL remains opt-in.

## [0.6.0a1] - 2026-11-13

> **Experimental major-feature alpha, not stable or fully device-certified.**
> **Breaking change:** The legacy `scan_interval` option and local
> `sleep_timeout_enabled` Home-display behavior are retired. Backup Home
> Assistant and retain a rollback path before installing this prerelease.
> Requires Home Assistant **2026.11.0+** and Python 3.14. Real Marketplace/HACS
> upgrade acceptance and some physical Sleep edge cases remain pending (#121).

### Added
- Add automatic per-device INFO-driven Pusher synchronization: apply subscribed
  cloud `device` events directly to HA entities without a GET after each INFO.
  Use an initial REST snapshot and bounded interleaved INFO/GET fallback with
  nominal 10-second operation spacing when the push channel is unavailable
  (#190, #101, #191).
- Track Sleep sessions and attempt one serialized `occupied` scene cleanup
  after a same-session ON observation followed by two fresh OFF reports.
  Enable this by default with an explicit `sleep_cleanup_enabled` opt-out
  (#171, #190).
- Allow explicit Sleep rearm from retained raw Sleep/OFF through a guarded
  `occupied → sleep` sequence, and expose ID-free read-only diagnostics for
  repeated reported ON beyond the expected timer plus five minutes.
  Never turn off a device solely from that overdue diagnostic (#190).

### Changed
- **Breaking change:** Retire user-configured `scan_interval` in favor of
  integration-owned INFO/Pusher/recovery cadence; preserve unrelated stored
  entry options, device identifiers and entity unique IDs (#190).
- **Breaking change:** Remove the previous `sleep_timeout_enabled` effective-
  Home display; the legacy setting is discarded when options are saved.
  Presets reflect the raw backend scene, subject to pending local writes.
- Prioritize explicit Home/Away and manual wake over queued automatic Sleep
  cleanup. Preserve the scene on active-Sleep fan, setpoint and supported
  mode adjustments; ambiguous scene writes are not automatically replayed.
- Update the locked development and CI tooling to uv **0.13.8** and Ruff
  **0.17.5** after separate reviewed dependency PRs (#224, #225). This is
  tooling-only; the Home Assistant runtime dependency contract is unchanged.

### Fixed
- Request coalesced GET readback after ambiguous Climate P1/P2/P3/P4/P7/P8
  events, Switch P1 commands and supported device-field PUTs. A cloud GET
  snapshot may be stale and does not establish whether the command applied.
  Never replay an ambiguous command or claim optimistic success; skip a
  known-unsent local cooldown (#218, #219, #221, #222).
- Request readback after ambiguous ordinary Home/Away/Sleep-entry scene PUTs
  without incorrectly activating the special Sleep-exit fence. Prevent
  queued wake/Sleep work and late successful PUTs from recreating unloaded
  entry state, publishing stale overlays, or continuing a second rearm PUT
  after unload (#222).
- Prevent automatic Sleep cleanup from acting on cached startup OFF reports,
  an earlier session's OFF, or telemetry that conflicts with a new selection.
- Fence ambiguous Home/Away exits from raw Sleep, including ON→OFF during
  an in-flight write; preserve safe known-unsent cooldown behavior and request
  recovery after unverified outcomes (#171, #190).
- Ensure protected read-only LAB shutdown closes its owned resources after
  cancellation and counts blocked HVAC controls without counting forbidden
  ordinary reads; normalize HTTP method-override header casing (#190).

### Security
- Enable narrowly scoped certificate/hostname-verified TLS 1.2 static-RSA
  compatibility **only** for the observed DKN Pusher WSS endpoint.
  This negotiated cipher does **not** provide forward secrecy; normal REST
  TLS verification is unchanged (#60, #191).
- Retain bounded authenticated request quotas and non-retried ambiguous scene
  writes. Real INFO/Pusher/fallback was accepted in an isolated read-only
  Home Assistant test; no physical HVAC control was used in that test.

> **Validation boundary:** Two supervised physical five-minute Sleep cycles
> passed on an earlier candidate, and the later manual-write races were
> validated synthetically; neither establishes universal firmware behavior.
> External wall-control latency, native installation/migration, real password-
> change reauthentication and all hardware modes still need separate testing
> (#101, #105, #121, #191). Do not treat 0.6.0a1 as stable-certified.
> An isolated real ten-PUT numerical-field series showed that GET can expose
> updated cloud state before INFO-associated Pusher delivery. This does not
> establish causality, physical hardware convergence, scene/Sleep behavior
> or real timeout outcomes (#197).

## [0.5.0a6] - 2026-11-08

> **Experimental alpha for testing DKN Cloud for Home Assistant; not stable.**
> **Breaking change:** Minimum Home Assistant **2026.11.0** (Python 3.14).
> Earlier HA releases must stay on a compatible older DKN release; the
> published `v0.5.0a5` and stable `v0.4.8` artifacts remain unchanged.
> Back up Home Assistant and preserve a rollback path before upgrading.
> Automated compatibility and package checks pass, but **real-device and
> native Marketplace/HACS migration acceptance remain pending** (#121).
> Select this prerelease explicitly; it is not a stable compatibility claim.

### Added
- Independently hash-lock the minimum Home Assistant 2026.11.0 plus official
  `pytest-homeassistant==2026.11.0` environment and run its full test suite
  on PRs and `main` without reusing the main `uv.lock` graph (#163, #170).
- Document and activate protected `main` and release-tag policies, including
  required CI, CodeQL and immutable release assets (#174, #179).

### Changed
- **Breaking change:** Raise the Home Assistant minimum from 2026.10.4 to
  **2026.11.0**, retire PHACC, and migrate the locked integration tests to the
  matching first-party `pytest-homeassistant` harness (#163, #170).
- Enforce the standard **72-hour maturity window** for uv dependency locks.
  Time-limited HA/pytest exceptions were normalized after the artifacts
  matured; no package versions or hashes changed during cleanup (#175, #184).
- Make the daily compatibility canary and baseline updater test compatible
  stable HA/official pytest pairs independently; the updater only opens
  reviewable PRs, never merging or publishing by itself (#170, #177, #180).

### Fixed
- Harden release preparation against unreviewed snapshots, concurrent asset
  changes and duplicate/overwritten ZIPs; require an exact checked `main`
  commit, locked tests, coverage and a reproducible archive (#176, #178,
  #181, #182).
- Ensure the release ZIP's timestamps are independent of the runner timezone
  and restrict workflow security tooling to mature artifacts (#182, #183).

### Security
- Require verified main-branch checks before draft creation, constrain
  release permissions, protect version tags and prevent rewriting published
  release assets (#178, #179, #181).

> **Known limitations:** Real hardware, native Marketplace installation and
> HACS migration still require acceptance on HA 2026.11 (#121). App-originated
> state refresh (#101), real-account reauthentication (#105) and Sleep lifecycle
> behavior (#171) remain under investigation. HEAT_COOL is experimental and
> opt-in (#154). CI is synthetic and is not physical-device certification.

## [0.5.0a5] - 2026-11-05

> **Experimental alpha for DKN Cloud for Home Assistant. Not a stable release.**
> Minimum supported Home Assistant: **2026.10.4** (Python 3.14).
> Home Assistant **2026.11.0 stable and its built-in Marketplace have not yet
> completed real-device acceptance testing**; do not advertise certified
> 2026.11 compatibility on the strength of CI alone.
> **Back up Home Assistant before installing**, especially when upgrading an
> existing configuration entry. The new alpha is optional and should be
> selected explicitly in HACS/Marketplace; retain a tested rollback path.
> Published `v0.5.0a4` and stable `v0.4.8` remain unchanged.

### Added
- Introduce a validated, draft-first GitHub Release workflow with immutable
  source selection, locked tests, installable ZIP validation, SHA-256 checks,
  safe tag/release handling and manual publication only (#141, #151).
- Add an Actions workflow-security gate (actionlint, ShellCheck, zizmor) and
  expanded regression coverage for auth, failed API writes, malformed
  snapshots, release packaging and cross-platform entity behavior (#148, #144).

### Changed
- Rename the visible integration to **DKN Cloud for Home Assistant** in HACS,
  the Home Assistant manifest, and six translations; prominently identify it
  as an unofficial community integration. Keep approved Daikin assets,
  `airzoneclouddaikin` domain and existing entity identifiers unchanged (#146).
- Replace Black with Ruff formatting and align GitHub Actions with Pollen
  Levels: pinned external Actions, least-privilege permissions, streamlined
  lint/tests/package jobs, reproducible dependencies and security checks
  (#147, #148, #150).
- Consolidate duplicate number payload paths, DKN event builders, Climate
  and Switch power handling, and shared entity-state/preset helpers while
  retaining existing backend command contracts and unique IDs (#158, #159,
  #160).
- Refresh installation and compatibility documentation for Home Assistant
  2026.11's Marketplace without raising the HA 2026.10.4 minimum or changing
  the locked PHACC 0.13.375 test baseline (#162).

### Fixed
- Restore Home Assistant native reauthentication after credential changes;
  validate replacement tokens against authenticated installations and safely
  handle write-side 401 responses, concurrent flows and entry reloads
  (#142, #144).
- Reject malformed backend device snapshots without replacing healthy cached
  state; preserve healthy installations during partial failures and protect
  sensitive values in errors and migration logs (#144).
- Validate the configured scan interval and test entry reload behavior for the
  experimental HEAT_COOL option (#59).
- Restore direct P1 power-switch fallback when the related Climate entity is
  missing, disabled or `unavailable`, instead of treating a no-op dispatch as
  success; retain the existing command format and HA service context (#160).

### Security
- Prevent sensitive data from leaking through failed HTTP writes, auth errors,
  snapshot parsing and migration logging (#144).
- Pin external GitHub Actions to reviewed SHAs and apply explicit privilege
  and injection protections, including the release workflow (#148, #151).

> **Known limitations / acceptance still pending:** Device-state freshness
> after changes in the official app remains under investigation (#101/#102);
> real-account password-change reauthentication still needs field validation
> (#105); HEAT_COOL remains experimental and capability-gated (#154).
> Real-device and Marketplace checks on HA 2026.11 are tracked in #121.
> The official `pytest-homeassistant==2026.11.0` publishing incident
> (upstream #190470) affects optional future test-harness migration (#163),
> **not** DKN's current HA 2026.10.4/PHACC release checks.

## [0.5.0a4] - 2026-10-30

> **Alpha candidate for Home Assistant 2026.11 beta testing.** Not stable.
> Minimum supported Home Assistant: **2026.10.4**.
> Contains the previously prepared 0.5.0a3 changes plus the safety fix below.
> This candidate requires a separately published GitHub prerelease for HACS/Marketplace;
> passing CI or preparing a ZIP is not evidence of an installed or tested release.

### Fixed
- Guard every selectable HVAC mode at the command boundary against the device
  capability bitmask: COOL (P2=1), HEAT (P2=2), DRY (P2=5), FAN_ONLY (P2=3
  only), and experimental HEAT_COOL (P2=4 with opt-in).
- Ignore unsupported or missing/malformed capability selections before power,
  preset or mode commands; do not offer speculative HVAC choices when the mask
  is missing. Continue to display reported mode telemetry independently.
- Add synthetic regression coverage for unsupported direct HA service requests,
  unchanged supported mode selection, and unknown capability masks (#139).

### Validation and known limitations
- CI and synthetic tests passed for the P0 change; behavior on real hardware
  and the Home Assistant 2026.11 beta frontend still requires manual validation.
- External device snapshot freshness (#101/#102), reauthentication (#105),
  and other limitations noted below for 0.5.0a3 remain outstanding.
- The `0.5.0a3` version was prepared but not published as a GitHub Release.

## [0.5.0a3] - 2026-10-30

> **Alpha preview for Home Assistant 2026.11 validation.**
> This is not a stable release. The supported minimum for this candidate is
> **Home Assistant 2026.10.4**; Python 3.14 is required by that HA runtime.

### Breaking compatibility
- Raised the minimum supported Home Assistant from 2026.3.1 to **2026.10.4**.
  Earlier published integration releases retain their own compatibility policy.
- The supported-minimum CI suite is now the independently locked HA 2026.10.4
  test baseline, with a guard against advancing the baseline silently.

### Fixed
- Display reported backend HVAC modes 6 and 7 as combined heat/cool states,
  using cold-side readback for 6 and heat-side readback for 7. Treat both as
  display-only; neither mode is offered as a selectable P2 command.
- Require both an advertised P2=4 capability and the explicit experimental
  opt-in before offering or sending HEAT_COOL. Unsupported requests cannot
  power on the equipment or change the occupancy preset.
- Recognize reported P2=8 as ventilation without writing P2=8. Select
  ventilation with P2=3 only when advertised; a deliberate selection while
  reporting mode 8 can normalize the device to P2=3.
- Reject unsupported ventilation selections before power-on or preset changes,
  with localized errors.
- Validate unoccupied device temperature limits (heat 12–22 °C, cool
  24–34 °C, step 1) on write without altering unexpected backend readings.
- Localize generic event HTTP errors without exposing backend response data.
- Harden diagnostic identifier redaction.

### Improved
- Adopt typed `ConfigEntry.runtime_data` for API/coordinator access from all
  entity platforms while retaining auxiliary state during the lifecycle migration.
- Use typed Home Assistant `Platform` values and bulk platform setup/unload,
  including safe handling of partially failed unloads.
- Add and validate Marketplace-compatible integration packaging, repository
  metadata, local brand assets and the climate/air-conditioning category.
- Reproducible locked test/tooling environment; improve coverage for climate,
  device state, API errors, lifecycle, packaging and privacy.
- Add stable-only compatibility canary and review-only baseline maintenance.

### Known limitations / testing
- External device state synchronization is still under investigation (#101,
  PR #102). The experimental refresh worker is **not** included.
- Password-change reauthentication requires further real-account validation (#105).
- Backend mode 6/7 writes remain disabled pending a supported-device contract.
- The exact Home Assistant 2026.11 prerelease frontend and Marketplace install
  must be checked manually; passing HA 2026.10.4 CI does not establish that.
- See `docs/ha-2026.11-beta-smoke.md` for safe device testing and rollback.

## [0.5.0a2] - 2026-06-27

### Changed
- Refactored duplicated float parsing into the shared `parse_float()` helper.
- Reused `parse_float()` across climate and sensor entities while preserving
  existing rounding behavior: climate temperatures remain unrounded, sensor
  temperatures stay at 1 decimal, and coordinates stay at 6 decimals.
- Migrated HTTP API tests from `aioresponses` to `aiointercept` so the test stack
  remains compatible with newer `aiohttp` versions.
- Kept `pytest-homeassistant-custom-component>=0.13.340` as an open lower bound
  for test coverage against newer Home Assistant pytest stacks.

### Added
- Added unit coverage for comma and dot decimal parsing, invalid values, optional
  precision, `TypeError` handling, and unparseable collections.

## [0.5.0a1] - 2026-06-24

### Changed
- **Breaking change:** Minimum Home Assistant version is now 2026.3.0.
- **Breaking change:** Python runtime baseline is now 3.14+.
- Upgraded tooling baseline: Black `>=26` (target-version `py314`), Ruff `>=0.15`
  (target-version `py314`).
- Updated `AGENTS.md`, `CONTRIBUTING.md`, and `README.md` to reflect Python 3.14+
  and Home Assistant 2026.3.0+ minimum versions.
- Dropped Python 3.13 from CI test matrix; tests now run on Python 3.14 only.
- Bumped `homeassistant` minimum in `hacs.json` to `2026.3.0`.
- Migrated test infrastructure to the Home Assistant custom component pytest
  stack and strengthened coverage to 86 tests.
- Refactored `build_device_info()` into a shared helper in `helpers.py` and
  restored `DeviceInfo` type hints on `device_info` properties across all
  platforms.
- Used `device["id"]` as the stable Device Registry identifier, falling back to
  the coordinator snapshot key when `id` is absent.
- Cleaned up README badge, CI workflows, and local test harness.
- Added CodeRabbit minimatch patterns to protect local Airzone secrets from
  accidental review exposure.

### Added
- Added `testpaths` and `asyncio_mode` config to `pyproject.toml`.
- Added CodeRabbit repository configuration.
- Added local secrets scaffold with secure manual testing documentation.
- Added sanitized backend evidence tooling for safe diagnostics and review.

## [0.4.8] - 2026-03-03

### Changed
- Enable HACS `zip_release` packaging and add validated release ZIP workflows for
  `airzoneclouddaikin.zip`.
- Document dynamic climate `supported_features` behavior (DRY/FAN_ONLY/OFF
  contract rationale) and lock the mode-feature matrix with regression tests.

### Fixed
- Remove orphaned PII sensor entities by unique-id suffix during opt-out cleanup,
  even when coordinator device snapshots are empty.
- Recompute HEAT_COOL capability in the options flow when the cached support flag
  is unknown (`None`) and coordinator data later becomes available.
- Parallelize per-installation device fetches during coordinator updates and keep
  partial results when non-auth installation requests fail.
- Preserve cancellation semantics during parallel device fetches by propagating
  cancelled installation requests immediately.
- Avoid logging installation identifiers during per-installation fetch errors to
  keep coordinator logs free of sensitive metadata.
- Treat initial partial installation refreshes as update failures and retain the
  last successful per-installation snapshot on later transient errors.
- Scope removed-device notification cleanup during partial refreshes so only
  installations refreshed successfully are considered for removal handling.
- Prune cached per-installation device maps when installations disappear from the
  backend relations snapshot.

## [0.4.7] - 2026-02-06
### Fixed
- Add dedicated handling for /events HTTP 423 ("machine not ready") with translations.
- Avoid JSON parsing for empty application/json responses (e.g., HTTP 204).
- Normalize backend power parsing in the power switch to avoid redundant P1 writes.
- Ensure coordinator refresh coroutines are scheduled after sleep-expiry cleanup
  and post-write refresh delays.

## [0.4.6] - 2026-01-20
### Fixed
- Align `/devices` writes for sleep time and unoccupied min/max with the backend
  contract by sending root-level payloads.

## [0.4.5] - 2026-01-17
### Fixed
- Dismiss offline/online notifications on successful unloads to prevent stale UI.
- Clear online-banner cancel handles defensively during state transitions and unload.
- Clean up notify state for removed devices to prevent stale notifications and timers.
- Ensure notification state cleanup runs on successful empty updates to prevent stale
  offline/online banners and orphaned timers when the device list becomes empty.
- Fall back to default notification templates if a localized template is malformed.
- Warn once per notification kind when malformed templates trigger a fallback.
- Clear fallback-warning suppression after the last unload so reloads can surface warnings.

## [0.4.4] - 2026-01-11
### Fixed
- Fix offline/online persistent notifications (no crashes in coordinator listener).
- Safe template formatting for translated notification strings (missing placeholders never crash).
- Use Home Assistant persistent_notification API correctly.
- Cancel stale scheduled online-banner dismissals to prevent race conditions during connectivity flapping.
- Avoid leaking credentials in event error chains/logging.

### Added
- Declare persistent_notification as a manifest dependency.
- Add regression tests for offline/online notification behavior (formatting, debounce, and timer cancellation).

## [0.4.3-alpha2] - 2025-12-28
### Added
- Expose the optional sleep timeout auto-clean setting during initial setup (Config Flow).

### Changed
- Prevent concurrent sleep-expiry cleanup tasks from overlapping.
- Prune stale sleep session tracking entries for removed devices.
- Harden backend parsing for scenary/power edge cases.

### Fixed
- Cancel sleep expiry cleanup tasks on unload/reload.
- Await post-cleanup coordinator refreshes so UI updates immediately.
- Fix coordinator refresh scheduling (async_request_refresh is a callback, not awaited).

## [0.4.3-alpha1] - 2025-12-25
### Added
- Auto-exit stale sleep scenary before Home Assistant wake actions and expose sleep sessions
  as Home after the configured timeout when the new opt-in option is enabled.
- Backend cleanup attempt for expired sleep sessions to clear the scenary label once per
  session.

### Changed
- Documented sleep scenary semantics and timeout cleanup behavior alongside the new release
  version.
- Refined expired sleep scenary cleanup logging to distinguish HTTP errors, timeouts, and
  unexpected failures.
- Centralized auto-exit sleep handling across climate and power switch entities.
- Improved warning logs for unexpected errors by including full tracebacks (exc_info=True).
- Added unit tests covering the sleep auto-exit helper to prevent regressions.
- Apply sleep timeout expiry only after backend power reports the unit is off.
- Replace Ellipsis placeholders in test stubs with pass for consistency.
- Improve debug logging when auto-exit sleep is skipped due to missing API handle.
- Deduplicate coordinator refresh requests after expired-sleep cleanup.
- Added CONTRIBUTING notes clarifying Python 3.14 tooling requirements and the Home
  Assistant runtime baseline (Python >= 3.13.2).
- Improved sleep session tracking to avoid resetting the cleanup guard flag outside of new
  sleep sessions.

### Fixed
- Persist the Sleep timeout handling option from the options flow so the opt-in feature is stored
  on the config entry.
- Retry expired-sleep backend cleanup after transient failures by marking the session as cleaned
  only when the scenary update succeeds.

## [0.4.2] - 2025-11-24
### Added
- Added French, Portuguese, Italian, and German locale files covering configuration flows,
  options, exceptions, and connectivity notifications.
- Added a regression test to ensure every translation file mirrors the English keyset so new
  strings are not left untranslated.

### Changed
- Updated integration metadata to version 0.4.2.

## [0.4.1] - 2025-11-24
### Added
- Optional HEAT_COOL (P2=4) exposure in climate entities when the modes bitmask advertises
  index 3 and the new “Enable experimental HEAT_COOL mode” toggle is enabled. The integration
  routes setpoints to P7 and fan speeds to P3 while in this experimental mode.
- Diagnostic sensor `heat_cool_supported` derived from the modes bitstring so installers can
  verify HEAT_COOL compatibility from Home Assistant.
- Added diagnostic sensor `preset_mode` to expose the current scenary as a history-friendly
  preset value (`home/away/sleep`).

### Changed
- Options UI keeps the HEAT_COOL toggle visible at all times and clarifies that the opt-in only
  becomes active once a compatible installation is detected.
- Tooling: retarget Black formatting to Python 3.14 using Black 25.9's `py314` target flag
  (currently accepted even if not yet officially documented) and keep Ruff aligned.
- Rename the experimental P2=4 mode to `HVACMode.HEAT_COOL` throughout the integration and ensure
  fan/temperature writes always use the cold path (P7/P3). Historical changelog entries that
  referenced the former automatic label refer to this same experimental mode.
- Document the HEAT_COOL opt-in policy in `info.md`, remove the previous automatic terminology, and surface the
  updated options-flow toggle copy (EN/ES) that calls out the P7/P3 routing.
- Power switch service now proxies the sibling climate entity for consistent away handling,
  optimistic overlays, and refresh semantics while retaining a direct P1 fallback when the climate
  entity is disabled or missing.
- Post-write refresh scheduling is coalesced per config entry to avoid redundant refresh bursts
  after consecutive commands.
- All write paths (climate, switch fallback, numbers) share a per-device asyncio.Lock to serialize
  command ordering when UI and automations issue concurrent updates.
- Added climate unit tests that lock HEAT_COOL exposure behind device capability and the
  experimental opt-in flag.
- Added diagnostics regression coverage to ensure tokens, MAC addresses, and GPS coordinates remain
  redacted.
- Added switch regression coverage for timeout resilience, `HomeAssistantError` fallbacks, missing
  climate proxies, unexpected exceptions, and `_send_event` warning propagation.
- Clarify the config entry setup docstring now that migrations are handled separately.
- Bump integration version metadata to keep documentation and manifest aligned.
- Promote the 0.4.1 series to Release Candidate status with no functional changes since 0.4.1a10.
- Capture the changelog formatting updates and align metadata for the next release candidate.

### Fixed
- Schedule persistent notification create/dismiss coroutines from the coordinator listener so
  offline/online banners appear reliably in Home Assistant.
- Prevent optimistic overlay expiration guard from raising `TypeError` on Python 3.11+ by replacing
  the union-based `isinstance` check with a tuple-based guard.
- Ensure config entries store normalized unique IDs, abort duplicates in the config flow, and
  migrate existing installs to the new identifier scheme.
- Fix the config entry migration to bump versions via Home Assistant's update helper, preventing
  startup crashes from direct assignment.
- Ensure config entry unload preserves integration state when any platform raises.
- Warn when a platform unload reports failure and leave scheduled callbacks untouched so partial
  teardowns stay visible.
- Document the fallback offline/online notification copy so translations remain the single source of
  truth.
- Log cancel-handle failures at debug level during unload so resilient cleanup still leaves a trace
  for debugging.
- Elevate `ServiceNotFound` logs in the power switch to warning level so removed or renamed climate
  proxies remain visible while the entity falls back to direct P1 control.
- Guard `_send_event` with climate-style warning logs and exception propagation to distinguish P1 API
  failures from proxy failures.
- Always cancel per-entry scheduled callbacks and clear transient locks during config entry unload,
  even when some platforms fail to unload, to avoid dangling timers while still preserving partial
  teardown state.
- Guard config entry unload cleanup behind bucket existence checks so missing buckets no longer
  raise, ensuring cleanup only runs when the entry data is present.
- Reject empty or whitespace-only emails in the config flow before assigning unique IDs or attempting
  login, preventing invalid identifiers and unnecessary API calls.
- Normalize the username for every redisplayed config form to remove whitespace-only input and keep
  defaults consistent across all error cases.
- Validate missing or empty passwords defensively before attempting login to avoid unnecessary API
  calls and potential KeyErrors during tests.
- Keep the config flow input handling aligned with Home Assistant naming conventions and document
  the shallow copy used to normalize form defaults.

## [0.4.0] - 2025-11-02
### Changed
- Options guardrails: `scan_interval` now constrained to 10–30 s (default 10).
- Remove `stale_after_minutes` from Options/UI; connectivity uses a fixed 10-minute staleness
  threshold plus a 90 s debounce for notifications.
- Runtime clamps `scan_interval` to 10–30 s even if Options are bypassed.
- Device Registry: pass `connections` via the `DeviceInfo` constructor using
  `CONNECTION_NETWORK_MAC` across all platforms (climate, binary_sensor, sensor, switch, number).
  Avoid post-construction mutation of `DeviceInfo`.
- `device_info` now returns a `DeviceInfo` object for HA’s device registry.
- Remove all migration paths. From now on, the integration stores the token at rest in
  `entry.options['user_token']` from day one; `entry.data` contains only the username. No fallback to
  `entry.data` remains.
- Climate now exposes native `preset_modes` (`home`, `away`, `sleep`); the legacy `select.scenary`
  entity is removed. Update automations to use `climate.set_preset_mode`.
- README: document the fixed offline threshold/debounce used for connectivity checks and
  notifications.
- info.md: clarify that device field updates (`sleep_time`, unoccupied limits) must be sent inside
  the `{"device": {...}}` payload.
- Bump **Python floor to 3.14** for development and CI (format/lint). Set `requires-python =
  ">=3.14.0"` and update Black/Ruff `target-version` to `py314`.
- Centralized optimistic overlay and numeric clamping in `helpers.py`, applying adaptive TTLs and
  shared refresh scheduling across climate, number, and switch entities for consistent UI behavior
  after writes.
- Localize the 422 control error and connectivity notifications via EN/ES translation strings
  (reauth banners unchanged).
- Adjust translation keys to Hassfest-supported buckets (`exceptions` / `issues`) so localization
  passes validation.

### Fixed
- Align the coordinator offline detection helper with `INTERNAL_STALE_AFTER_SEC` so binary sensors
  and notifications rely on the same 10-minute threshold.
- Wrap number-entity writes in the expected `{"device": ...}` envelope to satisfy the
  `/devices/<id>` API contract.
- Purge passwords from memory immediately after login/reauth via the new
  `AirzoneAPI.clear_password()` helper and config flow usage.
- Options flow always merges with existing options, preserving hidden keys (notably `user_token`) and
  avoiding accidental credential loss.
- config_flow: preserve hidden options (`user_token`) when saving Options to avoid post-restart auth
  failures.
- config_flow: reauth flow robustly resolves the target entry even if `entry_id` is missing from the
  context, ensuring the password UI appears.
- config_flow: avoid hard imports of optional locals at import time to prevent rare 500 errors when
  modules aren’t ready.
- climate: write preset modes (`home`, `away`, `sleep`) via the canonical
  `api.put_device_fields(device_id, {"device": {"scenary": <value>}})` path. Removed legacy
  fallbacks to deprecated scenary helpers. Optimistic scenary state is kept and invalidated on backend
  mismatch.
- Cancel `async_call_later` handles on unload to avoid potential leaks.
- Clean imports/consts after removing `stale_after_minutes`.
- Sensors: avoid using the Python 3.11 `types.UnionType` syntax with `isinstance()` so
  `machine_errors` lists/tuples never raise `TypeError` and are rendered as CSV strings.

### Security
- Password is never persisted; it is used transiently for login/reauth and wiped from memory as soon
  as possible.
- Clarification: we **do not rely on or promise encryption at rest** for `config_entries` (`data` or
  `options`). We keep the token in `entry.options` for structural reasons (separation from identity
  data) and to reduce churn when editing options.

## [0.3.16a1] - 2025-10-28
### Added
- Climate: Fan modes normalized when `availables_speeds == 3` — the UI shows `low / medium / high`.
  Other devices keep numeric labels (`1..N`). No behavior change in DRY/OFF (fan selector hidden).
### Changed
- New diagnostic sensor: `fan_modes_normalized` (True/False) to indicate whether the UI uses common
  labels (`low/medium/high`) or numeric ones (`1..N`).

### Changed
### Security
- Diagnostics: expanded static redaction set (owner_id, installer_email/phone, postal_code,
  device_ids, serial/uuid) and defensive regex for owner/installer/phone/postal.
### Changed
- Service call 422 text switched to neutral English: "DKN WServer not connected (422)".
- Sensors: parse timestamps using `dt_util.parse_datetime` and return timezone-aware datetimes with
  `dt_util.as_local` for correct TZ/DST handling in Logbook/History.
- `binary_sensor`: use `dt_util.parse_datetime` + `dt_util.as_utc` for `connection_date` parsing
  (aligned with `__init__.py`, safer across TZ/DST and formats).
- `airzone_api`: add a single retry on `TimeoutError` with short backoff (does not affect
  401/reauth; 429/5xx logic unchanged).
- `climate`: `min_temp`/`max_temp` now use **per-mode** limits (cold/heat); in `OFF/FAN_ONLY/DRY` a
  **neutral** combined range is returned (UI hides temperature in those modes).
- `airzone_api`: use `API_LOGOUT` constant for the sign-out endpoint (coherence/DRY, no runtime
  change).
- Centralized **User-Agent** handling in the HTTP helper: removed redundant per-endpoint headers.
- `HEADERS_EVENTS` no longer carries `User-Agent` (the global UA is injected by `_request()`).
- Removed `HEADERS_DEVICES` and stopped passing extra headers in `fetch_devices()`.
### Added
- `climate`: advertise `TURN_ON`/`TURN_OFF` in `supported_features` (on/off already implemented).
- EN/ES translations for Config/Options flow: field labels, steps, errors, aborts.
### Fixed
- Properly **unsubscribe** the connectivity listener on reload/unload to avoid leaks.

### Changed
- Added persistent notifications for ES.DKNWSERVER connectivity: - One **offline** banner per device
  (deduplicated by a stable `notification_id`). - **Auto-dismiss** of the offline banner when the
  device comes back online. - Short **“back online”** banner that closes automatically after ~20s.
- Reuses existing `stale_after_minutes` option to decide offline state.
- Includes a 90s debounce to reduce flapping and avoids exposing any PII.

## [0.3.14] - 2025-10-27
### Changed
- **Reauth flow:** added a **60s UI timeout** on the reauthentication login step. This prevents the
  form from hanging indefinitely if the tab is left open or the network stalls.
- **AirzoneAPI:** implemented a **safe `__repr__`** that masks the email and never prints the token,
  protecting against accidental `repr()` in logs or traces.

## [0.3.13] - 2025-10-27
### Changed
- **Resilience:** GET endpoints (`fetch_installations`, `fetch_devices`) now use the same **backoff
  with jitter** as writes for **429/5xx** (HTTP **401** still propagates to reauth).
- **Async correctness:** explicitly **re-raise `asyncio.CancelledError`** in setup/migration and
  coordinator update so HA cancellations (reload/stop) are not turned into
  `NotReady`/`UpdateFailed`.

## [0.3.12] - 2025-10-24
### Changed
- **Sensors:** `*_last_connection` (timestamp) is now **disabled by default** for new installs to
  reduce Activity/Logbook noise. (Binary `WServer Online` unaffected.)
- **Manifest:** removed unused `after_dependencies: ["http"]` and bumped version to **0.3.12**.
- **Networking:** slightly more generic browser **User-Agent** (`Chrome/130`) to reduce
  fingerprinting while preserving compatibility.

## [0.3.11] - 2025-10-22
### Security
- Switched to **token-only** storage: the integration no longer persists the account password in the
  config entry.
- Added **Reauthentication flow**: on HTTP 401 the integration prompts reauth and updates the stored
  token (the password is never kept).
- **Migration**: legacy entries with a stored password attempt a **one-time login** on startup to
  obtain a token and purge the password. - If the login **fails due to invalid credentials**, a
  **reauth** is requested. - If the login **fails due to transient errors** (network/429/5xx),
  reauth is **not** shown; Home Assistant retries later.
- Diagnostics hardening: kept static redaction and added a regex-based redaction pass for
  future-sensitive keys.

## [0.3.10] - 2025-10-21
### Removed
- Duplicate sensors `sleep_time` and `scenary` to avoid `unique_id` collisions with
  `number.sleep_time` and `select.scenary`. Values remain available via Number/Select entities.

### Added
- `binary_sensor.<id>_wserver_online` (connectivity), enabled by default.
- `sensor.<id>_last_connection` now enabled by default (timestamp).
- Options: `stale_after_minutes` (default 10, range 6–30).

### Changed
- If you had `sensor.*_sleep_time` or `sensor.*_scenary` previously, they may appear as
  restored/unavailable entries in the registry. You can safely remove them from the UI.
- Clearer UX on write failures: POST `/events` returning **422** now raises
  `HomeAssistantError("DKN WServer sin conexión (422)")` for better visibility in HA UI.
- This release does not change any runtime behavior or API calls; it only improves logging hygiene
  to protect secrets.

### Security
- Avoid logging `ClientResponseError` objects which may embed full request URLs with sensitive query
  parameters (user_token/user_email). Now logs only method, masked path, and HTTP status code in
  `airzone_api.py`.
- In `config_flow.py`, stop interpolating the exception object on login failures to prevent
  accidental leakage of request URLs in logs.

## [0.3.9] - 2025-10-16
### Added
- `climate`: support for Home Assistant `preset_modes` (`home`, `away`, `sleep`) mapped to backend
  `scenary` (occupied, vacant, sleep). Idempotent writes with optimistic TTL.
- `climate`: exposes `current_temperature` (°C) from coordinator `local_temp` for better UI parity
  (read-only, no optimistic cache).

### Changed
- `climate`: always include `PRESET_MODE` in `supported_features`. No auto-forcing scenary after
  other writes (reflect backend truth on refresh).
- Configuration values like `sleep_time` and unoccupied min/max limits remain exposed via `number.*`
  entities for now.
- `climate`: when the user triggers an active command (turn_on, set_hvac_mode!=OFF, set_temperature,
  set_fan_mode) while `preset_mode` is `away`, the entity now automatically switches scenary to
  `occupied` (`preset_mode` → `home`) before sending the command. This avoids backend auto-shutdowns
  that can occur in `vacant`.
- Kept the `select.scenary` entity to avoid breaking changes. The entity is now categorized under
  **Configuration** so it appears next to `number.*` settings (e.g., `sleep_time`, unoccupied
  min/max limits). Scene control remains available both via `climate.preset_modes` and
  `select.scenary`. For new automations, we recommend using `climate.set_preset_mode` for consistency
  with Home Assistant's climate presets.
- Centralized optimistic timings in `const.py` (`OPTIMISTIC_TTL_SEC = 2.5`,
  `POST_WRITE_REFRESH_DELAY_SEC = 1.0`). `climate` and `switch` now use these shared constants for
  optimistic TTL and post-write delayed refresh. `number` and `select` use the shared
  `OPTIMISTIC_TTL_SEC` while keeping their immediate refresh flow (only TTL changed).
- Switch: use `hass.loop.time()` directly for optimistic TTLs (removed local `_now()` wrapper) to stay
  consistent with climate/select/number. No behavior change.
- Device registry: unified manufacturer label to `Daikin / Airzone` across switch/number/select.
- Numbers: `sleep_time` now uses `UnitOfTime.MINUTES` for UI consistency (sensor already used
  minutes).
- **types:** Parameterized `CoordinatorEntity` with `AirzoneCoordinator` across all platforms to
  improve IDE/linters hints (`coordinator.api`, typed `coordinator.data`). Added local type
  annotations for `coordinator` in `async_setup_entry` where applicable to strengthen typing without
  altering behavior.
- Binary sensor: use `const.MANUFACTURER` for Device Registry consistency (metadata only).
- Device Registry metadata unified across all platforms: `manufacturer` from constant `MANUFACTURER`;
  `model` from device `brand` (fallback `"Airzone DKN"`); `sw_version` from device `firmware`
  (fallback `""`); `name` from device `name` (fallback `"Airzone Device"`). Added `connections` with
  MAC when available to ensure entities group under the same Device. Affected files:
  `climate.py`, `sensor.py`, `switch.py`, `number.py`, `select.py`, `binary_sensor.py`. *No runtime
  changes.*
- Logging: mask HTTP paths in debug logs (no query string and only the first path segment).
- Sensors: `sleep_time` now uses `device_class=duration` with unit `min` for better UI consistency
  (the `number` entity remains unchanged).
- Bump from 0.3.9a11 to 0.3.9 (stable).

### Fixed
- `climate`: reflect backend scenary changes promptly by expiring the optimistic cache on coordinator
  updates and when TTL elapses.
- API: 401 re-login no longer retries with the stale token. After refreshing the token we rebuild
  auth params, so the retry uses the new token.
- Setup: wrap `login()` with `ConfigEntryNotReady` for network/server errors (clean recovery on
  startup).
- number/select: correct DeviceInfo usage (return dict / assign `connections` properly) to prevent
  runtime TypeError.
- Binary sensor: defensive guards when iterating the coordinator snapshot and reading the device.

### Security
- Sensors: stricter PII cleanup — remove entities only by exact `unique_id` match; legacy suffix
  fallback removed to prevent overmatching.

## [0.3.8] - 2025-10-11
### Changed
- CI: Run on Python 3.13 (latest patch) with a guard step enforcing `>= 3.13.2`.
- Tooling: Set Black/Ruff `target-version` to `py313`; add `requires-python = ">=3.13.2"`.
- Tooling: Remove `tool.black.required-version` from `pyproject.toml` to align with CI
  (`black==25.*`) and prevent version mismatch failures.
- Docs: Update README to reflect Python 3.13.2+, HA 2025.5+ compatibility, and 30s request timeout.
### Security
- Confirmed GitHub CodeQL code scanning is enabled (no duplicate workflow).
### Changed
- Use `actions/checkout@v5`; keep owner guard in Auto Format push step to avoid failures on forks.

## [0.3.8a4] - 2025-10-04
### Changed
- Switch: use Home Assistant event loop clock (`hass.loop.time()`) for optimistic TTLs instead of
  `time.monotonic()`, aligning with HA schedulers and easing testing.
- Switch: cancel the delayed refresh handle to avoid stacked/late callbacks and use conservative
  idempotency for P1 ON/OFF (skip redundant commands when the requested power state is already
  active, considering optimistic TTL and backend snapshot).
- **API (auth/conn):** - `login()` now returns `False` **only** for HTTP 401 (invalid credentials)
  and **raises** on network errors or 5xx responses. This lets the config flow show the correct
  message (`invalid_auth` vs `cannot_connect`). - Write endpoints (`/events`, `/devices/{id}`) now
  use limited **exponential backoff with jitter** for HTTP 429/5xx, include a short **cooldown**
  after 429 (respecting `Retry-After` when present), and perform a **single re-login** on the first
  401 before retrying once.
- Climate: add conservative idempotency for P1 power commands (skip redundant ON/OFF when optimistic
  TTL or backend snapshot already match the requested state).
- Number/Select: early-return idempotency when the requested value/option already matches the
  effective state (considering optimistic TTL first).
### Added
- Optional Number entities for unoccupied limits: - `number.min_temp_unoccupied` (12–22 °C) -
  `number.max_temp_unoccupied` (24–34 °C)
- Root-level PUT to `/devices/<id>` with optimistic/idempotent updates.

## [0.3.8a3] - 2025-10-03
### Fixed
- Climate: cancel scheduled delayed refresh when the entity is removed, and prevent stacked
  callbacks by cancelling the previous handle before scheduling a new one. This avoids spurious
  refreshes after teardown.
### Added
- **Diagnostics**: new `diagnostics.py` to provide a sanitized snapshot of the config entry and
  coordinator state. PII and secrets (email, token, MAC, PIN, GPS, etc.) are redacted via
  `async_redact_data`.
### Changed
- **number.py / select.py**: use Home Assistant event loop clock (`hass.loop.time()`) for optimistic
  TTLs to align with HA schedulers and simplify testing.
- **sensor.py**: introduce internal `_is_pii` marker and strengthen opt-out cleanup: remove PII
  sensors by exact `unique_id` (computed as `device_id + '_' + attribute`) and keep a legacy
  suffix-based fallback for pre-existing entries.

## [0.3.8a2] - 2025-10-01
### Changed
- HTTP timeout raised to **30s** (from 15s) to better align with HA defaults and slow links.
- Coordinator is now a small **typed subclass**, exposing `api: AirzoneAPI` without ad-hoc
  attributes.
### Fixed
- Climate: **idempotent** `async_set_hvac_mode` — if the requested mode is already active and power
  is ON, skip sending redundant `P2`.
### Changed
- README/info: updated networking section to reflect the 30s timeout.
- Pre-release version formatted as `0.3.8a2` to ensure proper ordering in HACS.

## [0.3.8a1] - 2025-09-30
### Changed
- HTTP: Centralized browser-like User-Agent and endpoint-specific minimal headers. - GET `/devices`:
  only `User-Agent` (matches cURL usage). - POST `/events`: `User-Agent`, `X-Requested-With`,
  `Content-Type`, `Accept`.
- Internals: Default request headers are now minimal; endpoint-specific headers are injected where
  required.

## [0.3.7] - 2025-09-28
### Fixed
- switch: ensure stable device identifier even when coordinator snapshot is empty at startup
  (fallback to `self._device_id`).
- climate: do not swallow API errors; `_send_p_event()` now re-raises (except `CancelledError`).
  Callers only apply optimistic state and schedule refresh after a successful send, preventing
  “phantom success” in the UI.
- Moved `import time` to module level in `select.py` and `number.py` to avoid per-read imports in
  entity properties and improve async hygiene.
### Changed
- `P2=4 (HEAT_COOL)` remains an experimental opt-in; documentation for the toggle will be added
  when implemented.

## [0.3.7a11] - 2025-09-27
### Changed
- Presets UI: `scenary` now appears under **Controls** (entity_category=None) and `sleep_time` now
  appears under **Configuration** (entity_category=CONFIG) for clearer organization.
- No other logic changes: unique IDs, optimistic updates, and coordinator refresh behavior remain
  the same.

## [0.3.7a9] - 2025-09-27
### Added
- Binary Sensor: new `device_on` (device_class: power), enabled by default and non-diagnostic.
  Mirrors the backend `power` field with robust normalization for dashboards/automations. No I/O in
  properties; reads from the coordinator snapshot.
### Changed
- Core: `__init__.py` now always loads the `binary_sensor` platform (minimal change—no other
  behavior altered).
### Changed
- Presets (`select`/`number`) remain always loaded as of 0.3.7-alpha.8.
- No translation updates in this build.

## [0.3.7a8] - 2025-09-27
### Changed
- Presets are now **always loaded** from `__init__.py` (`select.py` and `number.py` are forwarded
  unconditionally). The previous `enable_presets` toggle is ignored by setup.
- Options: removed **`enable_presets`** from the config & options flow. Presets (select/number) are
  now always loaded (per previous step), so the flag is no longer needed.
- Options UI now only exposes **`scan_interval`** (min 10s) and **`expose_pii_identifiers`**.
- Sensors: extended the **non-diagnostic whitelist** to `{local_temp, mode_text, cold_consign,
  heat_consign, cold_speed, heat_speed}` so these show under regular *Sensors* instead of
  *Diagnostics*.
### Added
- Sensors: added **slats** telemetry as **diagnostic disabled-by-default** (`ver_state_slats`,
  `ver_position_slats`, `hor_state_slats`, `hor_position_slats`, `ver_cold_slats`, `ver_heat_slats`,
  `hor_cold_slats`, `hor_heat_slats`).
### Changed
- Defaults preserved: `power (raw)` remains diagnostic **enabled**; `units`, `update_date`,
  `connection_date` remain diagnostic **disabled**.
- PII cleanup remains **narrow** (removes only sensors whose unique_id ends with a PII attribute) to
  avoid deleting non-PII entities.

## [0.3.7a7] - 2025-09-25
### Fixed
- Options: restored `enable_presets` (select/number) by reading from `options` **and** falling back
  to `data` during setup.
- Sensors: `power` is now enabled by default; `units`, `update_date` and `connection_date` remain
  disabled by default (documented).
- Privacy: hardened PII cleanup when `expose_pii_identifiers` is disabled, ensuring non-PII sensors
  are unaffected.
### Changed
- Home Assistant does not retroactively disable already-created entities when defaults change. If
  `units/update_date/connection_date` appear enabled from previous versions, disable them from the
  UI or remove the entities so they are re-created with the new defaults.

## [0.3.7a6] - 2025-09-25
### Added
- Privacy: automatic cleanup of PII sensors when `expose_pii_identifiers` is disabled (entities are
  removed from the Entity Registry on entry reload).

## [0.3.7a5] - 2025-09-25
### Added
- Sensors: new `status`, `mode` (raw), and derived `mode_text` (maps 1→cool, 2→heat, 3→fan_only,
  4→auto/heat_cool, 5→dry; unknown otherwise), all enabled by default.
- Sensors: `min_limit_cold/max_limit_cold/min_limit_heat/max_limit_heat` and
  `min/max_temp_unoccupied` are now enabled by default; all temperature-like sensors display **1
  decimal** for consistency.
- Sensors: `update_date` and `connection_date` added as `timestamp` (disabled by default).
- Privacy/PII: sensors for `mac`, `pin`, `installation_id`, `spot_name`, `complete_name`,
  `latitude`, `longitude`, and `time_zone` are created **only when** the new
  `expose_pii_identifiers` option is enabled; when enabled they are **on by default** and are
  **not** marked as diagnostic.
- Sensor: `ventilate_variant` (diagnostic, enabled by default) derived from the `modes` bitmask;
  values: `"3"` (preferred), `"8"` (fallback), or `"none"`.
### Changed
- Sensors: `progs_enabled` is enabled by default.
- Formatting: all temperature/setpoint/limit/unoccupied values are parsed safely and rounded to
  **one decimal**.
- Sensor: `mode_text` mapping extended to include P2=6 (`cool_air`), P2=7 (`heat_air`), and P2=8
  (`ventilate (alt)`), keeping existing mappings for 1/2/3/4/5.
### Security
- Config/Options: added `expose_pii_identifiers` opt-in flag (stored only; PII is never logged or
  included in diagnostics).
### Changed
- Disabling `expose_pii_identifiers` stops providing PII sensors on next reload; any previously
  created PII entities remain in Home Assistant's entity registry (standard behavior) and can be
  removed manually from the UI if desired.

## [0.3.7a4] - 2025-09-23
### Added
- Options Flow for editing **scan_interval** and **enable_presets** from the UI.
### Fixed
- Missing “Options” menu in the integration due to `async_get_options_flow` not being defined on the
  `ConfigFlow` class.
- Ensured `config_flow.py` is complete and Black/Ruff compliant (no truncated lines).

## [0.3.7a3] - 2025-09-22
### Fixed
- Options Flow now shows correctly: `async_get_options_flow` moved to module level in
  `config_flow.py`.
- Robust installation parsing in `__init__.py` (handles both `installation.id` and
  `installation_id`).
- `airzone_api.login()` now accepts tokens at either `resp.user.authentication_token` or
  `resp.authentication_token`.
### Added
- Options editable post-setup: `scan_interval` and `enable_presets`.
- Conditional loading of `select` (scenary) and `number` (sleep_time) platforms when
  `enable_presets` is enabled.
- Optimistic UI for scenary and sleep_time entities.
### Changed
- Defensive checks to avoid loading optional platforms when files are missing.

## [0.3.7a2] - 2025-09-22
### Fixed
- Options Flow registration: moved `async_get_options_flow()` to the `ConfigFlow` class so the
  **Options** button appears and the flow is callable by Home Assistant.
- Runtime settings now read from `entry.options` (with fallback to `entry.data`), so `scan_interval`
  and `enable_presets` actually take effect after editing options.
### Changed
- Added an options update listener to **reload the entry** when options change.
- Conditional platform loading: `select` and `number` are now loaded only when `enable_presets` is
  enabled.

## [0.3.7a1] - 2025-09-22
### Added
- Options flow: `enable_presets` flag and editable `scan_interval` (min 10s).
- `airzone_api.put_device_fields()`: generic PUT `/devices/<id>` helper with retries/backoff and
  PII-safe logging.
- `airzone_api.put_device_scenary()` and `put_device_sleep_time()` built on the generic PUT.
- `select.py`: Scenary control (`occupied` / `vacant` / `sleep`) using the API helper, with
  optimistic UI.
- `number.py`: Sleep timer control (`sleep_time` 30..120, step 10) using the API helper, with
  optimistic UI.
### Changed
- Presets (select/number) are optional: entities are enabled-by-default only if `enable_presets` is
  set; otherwise they are created disabled so users can enable them manually if desired.
### Fixed
- Ensured no PII in logs for all new PUT flows, consistent with existing API client behavior.

## [0.3.5a5] - 2025-09-18
### Added
- Climate: implement `async_turn_on`/`async_turn_off` mapped to `P1` with optimistic state and short
  post-write refresh.

## [0.3.5a4] - 2025-09-17
### Changed
- Climate: enforce integer UI step for target temperature by adding `target_temperature_step = 1.0`
  while keeping `precision = PRECISION_WHOLE`. This guarantees 1°C increments in UI to match device
  capabilities.

## [0.3.5a3] - 2025-09-16
### Fixed
- Sensors: `machine_errors` now reports **"No errors"** when the backend returns a null/empty value,
  instead of showing `unknown`. If a list of errors is returned, it is rendered as a comma-separated
  string; other values are shown as-is. No other sensor behavior changed.
- Prevent crash on entity setup caused by `climate.supported_features` returning a plain `int`. Now
  it always returns a proper `ClimateEntityFeature` bitmask, avoiding `TypeError: argument of type
  'int' is not iterable` on recent HA versions.
- Sensors: `local_temp` (and also `cold_consign` / `heat_consign`) could show as `unknown` when the
  backend returned decimal values (e.g. "23.5"). Parsing now uses `float(...)` instead of
  `int(...)`, restoring proper readings without altering entity names or structure.
- Climate: restore correct `/events` payload using `{"cgi":"modmaquina","device_id":...,
  "option":"P#", "value":...}`. Commands (power/mode/temp/fan) now operate reliably, mirroring the
  switch entity's format.
- Climate: parse `target_temperature`, `min_temp`, and `max_temp` as floats (accepting `"24.0"` or
  `"23,5"`). This prevents `unknown` setpoint values and avoids falling back to default limits when
  the backend returns decimal strings. Clamping for P7/P8 remains integer-based, and payload still
  sends `"NN.0"`.
### Changed
- Rebalanced default sensors: core ones enabled by default again (e.g., `local_temp`, scenary,
  speeds, consigns); extra diagnostics remain opt-in to reduce noise and protect privacy.
- Climate: interpret `device["modes"]` as a *bitstring* (positions P2=1..8) instead of an integer
  bitmask; fallback to exposing COOL/HEAT/FAN_ONLY/DRY when missing.

## [0.3.5a2] - 2025-09-16
### Added
- Diagnostic sensors for **MAC Address** and **PIN** (disabled by default).
- Timestamp sensors for **Connection Date** and **Device Update Date** (disabled by default).
- **Sleep Timer (min)** is now enabled by default.
### Changed
- Normalize value types: - Temperatures and sleep minutes shown as **integers** in the UI. - Proper
  duration unit for sleep timer (minutes) with `device_class: duration`.
- Climate: - Restored **fan control**; hidden in **Dry** and **Off**. - Respect device **modes**
  bitmask when provided. - Target temperature uses 1 °C steps in UI; API payload remains decimal. -
  **Device Registry**: climate entity now also reports **model** (brand) and **sw_version**
  (firmware), aligned with the power switch.
### Fixed
- Climate init crash when accessing device snapshot before context was built.
- Write commands use the correct **/events** payload (P1/P2/P3/P4/P7/P8).

## [0.3.5a1] - 2025-09-15
### Fixed
- API: Catch builtin `TimeoutError` (Python 3.11 alias of `asyncio.TimeoutError`) to align with
  Ruff/pyupgrade and avoid formatter rewrites.
- API: Correct minor header typo when setting `Content-Type`.
- Diagnostics: Prevent duplicated titles in diagnostic sensors when the backend device name changes;
  names are rebuilt as `<DeviceName> <FriendlyName>` on each update.
- Hassfest: Ensure manifest keys are strictly sorted (domain, name, then alphabetical).
- HACS: `hacs.json` uses a supported minimal schema (`name`, `render_readme`).
### Changed
- Manifest version bumped to `0.3.5a1` for the first alpha of this phase.
### Changed
- If HACS complains about pre-release formatting, use `0.3.5a1` as an alternative version string in
  the manifest (PEP 440 compatible).

## [0.3.4] - 2025-06-28
### Changed
- Removed HEAT_COOL (dual setpoint/auto) mode from all logic, mapping, and documentation after
  confirming with real-world API tests that this Daikin/Airzone unit does not support it.
- Now only COOL, HEAT, FAN_ONLY, and DRY are available HVAC modes.
- Documentation and info.md updated with technical details about these findings.

## [0.3.3] - 2025-06-27
### Added
- Added `device_class = temperature`, `unit_of_measurement = °C`, and `state_class = measurement` to
  all sensors representing temperature values: - `cold_consign`, `heat_consign` -
  `min_temp_unoccupied`, `max_temp_unoccupied` - `min_limit_cold`, `max_limit_cold` -
  `min_limit_heat`, `max_limit_heat`
### Changed
- Applied `state_class = measurement` to fan speed and available speed sensors: - `cold_speed`,
  `heat_speed`, `availables_speeds`
- Improved visibility and UI representation of temperature-related sensors with proper device
  classes.
- Refactored internal handling of `machine_errors` to display its value as-is (including future
  support for string or list), showing "No errors" when empty or null.

## [0.3.2] - 2025-06-27
### Added
- Diagnostic sensors for:   - `power` (raw on/off value) - `units` (system units) -
  `availables_speeds` (number of available fan speeds) - `local_temp` (device temperature, raw) -
  `cold_consign` (cooling setpoint, raw) - `heat_consign` (heating setpoint, raw) - `cold_speed`
  (current cool fan speed) - `heat_speed` (current heat fan speed)
### Changed
- Diagnostic sensors for less commonly used fields (e.g., slats, some raw and advanced diagnostics)
  are now **disabled by default**—can be enabled via the Home Assistant UI.
- Improved naming and icons for new and existing diagnostic sensors.
- All changes maintain full backwards compatibility for existing users.
### Removed
- Removed location and place fields from diagnostic sensors:   - `time_zone`, `spot_name`,
  `complete_name` are no longer exposed as entities.

## [0.3.1] - 2025-06-27
### Added
- Exposed **all available diagnostic fields** from the Airzone API response as individual sensors
  with `EntityCategory.DIAGNOSTIC`.   This includes: machine_errors, firmware, brand, pin,
  update_date, mode (raw), all vertical/horizontal slats states/positions (for both current and
  hot/cold), in addition to previously available diagnostics (scenary, program enabled, sleep time,
  etc).
- Each sensor uses a unique icon and human-friendly name for clarity in the Home Assistant UI.
### Changed
- `sensor.py` refactored for clarity, extensibility, and clean inline documentation.
- Now easier to add/remove diagnostic sensors by editing a single array.


## [0.3.0] - 2025-06-27
### Changed
- **Professional README.md rewrite:**   - Reworked all documentation in the style of modern Home
  Assistant custom integrations, with shields/badges, clear features, compatibility table, roadmap,
  FAQs, security notice, and explicit Acknowledgments to
  [max13fr/AirzoneCloudDaikin](https://github.com/max13fr/AirzoneCloudDaikin). - Added
  multi-language and roadmap notes, and improved explanation of dual setpoint (HEAT_COOL) mode. -
  Improved documentation for slat position fields, diagnostics, and control API mapping. - Security
  warning added about never sharing real tokens, emails, or IDs.
### Added
- **Diagnostic sensors:**   Exposes additional diagnostic entities for modes, scene/presets, program
  status, sleep timer, slats positions, and temperature ranges (including fields like
  `ver_state_slats`, `ver_position_slats`, `hor_state_slats`, `hor_position_slats`,
  `ver_cold_slats`, `ver_heat_slats`, `hor_cold_slats`, `hor_heat_slats`).
- **Dual setpoint support:**   Climate entity now supports both `target_temperature_high` and
  `target_temperature_low` in HEAT_COOL mode, sending both P7 (cool) and P8 (heat) as needed.
- **Roadmap section:**   Added initial roadmap in README for multi-language and more diagnostics.
- **Funding links:**   Added Ko-fi and PayPal as main donation channels; enabled
  `.github/FUNDING.yml` for repository.
### Fixed
- **API/Device field documentation:**   All fields in `info.md` examples are now fully anonymized,
  including slats and installation/location data.
### Removed
- **Legacy or generic mentions:**   Updated documentation to clarify this fork is now a stand-alone,
  modern Home Assistant integration and not a simple derivative.

## [0.2.8] - 2025-04-09
### Fixed
- **Compatibility with Home Assistant 2025.4+:**   - Resolved critical errors caused by `TypeError:
  argument of type 'int' is not iterable` in `climate.py` when evaluating supported features. -
  Removed unsupported checks like `if ClimateEntityFeature.X in supported_features`, replacing them
  with bitwise operations to avoid compatibility issues with bitmask flags. - Eliminated invalid
  imports such as `ATTR_MIN_TEMP` and `ATTR_MAX_TEMP` from `homeassistant.const` (now imported from
  `homeassistant.components.climate`).
### Changed
- **Climate Entity (`climate.py`):** - Now hides fan controls (fan mode and fan speeds) when HVAC
  mode is `OFF` or `DRY`. - Updated `fan_modes` and `fan_mode` properties to return empty list or
  `None` when fan control is not applicable. - The `supported_features` property dynamically adjusts
  the capabilities based on the current HVAC mode, removing temperature and fan control when in
  unsupported modes (`OFF`, `DRY`, or `FAN_ONLY`). - Improved `capability_attributes` to
  conditionally expose supported capabilities, avoiding crashes in Home Assistant core when
  rendering UI elements. - Removed unnecessary overrides and obsolete code that caused entity
  registration failures (`NoEntitySpecifiedError` and `AttributeError: __attr_hvac_mode`).
### Changed
- **Codebase Maintenance:** - Refactored legacy entity attribute assignments to fully comply with
  Home Assistant’s internal attribute naming conventions. - Ensured all inline comments are in
  English for consistency across the repository. - Eliminated the use of `async_write_ha_state()` or
  thread-safe update calls that conflicted with Home Assistant's async context in 2025.4 and beyond.
  - Improved fault tolerance in `set_temperature()` and `set_fan_speed()` by preventing unsupported
  operations in certain modes with clear warnings in the logs.
### Changed
- This version ensures full compatibility with Home Assistant 2025.4+, especially regarding the
  updated behavior of `ClimateEntityFeature` and entity lifecycle handling.
- The fan control now gracefully disappears in modes where it’s not applicable (`DRY`, `OFF`),
  improving UI clarity and preventing invalid operations.
- Restart Home Assistant after updating to ensure all entity states and services are reloaded
  correctly.

## [0.2.7] - 2025-03-26  
### Fixed
- **Switch Entity (`switch.py`)**:   - Resolved an issue where the switch entity
  (`AirzonePowerSwitch`) was not updating its state properly when the device was manually turned
  on/off. - Implemented `schedule_update_ha_state()` in `async_turn_on()`, `async_turn_off()`, and
  `async_update()` to ensure real-time state updates in Home Assistant. - Ensured that polling the
  device state correctly updates the power switch status.
- **Climate Entity (`climate.py`)**:   - Fixed an issue where setting a new HVAC mode while the
  device was off did not turn it on automatically. - Now, if the HVAC mode is OFF and a new mode is
  set, the system first turns on the device before applying the selected mode.
### Changed
- **Code Refactoring & Consistency**:   - Renamed the legacy automatic mode constant to
  `HVACMode.HEAT_COOL` for consistency across all files and to reflect the experimental nature of
  the mode. - Removed unused `set_preset_mode()` function from `climate.py`
  since preset modes are not yet implemented. - Ensured all comments and logs are in English for
  consistency and readability. - Improved error handling and logging for better debugging and
  traceability.
### Changed
- **Temperature Sensor (`sensor.py`)**:   - Added predefined display precision to show temperature
  as whole numbers instead of decimals (e.g., `22°C` instead of `22.0°C`). - This improves visual
  consistency as the Airzone API only returns integer values for temperature.
### Changed
- This update enhances synchronization between Home Assistant and the Airzone Cloud Daikin API,
  ensuring real-time updates of device states.
- Restart Home Assistant after updating to apply all fixes.

## [0.2.6] - 2025-03-23  
### Fixed
- **Switch Entity (`switch.py`)**:   - Resolved an issue where the power switch entity
  (`AirzonePowerSwitch`) was not updating its state when the device was turned on/off manually or
  from other entities. - Implemented periodic polling of the device status to fetch the latest
  `power` state. - Ensured `unique_id` is always assigned before adding the entity to Home
  Assistant. - Added a safeguard to prevent `async_write_ha_state()` from being called when
  `unique_id` is missing, preventing `NoEntitySpecifiedError`. - Improved logging to help debug
  state updates and API response handling.
### Changed
- Enhanced `async_update()` in `switch.py` to check for missing `installation_id` before fetching
  data.
### Changed
- This update improves power state synchronization between Home Assistant and the Airzone Cloud
  Daikin API.
- Restart Home Assistant after updating to apply these fixes.  

## [0.2.5] - 2025-03-20
### Added
- Updated version to 0.2.5.
- Corrected device information in the device registry: - The “firmware” value now correctly uses the
  firmware field (e.g. "1.0.1") instead of the update_date. - The “model” field is set to the value
  of "brand" (e.g. "ADEQ125B2VEB") and is labeled as “Model”.
- Extended info.md to include details about the “modes” field (binary mapping for P2) and how it
  correlates with standard HVAC modes: - Mapping: P2 "1" → COOL, "2" → HEAT, "3" → FAN ONLY, "4" →
  HEAT_COOL (experimental), "5" → DRY; states 6–8 are considered Unavailable.
- Updated device_info in climate.py to remove unsupported keywords and correctly display device
  attributes.
- Minor improvements to logging and error handling.
### Changed
- Revised handling of device data updates in climate.py.
- Adjusted fan speed commands: now using P3 for COOL/FAN_ONLY modes and P4 for HEAT/HEAT_COOL
  modes.
- Removed any references to a forced scan interval; the integration now relies on Home Assistant’s
  built-in polling mechanism.
- Cleaned up comments and updated documentation to reflect all changes in English.
- Fixed issues with the sensor entity unique ID to avoid “No entity id specified” errors.
### Changed
- Further testing on additional machine models.
- Investigate potential support for additional commands (e.g., preset modes) and swing mode
  adjustments.
- Add the “pin” value to the device info alongside the MAC address.

## [0.2.4] - 2025-03-19
### Changed
- Climate Platform (climate.py): - Fixed the error “no running event loop” by replacing
  asyncio.create_task with self.hass.async_create_task in _send_command. - Ensured unique_id is set
  using the device id.
- Sensor Platform (sensor.py): - Added async_setup_entry so that sensor entities are loaded from the
  config entry.
- Renamed "heat-cold-auto" to `HVACMode.HEAT_COOL` (module-level constant
  `HVAC_MODE_HEAT_COOL`) in the code.

## [0.2.3] - 2025-03-19
### Added
- Updated version to 0.2.3.
- Fixed unique_id for both climate and sensor entities so they are properly registered and managed
  in the Home Assistant UI.
- Added asynchronous method `send_event` to the AirzoneAPI class in airzone_api.py.
- Updated config_flow.py to include the "force_heat_cool_mode" option for experimental
  heat-cold behavior.
- Updated set_temperature in climate.py to constrain values based on device limits
  (min_limit_cold/max_limit_cold for cool modes; min_limit_heat/max_limit_heat for heat modes) and
  format the value as an integer with ".0".
- Updated info.md with the original MODES_CONVERTER mapping from max13fr and detailed curl command
  examples (using generic placeholders).
### Changed
- Replaced deprecated async_forward_entry_setup with async_forward_entry_setups in __init__.py.
- Updated imports in climate.py and sensor.py to use HVACMode, ClimateEntityFeature, and
  UnitOfTemperature.
- Renamed "heat-cold-auto" to `HVACMode.HEAT_COOL` in the code.
- Updated README.md with full integration details in English.
- Updated all text and comments to English.
### Changed
- Further verification of fan speed control in different modes.
- Additional testing of `HVACMode.HEAT_COOL` behavior on various machine models.

## [0.2.2] - 2025-03-19
### Added
- Updated version to 0.2.2.
- In the API calls for installations, now includes "user_email" and "user_token" in query
  parameters.
- Added support for controlling fan speed: - P3 for fan speed in cool (ventilate) mode. - P4 for fan
  speed in heat/HEAT_COOL mode.
- Renamed "heat-cold-auto" to `HVACMode.HEAT_COOL` in all code.
- In set_temperature, the temperature is now constrained to the limits
  (min_limit_cold/max_limit_cold or min_limit_heat/max_limit_heat) from the API; the value is sent
  as an integer with ".0" appended.
- Added the configuration option "force_heat_cool_mode" (in config_flow) to enable the experimental
  HEAT_COOL mode.
- Updated info.md with the original MODES_CONVERTER mapping from max13fr, with a note that only
  modes 1–5 produced effect in our tests (model ADEQ125B2VEB).
### Changed
- Minor adjustments in config_flow.py, climate.py, and README.md.
- Pending: Verify additional fan speed adjustments for FAN_ONLY and `HVACMode.HEAT_COOL` modes.

## [0.2.1] - 2025-03-19
### Added
- Integration updated to version 0.2.1.
- Added configuration option "force_heat_cold_auto" in config_flow (allows forcing the experimental
  HEAT_COOL mode).
- Updated async_setup_entry in climate.py to pass configuration to each climate entity.
- In AirzoneClimate (climate.py), the property hvac_modes now includes HEAT_COOL if
  force_heat_cold_auto is enabled.
- Added property fan_speed_range in climate.py to dynamically generate the list of valid fan speeds
  from the API field "availables_speeds".
- Added sensor platform (sensor.py) for recording the temperature probe (local_temp).
- Updated info.md with detailed documentation on the original MODES_CONVERTER mapping from max13fr
  and noted that in our tests, only modes 1–5 produce an effect (for model ADEQ125B2VEB).
- Updated README.md with clarifications on available features, including differences in fan speed
  settings for cool and heat modes.
### Changed
- Version updated in manifest.json to 0.2.1.
- Minor adjustments in config_flow.py, __init__.py, and README.md.
- Pending: Verify fan speed adjustment in FAN_ONLY and `HVACMode.HEAT_COOL` modes.

## [0.2.0] - 2025-03-19
### Added
- Integration updated to version 0.2.0.
- Updated API endpoints and BASE_URL in const.py.
- Simplified const.py (removed MODES_CONVERTER from code; it is documented in info.md).
- Updated User-Agent in airzone_api.py to simulate a Windows browser.
- Implemented basic control methods in climate.py: - turn_on, turn_off, set_hvac_mode (including
  support for "heat-cold-auto" via P2=4, forced under user responsibility), - set_temperature (using
  P8 for heat and P7 for cool, with temperature values sent as decimals).
- Added property `fan_speed_range` in climate.py to derive allowed fan speeds from
  "availables_speeds".
- Added sensor platform (sensor.py) for a temperature probe sensor to record the "local_temp".
- Added file info.md with detailed information about the "Px" modes and example curl commands (using
  placeholders for sensitive data).
- Documented that the original package defined modes up to "8", but in our tests only modes 1–5
  produce an effect.
### Changed
- Version updated in manifest.json to 0.2.0.
- Minor adjustments in config_flow.py, __init__.py, and README.md.
### Changed
- Refinement of control actions in climate.py if needed.
- Further testing and potential implementation of additional options (P5, P6) if required.

## [0.1.5] - 2025-03-16
### Added
- **Airzone API Client:** Updated module airzone_api.py now uses the endpoints from the original
  AirzoneCloudDaikin package: - Login: `/users/sign_in` - Installation Relations:
  `/installation_relations` - Devices: `/devices` - Events: `/events`
- Added a method `fetch_devices(installation_id)` in airzone_api.py to retrieve devices for a given
  installation.
- Updated climate.py to fetch devices per installation using `fetch_devices`.
- Added detailed logging to all modules for debugging (login, fetching installations, fetching
  devices).
### Fixed
- Updated endpoints based on tests with curl.
- Adjusted the base URL to "https://dkn.airzonecloud.com" (without adding "/api") as used in the
  original package.
- Fixed import errors by ensuring const.py exports the required constants.
- Set version in manifest.json to 0.1.5.
### Changed
- Documentation in README.md updated to reflect these changes.

## [0.1.2] - 2025-03-16
### Added
- **Airzone API Client:** New module airzone_api.py implementing the official Airzone Cloud Web API
  (adapted for dkn.airzonecloud.com) for authentication and fetching installations.
- **Async Setup:** Updated climate.py now uses async_setup_entry to initialize the integration with
  config entries.
- Added detailed logging in airzone_api.py and climate.py for better debugging of API calls and data
  retrieval.
- Added a new const.py with essential constants.
### Fixed
- Replaced external dependency on the AirzoneCloudDaikin package by using our own implementation.
- Updated the version in manifest.json to 0.1.2.
- Fixed import errors by creating/updating const.py.
### Changed
- Updated documentation in README.md to reflect changes.
- Updated repository URLs and HACS configuration.

## [0.1.1] - 2025-03-15
### Fixed
- Replaced setup_platform with async_setup_entry in climate.py to support Home Assistant's config
  entries.
- Fixed integration with AirzoneCloudDaikin library in climate.py.
- Updated entity setup to use async_add_entities instead of add_entities.
- Optimized HVAC mode handling.
- Removed unused AirzonecloudDaikinInstallation class.
### Changed
- Updated manifest.json version to 0.1.1.

## [0.1.0] - 2025-03-15
### Added
- Config Flow integration for DKN Cloud for HASS, enabling configuration via Home Assistant's UI.
- Validation for the scan_interval parameter (must be an integer ≥ 1, with a default value of 10
  seconds) along with an informational message.
- Updated manifest.json with the new name "DKN Cloud for HASS", version set to 0.1.0, added
  "config_flow": true, and updated codeowners to include eXPerience83.
- Installation instructions added for HACS integration in the README.
- Updated issue tracker link to point to https://github.com/eXPerience83/DKNCloud-HASS/issues.
### Changed
- Removed the external dependency on AirzoneCloudDaikin by eliminating the "requirements" field from
  manifest.json.
- Updated HACS configuration in hacs.json to reflect the new project name "DKN Cloud for HASS".
- Updated repository URL references from "DKNCloud-HAS" to "DKNCloud-HASS".
- Minor documentation updates to reflect the new configuration options and installation process.
### Fixed
- Added missing __init__.py to properly load the integration and avoid "No setup or config entry
  setup function defined" error.
