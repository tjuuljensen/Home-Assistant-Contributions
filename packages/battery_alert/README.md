# Battery Alert Package

Battery Alert 3.1.0 finds battery sensors, reports low or unavailable batteries
and sends a daily warning through your chosen notification route.

## Installation

You need sensors with `device_class: battery`. [Enable packages](../../README.md#install-a-package) if needed.
If you’re upgrading from 2.2, read the [migration steps](#migration-from-22) first.

**Download both files.** The package imports the template to select batteries
and format notifications.

On GitHub, open each file and choose **Download raw file**. Create any missing folders.

| Download | Save as |
| --- | --- |
| [battery_alert.yaml](battery_alert.yaml) | `/config/packages/battery_alert.yaml` |
| [battery_alert.jinja](../../custom_templates/battery_alert.jinja) | `/config/custom_templates/battery_alert.jinja` |

1. Reload custom templates in **Developer Tools → YAML**, check the Home
   Assistant configuration and restart Home Assistant.
2. In `input_select.notifier_format`, choose **Persistent** for notifications
   in Home Assistant. For **Notify**, set `input_text.notifier_name` to a
   working `notify.*` action on your system.
3. Set the [threshold and daily check time](#helpers). In **Developer Tools → States**,
   check that `binary_sensor.low_batteries` is available and inspect its
   `battery_sources` attribute. See [verification](#deployment-and-verification)
   for more checks.

The [optional dashboard](#recommended-dashboard-card) includes built-in
controls and a dynamic list that requires Auto-Entities.

## Architecture

The package uses a template binary sensor and an automation for daily
notifications and route changes. It works without the `alert` integration.

- `custom_templates/battery_alert.jinja` owns battery selection, classification,
  sorting, and message formatting.
- `binary_sensor.low_batteries` is the derived status. It is `on` when one or
  more selected batteries need attention.
- `automation.battery_alert_notification` sends or clears notifications.
- Battery entities are selected when they are sensors with
  `device_class: battery`.
- Hidden entities, restored entities, and entities with
  `battery_alert_disabled: true` are excluded.

The package no longer maintains `group.battery_status`, polls every minute, or
mirrors the condition into an input boolean. Changes to battery entities and
configuration helpers cause the template binary sensor to update naturally.

## Helpers

- `input_number.battery_alert_threshold_max`
  - Inclusive numeric threshold. A value at or below it is low.
- `input_boolean.battery_alert_include_unavailable`
  - Adds `unknown` and `unavailable` battery sensors to the warning.
- `input_select.notifier_format`
  - `Notify` sends through a configured `notify.*` action.
  - `Persistent` uses a Home Assistant persistent notification.
- `input_text.notifier_name`
  - Runtime notify action, for example `notify.teejay`.
  - Invalid values that do not start with `notify.` fall back to
    `notify.teejay`.
- `input_datetime.low_battery_notification_check`
  - Time of the daily warning.

## Derived Status

`binary_sensor.low_batteries` exposes these attributes for dashboards and
diagnostics:

- `threshold`
- `include_unavailable`
- `low_battery_entities`
- `unavailable_battery_entities`
- `low_battery_count`
- `unavailable_battery_count`
- `battery_sources`
- `message`

Numeric notification values use
`states(entity_id, rounded=true, with_unit=true)`. This uses Home Assistant's
formatted sensor state, including the precision configured for the entity,
instead of reformatting the raw number in the package.

### Identify a battery

The message shows the device name, area and manufacturer/model, skipping
duplicate labels. For example, a thermostat named after its room can appear as
`Office - Danfoss Ally™ Radiator Thermostat: 10 %`. If both manufacturer and
model are missing, the message uses the integration domain or, as a last
resort, the entity ID.

Open `binary_sensor.low_batteries` in Developer Tools > States and find the
sensor ID under `battery_sources`. Each entry contains `name`, `area`,
`manufacturer`, `model` and `integration` (the configuration entry domain).
Missing registry fields are empty strings. The lookup covers both entity
lists, even when unavailable sensors are excluded from notifications.

To inspect one entry in Developer Tools > Template, replace the example ID
with an ID from either list.

```jinja
{% set sources = state_attr('binary_sensor.low_batteries', 'battery_sources') or {} %}
{{ sources.get('sensor.office_battery', {}) | to_json(pretty_print=true) }}
```

## Notification Behavior

The daily trigger only sends when `binary_sensor.low_batteries` is `on`.

- `Notify`
  - Sends a tagged notification through `input_text.notifier_name`.
  - A later daily warning replaces the existing tagged notification on clients
    that support tags.
  - The notification is cleared when the battery condition resolves or the
    route changes.
- `Persistent`
  - Creates or updates one persistent notification immediately when the alert
    details change and at the daily check.
  - Dismisses it when the condition resolves or the route changes.

Changing the notification type or notify action at runtime moves an active
warning to the newly selected route.

## Per-Entity Opt-Out

Add this customization to exclude a battery entity:

```yaml
homeassistant:
  customize:
    sensor.some_battery_entity:
      battery_alert_disabled: true
```

## Recommended Dashboard Card

The dynamic example requires
[`custom:auto-entities`](https://github.com/thomasloven/lovelace-auto-entities).
It reads battery entities directly and does not depend on a maintained group.

```yaml
type: vertical-stack
cards:
  - type: entities
    title: Battery Alert
    show_header_toggle: false
    state_color: true
    entities:
      - entity: binary_sensor.low_batteries
      - entity: input_number.battery_alert_threshold_max
      - entity: input_boolean.battery_alert_include_unavailable
      - entity: input_select.notifier_format
      - entity: input_text.notifier_name
      - entity: input_datetime.low_battery_notification_check
      - entity: automation.battery_alert_notification

  - type: custom:auto-entities
    card:
      type: entities
      title: Battery Sensors
      show_header_toggle: false
    filter:
      include:
        - domain: sensor
          attributes:
            device_class: battery
      exclude:
        - attributes:
            battery_alert_disabled: true
        - attributes:
            restored: true
    sort:
      method: state
      numeric: true
```

The built-in dashboard fallback cannot expand a dynamic entity query. Use the
first `entities` card by itself; its binary sensor state, counts, entity lists,
and message still expose the complete alert result.

## Migration From 2.2

Version 3.0 removes these legacy entities and paths:

- `group.battery_status`
- `automation.battery_alert_update_status_group_members`
- `input_boolean.low_batteries`
- `input_number.battery_alert_threshold_min`
- `automation.battery_alert_delete_a_sensor`
- `input_text.delete_battery_sensor`
- the `Slack` notification option
- all package-managed MQTT battery discovery and deletion behavior

Before deploying version 3.0, update dashboards that reference those entities.
The live phone dashboard was found to contain such references and is not stored
in this repository, so it must be migrated separately.

Additional migration notes:

- `binary_sensor.low_batteries` replaces `input_boolean.low_batteries`.
- `Notify` replaces the previous option named `Default`.
- If the old minimum threshold was `-1`, turn on
  `input_boolean.battery_alert_include_unavailable` to retain unavailable-sensor
  warnings.
- Obsolete entity-registry entries may remain visible until removed through the
  Home Assistant UI after the package has been restarted successfully.
- Investigate restored battery sensors at their source before deleting them;
  the package excludes them but does not mutate the entity registry.

## Deployment And Verification

Install the matching YAML and Jinja files together. For an upgrade from 3.0,
reload custom templates first and then template entities, or restart Home
Assistant. When upgrading from 2.2, restart to unload the removed entities.

After reloading or restarting, check the following.

1. `binary_sensor.low_batteries` is available and the keys in `battery_sources`
   match the combined low and unavailable entity lists.
2. Adjusting the maximum threshold updates the binary sensor.
3. Toggling unavailable handling updates the result.
4. Both notification routes work, and changing routes clears the old warning.
5. The daily trigger sends only while the binary sensor is `on`.

No ESPHome recompile or reflash is required.

## Change History

- 3.1.0 (2026-12-26)
  - Added device details to alerts and a source lookup for each listed battery.
- 3.0.0 (2026-08-23)
  - Replaced the dynamic group and minute polling with direct device-class
    selection.
  - Replaced the synchronized input boolean with a template binary sensor.
  - Replaced the minimum-threshold sentinel with an unavailable-sensor toggle.
  - Kept runtime Notify/Persistent selection and removed Slack.
  - Removed legacy MQTT cleanup helpers and automation.
  - Centralized selection and message formatting in a custom template.
- 2.2.0 (2026-08-23)
  - Used Home Assistant sensor formatting for notification values.
  - Removed the legacy MQTT sensor-creation automation.
