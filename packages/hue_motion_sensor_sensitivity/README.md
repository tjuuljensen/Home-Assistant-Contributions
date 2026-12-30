# Hue motion sensor sensitivity and schedules

**Version 3.1.0** follows [verified bridge IP changes](#if-a-bridge-changes-ip)
without pairing again. It uses the local Hue V2 API for physical sensor sensitivity
when available. It keeps [V1 compatibility](#bridge-data-reader) and checks
that a pending sensitivity change has taken effect. You can also
[edit an existing schedule start time](#edit-a-schedule-start-time).
Hue still runs the schedule.

You can adjust the sensitivity of a physical Hue motion sensor or a
[MotionAware area](#adjust-a-motionaware-area) from a Home Assistant dashboard
or automation. On a Hue Bridge Pro, you can change an area's convenience
sensitivity for everyday lighting while keeping its security sensitivity
unchanged. Security changes require an explicit choice.

Keep your devices paired with Hue. You need no extra Zigbee coordinator or
custom dashboard card. Changes apply on the bridge for everyone using the
sensor or area. Sensitivity changes leave schedules alone. Editing a start
time preserves scenes, daylight thresholds, detection settings and timeouts.

## Installation

Check [compatibility](#compatibility) first. You need the Philips Hue
integration, a supported motion sensor or MotionAware area, and Python 3.9+
inside Home Assistant Core. [Enable packages](../../README.md#install-a-package) if needed.

**Already installed?** Read [Upgrade and rollback](#upgrade-and-rollback)
before replacing any files. Existing 2.x registrations carry over.

**Download both files from the same version.** The package calls the Python
helper to communicate with your bridges.

On GitHub, open each file and choose **Download raw file**. Create any missing folders.

| Download | Save as |
| --- | --- |
| [hue_motion_sensor_sensitivity.yaml](hue_motion_sensor_sensitivity.yaml) | `/config/packages/hue_motion_sensor_sensitivity.yaml` |
| [hue-motion-sensor-hub-data.py](../../utils/hue-motion-sensor-hub-data.py) | `/config/utils/hue-motion-sensor-hub-data.py` |

1. Check the Home Assistant configuration and restart Core.
2. Add the [setup card](#suggested-lovelace-layout) and
   [register each new bridge](#register-your-hue-bridges).
3. Confirm the bridge appears under **Registered bridges**. Run the
   [read-only compatibility report](#read-only-compatibility-report)
   before making changes.

Select a physical sensor, choose a level and press **Apply sensitivity**.
The screenshots show the earlier physical sensor and setup cards. Use the
[current dashboard YAML](#suggested-lovelace-layout) for the combined sensor
and area selector, separate MotionAware controls, schedule editor and bridge removal.

![Hue motion sensitivity card showing the bedroom sensor set to High, with controls to apply a change or refresh the settings](images/hue_motion_sensitivity.png)

## Compatibility

On two Hue Bridge V2 units, Home Assistant read six indoor sensors. The Hue
app confirmed sensitivity changes for both indoor sensor models.

| Device or feature | Evidence so far | Still to verify |
| --- | --- | --- |
| Hue Bridge V2 (BSB002, square) | Two bridges with existing registrations | Fresh registration on this model |
| Multiple bridges | Three bridges operating simultaneously | Renewal by name without changing other registrations and cross-bridge targeting after restart |
| Physical sensor schedules | Six sensors without schedules identified on Bridge Pro. Simulated schedules passed start-time and recovery checks. | Verify a configured physical schedule and restore a time change on hardware |
| MotionAware schedules | The 2.7.0 helper changed a start by minute and hour on Bridge Pro. The deployed Apply action also moved a start by one minute and restored the full schedule with convenience detection off. | Visual confirmation dialog, editing again in the Hue app and a disabled schedule on hardware |
| Hue Bridge Pro (BSB003) | Fresh registration, six physical sensors and four MotionAware areas read. Physical sensor sensitivity changed and restored. Firmware `2071675010`, API `1.78.0`. | Registration on a bridge with MotionAware areas only |
| Hue indoor motion sensor (SML001) | Three levels on four sensors. On Bridge Pro, direct V2 change from 1 to 2 and back verified on one sensor. | V2 writes on the square bridge |
| Hue indoor motion sensor (SML003) | Five levels on two sensors. On Bridge Pro, direct V2 change from 2 to 3 and back verified on one sensor. | V2 writes on the square bridge |
| Hue outdoor motion sensor (SML002) | Untested with this package | Discovery, reading and changing sensitivity |
| Hue outdoor motion sensor (SML004) | Untested with this package | Discovery, reading and changing sensitivity |
| [Hue MotionAware areas](https://www.philips-hue.com/en-us/support/article/motionawaretm--transform-your-hue-lights-into-motion-sensors/000011) | Four areas matched to Home Assistant. All eight service levels readable, each with a maximum of 4. Independent changes and restoration verified with both services enabled. Changes also confirmed visually in the Hue app. | Dashboard button interaction |

On 2026-12-21, the Home Assistant script changed convenience from **Low** to
**Medium** and back while security stayed at **Medium**. It then changed
security from **Medium** to **High** and back while convenience stayed at
**Low**. Direct reads from the Bridge Pro confirmed each change and restoration.
Both services remained enabled.

On another healthy area, changing the saved convenience level worked
while convenience was disabled. It stayed disabled and the security
level stayed unchanged during each convenience adjustment.

### Requirements

- Use Home Assistant's Philips Hue integration. Check that the motion binary
  sensor for each device or area appears in Home Assistant. ZHA and
  Zigbee2MQTT devices are outside this package's scope.
- For MotionAware, set up the area in the Hue app on a Bridge Pro first.
  V2 sensor, MotionAware and schedule reads use `/config/.storage/core.entity_registry`
  to match the entity to a local Hue v2 service. The helper never edits it.
- Physical sensors require a local V1 `ZLLPresence` resource with a matching
  Zigbee address. The supported sensitivity maximum is 2 or 4.
  Registration matches the 16-digit Hue ID from `GET /api/config` to the
  parent bridge of a motion sensor in Home Assistant.
  The API version and the bridge hardware generation are separate.
- Give each bridge a stable private IPv4 address. DHCP reservations are useful.
  Pair only on a trusted local network.
- Python 3.9+ must be available as `python3` inside Home Assistant Core.
  The helper uses the standard library and needs write access to
  `/config/data/` for registrations and name changes. It needs no Supervisor
  socket or curl.

To check a physical sensor in the Home Assistant template editor, replace the example
entity ID below. The result should be true. The check does not contact the bridge.

```jinja
{% set entity = 'binary_sensor.hallway_motion' %}
{% set links = device_attr(entity, 'connections') or [] %}
{% set parent = device_attr(entity, 'via_device_id') %}
{% set ids = (device_attr(parent, 'identifiers') or []) if parent else [] %}
{{ entity in integration_entities('hue') and has_value(entity)
   and state_attr(entity, 'device_class') == 'motion' and config_entry_id(entity) is not none
   and ids | selectattr('0', 'eq', 'hue') | map(attribute='1')
   | select('match', '^[0-9a-fA-F]{16}$') | list | count >= 1
   and links | selectattr('0', 'eq', 'zigbee') | list | count == 1 }}
```

<a id="register-one-or-two-hubs"></a>

<a id="register-your-hubs"></a>

## Register your Hue Bridges

Each bridge must already be in the Philips Hue integration and have at least
one readable physical motion sensor or MotionAware area. Skip registration
for an already saved bridge. Use **Refresh sensors and settings** instead.
When adding another bridge, first pair the sensor in Hue and note its
settings. Add the bridge to Home Assistant and check the motion entity
belongs to that bridge before using the package registration button.

1. Enter the first bridge's IP in **Bridge IP** and finish editing the field.
2. Press the physical button on that bridge, then run **Register bridge**.
3. Check the Home Assistant notification and **Registered bridges** for
   the name reported by Hue, or **Hue Bridge 1** if unavailable.
4. Repeat for each additional bridge. Change only **Bridge IP**, press the button
   on that bridge and run **Register bridge**. Each bridge gets a permanent
   number for renewal. Existing bridges keep their numbers and keys. The
   package has no fixed bridge count limit.
5. On the daily card, select a sensor from each bridge and check the displayed
   bridge and level. For a physical sensor, choose a level and press **Apply
   sensitivity**. For an area, follow [the area instructions](#adjust-a-motionaware-area).
   Confirm the setting in the Hue app. Apply the original level to undo it.

**Saved bridges** lists every registered bridge. Selecting one recalls its IP.
**Registered bridges** shows the names until the list exceeds the 255-character
helper limit, then shows the count. The full selector stays available.

![Hue Bridge setup with Hue Bridge 1 selected, its IP masked and two registered bridges listed](images/hue_bridge_setup.png)

The sensitivity screenshots use **Hue Hub 1** as a [local name](#rename-a-saved-bridge)
for **Hue Bridge 1**. Both names refer to the same registration.

The IP is a setup field. Typing in it cannot change the saved address or key.
The helper checks the bridge ID before pairing. A migrated bridge can still
advertise an older ID. The helper ignores that alias only if the same
target also advertises its saved hardware ID. In automatic mode, the package
checks the registered motion entity and verifies its V2 device ownership
or MotionAware area before saving. An existing bridge, ambiguous match or
failed verification leaves the saved registrations unchanged. Check the
notification for the reason. A failed verification after the button press
can leave a new application user on the bridge.

On version 2.1 and earlier 2.x releases, select a motion sensor belonging to
the new bridge **before** entering its IP. If the second bridge did not appear,
run the report below to check existing registrations. Keep the saved file.

## Rename a saved bridge

Existing 2.x registrations pick up their Hue app names at startup. After a
rename in Hue, run **Refresh sensors and settings** on the sensitivity card
to pick up the change immediately. The selector and the sensor's **Bridge**
row use the same display names.

To give a bridge a different name in this package, follow these steps.

1. Choose it under **Saved bridges** and check the recalled **Bridge IP**.
   Leave the IP unchanged. If you edited the address, run
   **Refresh sensors and settings** to recall the saved IP.
2. Enter a unique **New local name** (up to 64 characters), finish editing
   and press **Save local name**. For example, use `Downstairs`. The selection
   stays on that bridge. Changing the selection clears any unfinished name.
3. To follow future Hue changes again, select the bridge and press
   **Use Hue app name**. This removes its local name and reads Hue again.
   Saving an empty field never clears a name.

Neither action requires the link button or **Register bridge**. These changes
only affect this package. The Hue app, integration, IP, access key, certificate
and sensor settings stay unchanged. Local names survive refresh, restart and
renewal. **Setup status** shows the permanent number and name source when a
display name is active.

If Hue is unreachable, refresh keeps the last known Hue name. Missing or
ambiguous names fall back to **Hue Bridge 1**, **Hue Bridge 2** and so on.
A local name takes priority over a conflicting Hue name. Use the IP to tell
identical Hue names apart.

Since version 2.3.3, the package accepts both numbered spellings for the same registration.
For example, select **Hue Bridge 2**, enter `Hue Hub 2` under **New local name**
and press **Save local name**. The number stays 2 for renewal. A different
number is rejected for a local name and ignored when reported by Hue.

## Remove a saved bridge

You can remove one registration even when the bridge is offline.
Back up the private registration file before removal. This clears the package's
saved IP, name and key for that bridge. The Philips Hue integration, devices,
Hue app settings and access on the bridge stay unchanged. Removal does not
revoke the API key.

1. Choose the bridge under **Saved bridges**. Check **Setup status** and leave
   the recalled **Bridge IP** unchanged.
2. Press **Remove bridge** and confirm. Check the notification and remaining
   registrations. The daily selector lists available sensors on saved bridges.
3. After the last removal, **Registered bridges** shows **None registered**.
   The IP clears and sensitivity is unavailable until you register a bridge.

For a script call, use the permanent number from **Setup status** even if you
renamed the bridge. This example removes bridge 2 regardless of dashboard
selection. Check the number before running it. A later registration can reuse
a vacant number, so do not schedule or automatically retry removal.

```yaml
action: script.hue_motion_sensor_remove_bridge
data:
  bridge: Hue Bridge 2
  confirm: true
```

Other bridges keep their numbers, aliases and credentials. If two Hue names
were identical, the remaining bridge can now display its Hue name. To undo
removal, [register the bridge again](#register-your-hue-bridges) and reapply
any local name. To recover the exact previous registrations, restore a private
backup only if it is still current for every other bridge, then refresh.

## Read-only compatibility report

After registration, run `shell_command.hue_motion_sensor_diagnose` in
Home Assistant's **Developer tools > Actions** with no parameters. The JSON
report is in `stdout`. Alternatively, run this command in an environment
where `/config` points to your Home Assistant configuration.

```sh
python3 /config/utils/hue-motion-sensor-hub-data.py --diagnose
```

The check uses the saved certificate fingerprint and makes only HTTPS GET
requests to the Hue v1 configuration and sensor endpoints and, on Bridge Pro,
the v2 area and motion services. It never pairs
a bridge, writes files or changes sensitivity. If registration did not
complete, use the template check above and report the registration error
separately. The diagnostic can only check bridges already saved by this package.

- Each bridge has a separate result, in registration order. Check the bridge
  model, firmware, API version, HTTPS and authentication status first.
- Compare `sensitivity_readable` with `motion_sensors`. This V1 check counts
  physical motion resources by model and lists ranges that passed the checks.
  `0-2` means three levels and `0-4` means five. The check cannot verify
  the mapping to a particular Home Assistant entity. For V2, select a
  sensor and check `sensitivity_api` and `sensitivity_status` on
  `sensor.hue_motion_sensor_hub_data`.
- `issues` counts offline sensors, missing configuration, unsupported or
  incomplete ranges, invalid identifiers and duplicate addresses. Each
  affected resource counts once. An empty sensor list means no physical
  motion resources were found.
- On a Bridge Pro, compare `motionaware.areas` with the Hue app. Each area
  counts once. Check `healthy` and `enabled`, then compare `readable`,
  `enabled`, `missing_or_unsupported` and `maxima` for each service. A disabled
  service may still have a readable level.
- Exit code 0 means the bridge queries completed, even when individual
  sensors have issues. Exit code 1 means a registration or bridge query
  failed. Other saved bridges are still checked. The report never tests writes.

**Sharing results:** Share only the diagnostic JSON after reviewing it.
It omits keys, fingerprints, network addresses, names and unique device
identifiers. The models, versions and sensor counts are visible. Never
share `--list`, `--read`, `--areas`, schedule responses, the registration file or a complete automation trace.
If you also tested a change, report whether the Hue app showed the new level
and whether you restored the original one.

## Suggested Lovelace layout

In dashboard edit mode, choose **Add card > Manual** for each YAML block
below. Paste the whole block and save. If your bridge is already registered,
you only need the second card for daily use.

Use **Hue Bridge setup** to register, rename or remove a bridge and recall a
saved IP. You can remove the card after setup. The daily selector controls
both sensitivity and the displayed schedule.

```yaml
type: entities
title: Hue Bridge setup
show_header_toggle: false
entities:
  - entity: input_select.hue_hubs
    name: Saved bridges
  - entity: input_text.hue_hub_ip
    name: Bridge IP
  - entity: script.hue_motion_sensor_register_hub_user
    name: Register bridge
  - entity: input_text.hue_bridge_display_name
    name: New local name
  - entity: script.hue_motion_sensor_rename_bridge
    name: Save local name
  - entity: script.hue_motion_sensor_use_bridge_name
    name: Use Hue app name
  - type: simple-entity
    entity: input_text.hue_hub_username
    name: Setup status
  - type: simple-entity
    entity: input_text.hue_hubs
    name: Registered bridges
  - type: button
    name: Remove bridge
    icon: mdi:link-off
    action_name: Remove
    tap_action:
      action: perform-action
      perform_action: script.hue_motion_sensor_remove_bridge
      data:
        bridge: selected
        confirm: true
      confirmation:
        text: Remove the selected bridge from this package only?
```

Keep the vertical stack below for daily use. **New sensitivity** lists only the levels
supported by the selected sensor. The kitchen sensor offers three levels.
The bedroom sensor also offers **Very low** and **Very high**.

| Kitchen · Three levels | Bedroom · Five levels |
| --- | --- |
| ![Kitchen sensor with Low, Medium and High available and Medium selected](images/hue_motion_sensitivity_3_levels.png) | ![Bedroom sensor with five levels from Very low to Very high and High selected](images/hue_motion_sensitivity_5_levels.png) |

Choosing a level leaves the sensor unchanged until you press **Apply sensitivity**.
Use **Refresh sensors and settings** after a change in the Hue app or if
sensors were unavailable at startup.

```yaml
type: vertical-stack
cards:
  - type: entities
    title: Hue motion sensitivity
    show_header_toggle: false
    entities:
      - entity: input_select.motion_sensor_entities
        name: Motion sensor or area
      - entity: script.hue_motion_sensors_fill_hue_sensor_input_select
        name: Refresh sensors and settings
  - type: markdown
    content: |-
      {% set data = 'sensor.hue_motion_sensor_hub_data' %}
      {% if not has_value(data) or state_attr(data, 'source_entity') != states('input_select.motion_sensor_entities') %}
      {{ state_attr(data, 'error') or 'Select a sensor or refresh to read the bridge.' }}
      {% else %}
      **{{ state_attr(data, 'name') }}** on {{ state_attr(data, 'hub') }}
      {% if state_attr(data, 'kind') == 'MotionAware' %}

      Area {{ 'enabled' if state_attr(data, 'on') else 'disabled' }} · {{ state_attr(data, 'health') }}

      | Service | Status | Current level |
      | --- | --- | --- |
      {% for key in ['convenience', 'security'] -%}
      {% set item = state_attr(data, key) or {} -%}
      | {{ key | title }} | {{ item.get('status', 'Unavailable') }} | {{ item.get('level', 'Unavailable') }} |
      {% endfor %}
      {% if not state_attr(data, 'writable') or not has_value(state_attr(data, 'source_entity')) %}
      Read only. Check the motion entity, area health and both services in Hue, then refresh.
      {% endif %}
      {% else %}
      Sensitivity via {{ state_attr(data, 'sensitivity_api') | upper }} · {{ state_attr(data, 'sensitivity_status') }}
      {% if state_attr(data, 'sensitivity_status') == 'changing' %}
      Wait for the sensor to finish applying the change before trying again.
      {% endif %}
      {% endif %}
      {% endif %}
  - type: conditional
    conditions:
      - entity: sensor.hue_motion_target_type
        state: Physical
    card:
      type: entities
      show_header_toggle: false
      entities:
        - type: attribute
          entity: sensor.hue_motion_sensor_hub_data
          attribute: level
          name: Configured sensitivity
        - entity: input_select.hue_motion_sensitivity
          name: New sensitivity
        - entity: script.hue_motion_sensor_write_config_to_sensor
          name: Apply sensitivity
  - type: conditional
    conditions:
      - entity: sensor.hue_motion_target_type
        state: MotionAware
      - entity: input_select.hue_motion_convenience_sensitivity
        state_not: Unavailable
      - entity: input_select.hue_motion_security_sensitivity
        state_not: Unavailable
    card:
      type: entities
      show_header_toggle: false
      entities:
        - entity: input_select.hue_motion_convenience_sensitivity
          name: New convenience sensitivity
        - type: button
          name: Apply convenience
          action_name: Apply
          tap_action:
            action: perform-action
            perform_action: script.hue_motion_sensor_write_config_to_sensor
            data:
              motion_service: convenience
        - entity: input_select.hue_motion_security_sensitivity
          name: New security sensitivity
        - type: button
          name: Apply security
          action_name: Apply
          tap_action:
            action: perform-action
            perform_action: script.hue_motion_sensor_write_config_to_sensor
            data:
              motion_service: security
            confirmation:
              text: Change security sensitivity for the selected MotionAware area?
  - type: markdown
    title: Hue motion schedule
    content: |-
      {% set data = 'sensor.hue_motion_sensor_schedule' %}
      {% set status = state_attr(data, 'status') %}
      {% set current = states('sensor.hue_motion_sensor_active_slot') | int(0) %}
      {% if state_attr(data, 'source_entity') != states('input_select.motion_sensor_entities') or status == 'loading' %}
      Select a sensor or wait for its schedule.
      {% elif status == 'not_configured' %}
      No schedule configured in Hue.
      {% elif status != 'ok' or not has_value(data) %}
      {{ state_attr(data, 'error') or 'Schedule unavailable. Refresh to try again.' }}
      {% else %}
      **{{ state_attr(data, 'room') | e }}** · Schedule {{ 'enabled' if state_attr(data, 'enabled') else 'disabled' }}

      {% if state_attr(data, 'kind') == 'MotionAware' %}
      Area {{ 'enabled' if state_attr(data, 'area_enabled') else 'disabled' }} ({{ state_attr(data, 'health') }}) · Convenience detection {{ 'enabled' if state_attr(data, 'service_enabled') else 'disabled' }}
      {% else %}
      Motion detection {{ 'enabled' if state_attr(data, 'service_enabled') else 'disabled' }}
      {% endif %}

      | From | Until | On motion | After motion |
      | --- | --- | --- | --- |
      {% for row in state_attr(data, 'timeslots') or [] -%}
      | {{ '▶ ' if row.slot == current else '' }}{{ row.start }} | {{ 'All day' if row.start == row.end else row.end }} | {{ (row.scene or 'Last on state') | e | replace('|', '&#124;') }} | Off after {{ row.timeout }} min |
      {% endfor %}
      Bridge time · {{ state_attr(data, 'timezone') or 'Time zone unknown' }}
      {% endif %}
  - type: entities
    show_header_toggle: false
    entities:
      - entity: script.hue_motion_sensor_refresh_schedule
        name: Refresh schedule
  - type: conditional
    conditions:
      - entity: binary_sensor.hue_motion_schedule_editable
        state: "on"
    card:
      type: entities
      title: Edit schedule
      show_header_toggle: false
      entities:
        - entity: input_select.hue_motion_schedule_slot
          name: Time slot
        - entity: input_datetime.hue_motion_schedule_start
          name: Start time
        - type: button
          name: Apply start time
          action_name: Apply
          tap_action:
            action: perform-action
            perform_action: script.hue_motion_sensor_apply_schedule
            confirmation:
              text: Change this slot's start time on the Hue Bridge for everyone?
        - type: button
          name: Discard changes
          action_name: Discard
          tap_action:
            action: perform-action
            perform_action: script.hue_motion_sensor_refresh_schedule
```

## Read a motion schedule

Select **Motion sensor or area** in the [daily card](#suggested-lovelace-layout).
The table shows existing Hue time slots. Use **Refresh schedule** after
editing in Hue. This reads the selected schedule without resetting a
pending sensitivity choice. **Refresh sensors and settings** refreshes both.

- The arrow marks the current clock interval of an enabled schedule.
  A single slot covers the whole day. The last slot wraps to the first.
  The arrow is hidden if the bridge and Home Assistant time zone names
  differ or the bridge time zone is unknown.
- A schedule can be enabled while convenience detection is disabled or
  the area is recovering. The table shows configured actions, even then.
  It cannot tell whether a light actually turned on. Security sensitivity
  is independent of the schedule.
- **No schedule configured** means Hue returned no matching motion
  routine. Lighting automations in Home Assistant do not appear here.
  Ambiguous references, multiple groups, dynamic times, unsupported actions
  and failed requests show an error instead of an empty schedule.
- The package reads fixed times, scene recall or last on state, and
  turn-off delays in minutes. Use the Hue app to create schedules, change
  actions or add and remove slots.

`sensor.hue_motion_sensor_schedule` shows the slot count and carries
`status`, `source_entity`, `room`, `timeslots`, `enabled`, `service_enabled`,
`timezone` and an opaque `revision`. An absent schedule has count 0.
During refresh or failure the count is unknown. The
`binary_sensor.hue_motion_sensor_schedule_enabled` entity reflects the
schedule itself. The sensors `sensor.hue_motion_sensor_active_slot`,
`sensor.hue_motion_sensor_next_change`, `sensor.hue_motion_sensor_active_scene`
and `sensor.hue_motion_sensor_active_timeout` follow the clock locally.
Next change is a local HH:MM value and stays unknown for a single slot.

Use this action sequence in a script or automation to read a specific
target without changing the dashboard. Replace the example entity. Check
`schedule.status` before using the list. Only `ok` has usable slots.

```yaml
- action: script.hue_motion_sensor_get_schedule
  data:
    entity_id: binary_sensor.hallway_motion
  response_variable: schedule
- condition: template
  value_template: >-
    {{ schedule.status == 'ok' and schedule.enabled and schedule.service_enabled
       and schedule.get('area_enabled', true) and schedule.get('health', 'healthy') == 'healthy' }}
- variables:
    first_start: "{{ schedule.timeslots[0].start }}"
```

## Edit a schedule start time

1. Select the motion sensor or area. Press **Refresh schedule** and check
   the room, scene and current times against Hue. Note the original start.
2. Under **Edit schedule**, choose the slot by number and current start.
   The time field loads that slot's start. Set a new local bridge time
   with zero seconds. A start cannot pass or equal another start.
3. Press **Apply start time** and confirm. Check the refreshed table and
   the Hue app. Moving a start changes the preceding slot's end. A single
   slot still covers the full day. To undo, select the slot again and
   apply the original time.

**Discard changes**, refreshing, changing target or restarting clears the
pending edit. None of these actions writes a schedule. Choosing another
slot loads its saved value. Avoid simultaneous edits in Hue and Home Assistant.

The editor requires an enabled fixed-time schedule. MotionAware also
requires a healthy, enabled area. Editing a schedule leaves detection
as configured, even if convenience detection is off. No schedule means
there is nothing to edit. Home Assistant lighting automations are separate.

### Change a time from an automation

Read first and verify the intended slot. This example moves a second
slot from 17:00 to 17:15. Replace the example entity and check the times
before running. The setter works independently of the dashboard selector.

```yaml
- action: script.hue_motion_sensor_get_schedule
  data:
    entity_id: binary_sensor.hallway_motion
  response_variable: schedule
- condition: template
  value_template: >-
    {{ schedule.status == 'ok' and schedule.editable
       and schedule.timeslot_count >= 2 and schedule.timeslots[1].start == '17:00' }}
- action: script.hue_motion_sensor_set_timeslot
  data:
    entity_id: binary_sensor.hallway_motion
    slot: 2
    revision: "{{ schedule.revision }}"
    start_time: "17:15"
  response_variable: verified
```

The slot number starts at 1. Supply a two-digit hour and minute in 24-hour
`HH:MM` format. A verified change returns the new schedule with
`changed: true`. An unchanged start returns `changed: false` without a write.
A stale revision stops the edit. The bridge can still change between the
last check and the write. If verification fails, read the current schedule
in Hue and refresh before deciding whether to retry. Never retry automatically.

## Adjust a MotionAware area

1. Select the area's Hue motion entity under **Motion sensor or area**.
   Check its name, bridge and health. Note both current levels before changing
   either. The five settings run from **Very low** (0) through **Low** (1),
   **Medium** (2) and **High** (3) to **Very high** (4).
2. Choose **New convenience sensitivity** for everyday motion detection,
   then **Apply convenience**. For security detection use **New security
   sensitivity**, **Apply security** and confirm. Each button sends one
   setting. The two selectors can hold separate unsaved edits.
3. Check both current levels after applying. Confirm the result in Hue before
   relying on it. To undo, reapply the recorded level to the same service.
   If verification fails or both levels change, pause related automations,
   refresh and inspect both settings in Hue before attempting another change.

An enabled area can have a disabled service. Adjusting its saved level does
not request activation. A disabled service may reject changes. The package
never substitutes the other service. If the whole area is disabled, recovering
or missing either supported range, the card shows the available readings only.
Wait for healthy status and an available Home Assistant entity, then refresh.

### If an area is missing or read-only

1. Compare `motionaware.areas` in the [compatibility report](#read-only-compatibility-report)
   with the Hue app. The report counts areas on the bridge. The selector
   requires a matching motion entity in the Philips Hue integration.
2. Check that the area's motion entity is enabled in Home Assistant. Press
   **Refresh sensors and settings** after adding or renaming an area or
   restoring connectivity. Refresh discards unsaved level selections.
   A room motion group without a matching MotionAware service is excluded.
3. If the area appears without controls, check its health and enabled state,
   the availability of its motion entity and both service ranges. A readable
   level alone does not mean that the service is enabled.

### Use a MotionAware area in an automation

For automations, replace the example entity with the area's binary sensor.
Use `motion_service: convenience` or `motion_service: security`. Omitting the
field on an area selects convenience. Security always requires an explicit
choice. The dashboard confirmation applies only to its security button.
For a physical sensor, omit `motion_service` entirely.

```yaml
action: script.hue_motion_sensor_set_sensitivity
data:
  entity_id: binary_sensor.hallway_motionaware
  motion_service: convenience
  sensitivity: medium
```

## Automation example

Replace `binary_sensor.hallway_motion` with your entity ID. This example sets
a lower sensitivity at 07:00 and a higher one at 22:00. It changes the actual
sensor until the next write, even if Home Assistant stops. It does not replay
a missed time after a restart.

```yaml
alias: Hallway motion sensitivity by time of day
id: hue_hallway_motion_sensitivity_schedule
triggers:
  - trigger: time
    at: "07:00:00"
    id: day
  - trigger: time
    at: "22:00:00"
    id: night
actions:
  - action: script.hue_motion_sensor_set_sensitivity
    data:
      entity_id: binary_sensor.hallway_motion
      sensitivity: "{{ 'low' if trigger.id == 'day' else 'high' }}"
mode: queued
```

The script accepts `low`, `medium` and `high` for all supported models.
Five-level models also accept `very low` and `very high`. Each call specifies
one entity and one level. An automation preserves a pending dashboard level
when it is still supported. A manual refresh discards unsaved edits.
Writes run in order, even when two automations
target different bridges. A request for the current level skips the write.

<a id="hub-data-reader"></a>

## Bridge data reader

The helper finds the bridge by the entity's Hue configuration entry. For
MotionAware it matches the entity's registered service ID to one area and
checks the ownership of both linked services. The hub data sensor stores
the area's ID as its state and reports `health`, `on`, `writable`, `convenience`
and `security` as attributes. Each service has its own level and status.

Physical sensors match by Zigbee address. Names can change or repeat.
Automatic mode checks the registered Home Assistant motion service against
the V1 sensor ID and the owning V2 device. It uses V2 for sensitivity
unless the matched service omits that feature. In that case it uses V1.
An invalid response, a conflicting identity or a failed write stops the
operation. The helper never repeats a write through another API.

If a legacy bridge cannot supply V2 motion services, change all four
`--physical-api auto` arguments in the package to `--physical-api v1`,
check configuration and restart Core. This applies to physical sensitivity
on all registered bridges. It leaves MotionAware and schedules on V2.
Restore `auto` in all four places to resume V2 discovery.

The dashboard sensor keeps its bridge-local numeric ID as its state and
reports the selected entity, bridge label, current level, supported levels,
model, firmware, configuration and motion state as attributes. For physical
sensors, `sensitivity_api` identifies the selected API. A status of
`changing` means the displayed value may still be pending. Wait for
`sensitivity_status` to become `set` before applying another level.

A sensor can take over a minute to confirm a change. The queued script
checks up to 30 times at five-second intervals using reads only.
Other sensitivity requests wait in the queue. If confirmation times out
or Core restarts, check the Hue app and refresh before retrying.
Restarting does not repeat the write.

Reads run at startup, on selection, on refresh and after a successful write
to the displayed sensor. The script also refreshes that sensor when it
starts waiting for confirmation. The background interval is 30 days. A failed read
shows an unknown ID and a diagnostic in the `error` attribute. Check that the
sensor is available, the bridge is registered and the certificate has not
changed. The helper requires one matching sensor and checks the range before
writing. It checks both the bridge response and a fresh read. If verification
fails, check notifications and refresh before retrying. The bridge may have
applied a change even if the response was lost.

### If a bridge changes IP

Once the Philips Hue integration records the new address, wait up to five
minutes or run **Refresh sensors and settings**. The package also checks at
startup. You do not need to press the bridge button for an IP change alone.

The helper reads the host of the same enabled Hue entry from
`/config/.storage/core.config_entries`. It never edits that file. Routine
checks with unchanged IPs make no bridge requests. For a different private
IPv4 address, the helper checks the saved certificate before sending the
existing key, then confirms the saved hardware ID with an authenticated
`GET /clip/v2/resource/bridge`. It updates only the saved IP and refreshes
the selectors. The permanent number, key, certificate pin and local name
stay the same. Other consumers of this registration, including Hue Light
Signals, use the new address on their next read.

If verification fails, the saved address stays in place. Scheduled checks
retry automatically. Run **Refresh sensors and settings** for details.

1. Compare **Bridge IP** with the Hue app and router. Check network access
   and confirm the Philips Hue integration has found the bridge. Missing,
   disabled or ambiguous entries cannot supply an automatic update.
2. If another registration uses the proposed IP or the hardware ID differs,
   check the bridge identities before changing any registration.
3. Only [renew the saved bridge](#credentials-and-recovery) if you confirm
   that the same bridge has a new certificate, its key was revoked or the
   old registration has no hardware ID. Refresh after fixing connectivity.

If the notification reports a registry error, check read access to
`/config/.storage/core.entity_registry` from Home Assistant Core and check
the logs for registry errors. Renewing a bridge cannot fix a registry read.

### Credentials and recovery

Registration trusts the certificate on the first connection. Verify the IP
before pairing. The helper checks the saved certificate fingerprint before
sending the key on subsequent connections.

**Renewing a saved bridge** is a separate operation. Use it only after confirming
a new certificate, a revoked key or a missing saved ID on the same physical bridge.
Select the saved bridge first. Note its permanent number in **Setup status**
before editing **Bridge IP**. Enter the verified IP and press the bridge
button. In **Developer tools > Actions**, use YAML mode. Replace
`Hue Bridge 1` with the permanent label, for example `Hue Bridge 12`.
The renewal field always uses the numbered label, even with a local name.

```yaml
action: script.hue_motion_sensor_register_hub_user
data:
  renew_hub: Hue Bridge 1
```

The entered IP must identify the named bridge. A successful renewal replaces
only that bridge's saved address and key. Check the registrations with the report.

The unencrypted file `/config/data/hue-motion-sensitivity.json` contains
bridge keys. The helper creates it with owner-only permissions on Linux.
Protect the file and backups. Never publish them or place the file in
`www`. If you remove and recreate a Hue integration entry, its identifier
can change. [Remove the old registration](#remove-a-saved-bridge) if it
prevents pairing, then register that bridge again.

## Upgrade and rollback

### Upgrade from 2.x or 3.0.x to 3.1.0

1. Back up the private registration file. Install the matching 3.1.0 YAML
   and Python files, check the configuration and restart Core. Existing
   registrations carry over on the same bridge. If you have replaced the
   physical bridge, [register the new bridge](#register-your-hue-bridges).
   Renewal only works for the original hardware.
2. Existing 2.7.0 cards and automation calls still work. Update the daily
   card from the [vertical stack](#suggested-lovelace-layout) to show API and status.
   From 2.6.0 you can append just the final conditional **Edit schedule**
   card. From 2.5.0 append the final three cards for schedules.
   If upgrading from
   2.3.3 or earlier, add **Remove bridge** and its confirmation dialog from the
   [setup card](#suggested-lovelace-layout). If upgrading from 2.3.1 or
   earlier, also add the three name controls. From 2.2 or earlier, include
   **Saved bridges** if missing.
3. Refresh and check the saved bridges. If upgrading from 2.3.1 or earlier,
   the first refresh caches Hue names. Review automations that compare
   bridge names as text. Entity IDs and numbered renewal labels stay the same.

To stop automatic IP updates, restore the previous matching 3.0.x package
and helper, check configuration and restart Core. Updated addresses work
with the previous registration format.

### Roll back to an earlier 2.x version

For 2.7.0, wait for pending changes to finish and restore any changed
levels in Hue. Restore both 2.7.0 files, check configuration and restart
Core. Keep your registrations and remove the API and status lines from
the daily card if you added them.

For 2.6.0, remove the **Edit schedule** card and callers of the Apply and
setter scripts. Restore both 2.6.0 files, check configuration and restart
Core. Reverting the package leaves edited times on Hue. Restore them
separately in Hue or before downgrading.

For 2.5.0, remove all three schedule cards and any callers of schedule
scripts or sensors. Restore the matching 2.5.0 package and helper,
check configuration and restart Core. Keep the existing registrations.

For versions before 2.5.0, follow the additional steps below.

Pause automations targeting areas and restore any changed levels before
rolling back. Restore the earlier daily card. Version **2.3.4** accepts the
same registrations. For 2.3.3 or earlier, remove the **Remove bridge** button.
Rolling back the code does not restore
[removed registrations](#remove-a-saved-bridge). Before replacing the files,
check the requirements for your target version.

- **2.3.3** accepts the current registration format.
- **2.3.2** rejects numbered local names. Choose **Use Hue app name** for
  those bridges before rolling back.
- **2.3.0 or 2.3.1** ignore optional name fields. Remove the three name controls.
- **2.0 through 2.2** reject bridge numbers above 2. Keep the newer file
  private and restore a compatible registration backup if needed.

Restore the matching older YAML and helper, check the configuration and
restart Core.

### Upgrade from 1.x

1. Record your original sensitivity levels and back up the old package,
   helper and Home Assistant configuration privately. Pause automations
   that use the old selectors during the upgrade.
2. Replace both files, check the configuration, restart and pair each bridge.
   Existing entity IDs remain. The old username helper now shows registration
   status. The bridge list helper shows names or a count. Old API keys are not
   imported. Update any custom logic reading those helpers or invoking shell
   commands directly to use the script above.
3. Test one sensor at a time. Check that the other sensors stay unchanged.
   Verify the original levels can be restored before resuming automations.
   Remove obsolete bridge access when rollback is no longer needed. Old
   credentials may remain in history, traces or backups.
4. To roll back, restore the previous matching package and helper together,
   check configuration, restart and re-register old bridge access if needed.
   Restoring files does not undo a change already made on a bridge.
