# Zone Registration Package

Track days and time spent in a zone, record arrivals or departures automatically
and add missed days by hand. Visit records are private CSV files under
`/config/data/csv/`. Use authenticated SSH, SFTP or a private file share
to retrieve them.

## Installation

You need a person and a zone in Home Assistant. The environment running
Home Assistant must provide Bash, GNU `date`, `realpath`, `mktemp`, `awk`
and Python 3.9+. [Enable packages](../../README.md#install-a-package) if needed.
If your records are under `/config/www/csv/`, read the
[migration notes](#statistics-contract-and-activation) before updating.

**Download all three files.** Home Assistant calls the Bash writer and the
Python statistics reader at the exact paths shown below.

On GitHub, open each file and choose **Download raw file**. Create any missing folders.

| Download | Save as |
| --- | --- |
| [zone_registration.yaml](zone_registration.yaml) | `/config/packages/zone_registration.yaml` |
| [zone_registration.sh](zone_registration.sh) | `/config/packages/zone_registration.sh` |
| [zone-registration-statistics.py](../../utils/zone-registration-statistics.py) | `/config/utils/zone-registration-statistics.py` |

1. Check the configuration and restart Home Assistant. On first setup the
   startup automation creates `/config/data/csv/`. Make sure Home Assistant
   can write there.
2. [Save a person, zone and label](#core-flow). Check that
   `binary_sensor.zone_registration_config_valid` is on and that
   `sensor.zone_registration_filename` matches the label.
3. After the first visit and statistics refresh, check the `monthly` and
   `yearly` attributes of `sensor.zone_registration_statistics`.

## Optional dashboard

The [YAML header](zone_registration.yaml) includes configuration, editor and
statistics cards. Copy each example separately into a **Manual** dashboard
card and remove the first `#` on each line. The controls use built-in cards.
Only the charts require [ApexCharts Card](https://github.com/RomRider/apexcharts-card).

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

1. Select the zone in `input_select.zones` and the person in
   `input_select.person_entities`. Enter a short label such as `Work` in
   `input_text.zone_registration_config_label`.
2. Run `script.zone_registration_save_config`. Select your saved configuration
   in `input_select.zone_registration_config`.
3. For automatic logging, turn on `input_boolean.zone_registration_enter`
   for arrivals, `input_boolean.zone_registration_leave` for departures, or both.

For manual updates, use `script.zone_registration_update_csv_from_lovelace`
for one day or `script.zone_registration_update_csv_range_from_lovelace_gui`
for a date range. Automations can call `script.zone_registration_update_csv`
with an explicit `filename`.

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

When updating, keep all three files together. After a configuration check
and restart, verify the selected filename, sensor state and both attributes.
If you roll back the statistics reader, restore its matching YAML command.
Keep your existing private CSV files and saved helper state.

Existing installations with CSV files under `www` need a coordinated
private-storage migration. Preserve existing data, stop writers during the
move, and update all readers and writers before retiring the old directory.
Merely changing the YAML does not move records. File integration notifications
also require `/config/data/csv` in `homeassistant.allowlist_external_dirs`.

## Known Constraints

- Config is stored in `input_text.zone_registration_config` (`max: 255`), so practical config count is limited.
- Registration still depends on its Bash/GNU utilities; statistics require only the Python standard library.
- CSV and statistics behavior depends on runtime file contents and cannot verify statically.
