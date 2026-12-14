# Zone Registration Package

Active

Path references in this document:

| Context | Package path |
| --- | --- |
| Home Assistant runtime | `/config/packages/zone_registration.yaml` |
| Helper script | `/config/packages/zone_registration.sh` (invoked through Bash in place) |
| Statistics helper | `/config/utils/zone-registration-statistics.py` (read-only) |
| Private CSV records | `/config/data/csv/` |

## What This Package Does

`zone_registration.yaml` tracks days and time spent in selected zones and writes entries to CSV files under `/config/data/csv/`. This directory is outside Home Assistant's public web storage. Retrieve CSV exports through authenticated SSH/SFTP or your private file share; no public download link is provided.

The package supports both:

- manual updates from Lovelace helper controls
- automatic updates from zone state change events based on saved person+zone config

## Main Entities

Helpers:

- `input_select.zone_registration_config`
- `input_select.zones`
- `input_select.person_entities`
- `input_datetime.zone_registration_date_start`
- `input_datetime.zone_registration_date_end`
- `input_boolean.zone_registration_enter`
- `input_boolean.zone_registration_leave`
- `input_boolean.zone_registration_review`
- `input_text.zone_registration_comment`
- `input_text.zone_registration_config_label`
- `input_text.zone_registration_config`

Template entities:

- `sensor.zone_registration_filename` (`unique_id: zone_registration_filename`)
- `binary_sensor.zone_registration_config_valid` (`unique_id: zone_registration_config_valid`)

Command line sensor:

- `sensor.zone_registration_statistics`

Scripts:

- `script.zone_registration_save_config`
- `script.zone_registration_update_csv`
- `script.zone_registration_update_csv_from_lovelace`
- `script.zone_registration_update_csv_range_from_lovelace_gui`
- `script.zone_registration_remove_date_csv_from_lovelace`

Automations:

- `automation.zone_registration_initialize_start_values`
- `automation.zone_registration_fill_input_select_with_data`
- `automation.zone_registration_auto_update_input_select_when_config_changes`
- `automation.zone_registration_register_configured_zone_events`

## Core Flow

1. Ensure package and registration script are present under `/config/packages/`, and the statistics helper is present under `/config/utils/`.
2. Ensure `/config/data/csv` exists (`mkdir -p /config/data/csv` on the HA host). The initial-setup automation also creates it. Keep the Bash script at `/config/packages/zone_registration.sh`; it is not moved at startup.
3. Select `input_select.zones`, `input_select.person_entities`, and a label in `input_text.zone_registration_config_label`.
4. Run `script.zone_registration_save_config`.
5. Use:
   - `script.zone_registration_update_csv_from_lovelace` for one day
   - `script.zone_registration_update_csv_range_from_lovelace_gui` for a date range
   - `script.zone_registration_update_csv` for direct service-driven updates (supports explicit `filename`)

## Statistics Contract And Activation

The statistics sensor calls `python3 /config/utils/zone-registration-statistics.py`
with the filename derived from the selected config label. It polls every 3600
seconds; config selection and automatic registration also request an update.
The helper only reads the selected CSV and emits `monthly` and `yearly` arrays,
sorted by month and year. Monthly entries contain `month`, `date` (the first of
the month), `days`, and `year`; yearly entries contain `year` and `days`.
The sensor state remains the final sorted year's count, or zero for no data.

To preserve the previous jq behavior, counting skips the header and the final
newline-split item. An unterminated final row is therefore omitted. Duplicate,
blank, and malformed rows are counted without date validation; semicolon fields
after the first field do not affect statistics. An unreadable or missing file
returns `{"monthly":[],"yearly":[]}` with exit status zero and no error output.
The existing sensor availability rules and fallback filename remain unchanged.

To inspect a CSV file, run
`python utils/zone-registration-statistics.py --file <file.csv>`.
The helper also supports `--help` and `--version`.

Install the YAML and statistics helper together at the paths listed above.
Validate the deployed config, then reload Command line
configuration or restart Home Assistant. Verify the selected filename, sensor
state, both attributes, and repair status after an update. Runtime behavior and
repair clearance cannot verify statically. Rollback restores the prior YAML
command; registration CSV files and saved helper state need no migration or reset.

Existing installations with CSV files under `www` need a coordinated
private-storage migration. Preserve existing data, stop writers during the
move, and update all readers and writers before retiring the old directory.
Merely changing the YAML does not move records. File integration notifications
also require `/config/data/csv` in `homeassistant.allowlist_external_dirs`.

## Known Constraints

- Config is stored in `input_text.zone_registration_config` (`max: 255`), so practical config count is limited.
- Registration still depends on its Bash/GNU utilities; statistics require only the Python standard library.
- CSV and statistics behavior depends on runtime file contents and cannot verify statically.
