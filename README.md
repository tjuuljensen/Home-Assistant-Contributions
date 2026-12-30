# Home Assistant Contributions

These are tools I built for [Home Assistant](https://www.home-assistant.io/)
to help with everyday tasks, from keeping a wall tablet charged to tracking
days at the office. Pick a task below and install just the files you need.

**Installing a package?** [Enable packages once](#install-a-package), then
follow the link for your task. The file count covers everything you need to
download from this repository for the package. Dashboard examples are separate.

**Looking for a specific file?** Browse the [component index](#component-index).

## What would you like to do?

| Task | What to install | What you need first |
| --- | --- | --- |
| [Control when a device charges](#control-when-a-device-charges) | One of two blueprints | A battery percentage and a smart plug or switch |
| [Use a Flic button](#use-a-flic-button) | Blueprint, plus 1 file for custom timing | A button and the Flic Hub Studio bridge |
| [Test Flic timing](packages/flic_timing/README.md#install-the-tester) | 1 package file and a dashboard card | A button and the Flic Hub Studio bridge |
| [See which batteries need replacing](#see-which-batteries-need-replacing) | **2 files** · YAML and Jinja | Battery sensors |
| [Copy or move to-do items](#copy-or-move-to-do-items) | Blueprint or 1 package file | Two Home Assistant to-do lists |
| [Adjust Hue motion sensitivity and edit start times](#adjust-hue-motion-sensitivity) | **2 files** · YAML and Python | Philips Hue integration and a supported sensor or MotionAware area |
| [Track days spent at a location](#track-days-spent-at-a-location) | **3 files** · YAML, Bash and Python | A person and a zone |
| [Check the pollen forecast in Denmark](#check-the-pollen-forecast-in-denmark) | 1 package file | Your region and pollen types |
| [Follow local fire service reports in Denmark (ODIN)](#follow-local-fire-service-reports-in-denmark) | **2 files** · YAML and Jinja | ODIN feeds in Feedparser |
| [Check configuration files or unpack a backup](#maintain-your-home-assistant-setup) | A standalone tool | Python on your computer |

**Importing a blueprint?** Use the import button under your task, then create
an automation for charging or Flic buttons, or a script for to-do lists.
Select the blueprint, fill in the form and save.

<details>
<summary>Import a blueprint without the button</summary>

Open the blueprint’s YAML link and copy its raw file URL. In Home Assistant,
go to **Settings → Automations & scenes → Blueprints → Import blueprint**
and paste the URL.

</details>

## Install a package

Here, `/config/` means the folder containing Home Assistant’s `configuration.yaml`.

1. Open `configuration.yaml` in your Home Assistant configuration folder.
   If you already load packages, keep your current setup. Otherwise, create
   a `packages` folder next to `configuration.yaml` and add the following
   setting. If you already have a `homeassistant:` section, add only the
   indented line to it.

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

2. [Choose a task](#what-would-you-like-to-do). Open **each required file**
   on GitHub and choose **Download raw file**. Save it at the path shown
   for that task. Create missing folders and keep the filenames unchanged.
   For example, ODIN needs a file in `packages/` and another in
   `custom_templates/`. Copying the ODIN package folder alone misses the template.
3. Update any example settings in the YAML. If you added a `.jinja` file,
   reload custom templates under **Developer Tools → YAML**. Check the Home Assistant
   configuration and restart once the check passes.
4. Follow the checks for your task. If you use a dashboard example, paste
   the card YAML into a dashboard. Keep it out of `/config/packages/`.

## Control when a device charges

Both blueprints start charging at **20%** and stop at **80%** by default.
You can set the start level from **1% to 99%** and the stop level from
**50% to 100%**. For example, choose **65%** and **80%** to start charging
at or below 65% and stop at or above 80%. Between those levels, the switch
keeps its current state.

Keep the start level below the stop level. If the start level is equal to
or higher than the stop level, the automation starts charging one percentage
point below the stop level. For example, setting both sliders to **80%**
starts charging at **79%**. The saved slider values stay unchanged.

### The device stays plugged in

For a wall-mounted tablet or a camera that stays on the same charger, select
the battery sensor and the switch that powers the charger.

[![Import the always-on charging automation into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/blob/main/blueprints/device_charge_control/device_charger_control_always_on.yaml)
[View the always-on blueprint](blueprints/device_charge_control/device_charger_control_always_on.yaml)

### You take the device with you

For a laptop you undock or a phone you take to work, also select a **device
tracker**. The automation can turn the plug on when the device comes back
online and give a low battery a little more charging time when it goes offline.

[![Import the portable device charging automation into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/raw/refs/heads/main/blueprints/device_charge_control/device_charger_control_plugged_in_and_out.yaml)
[View the portable device blueprint](blueprints/device_charge_control/device_charger_control_plugged_in_and_out.yaml)

**Missing your laptop’s battery level?** Run the [Windows PowerShell script](blueprints/device_charge_control/scripts/Send-LaptopBatteryStatus.ps1)
or the [Linux script](blueprints/device_charge_control/scripts/send_laptop_battery_status.sh)
on the laptop to send readings to Home Assistant. The [Linux setup guide](blueprints/device_charge_control/scripts/linux_trigger_configuration.md)
shows how to send updates on a schedule or when power changes.

## Use a Flic button

Use one automation per button. For example, a single tap toggles a bedside
light, a double tap activates a scene and a hold turns the lights off.
Leave gestures you don't use empty.

1. Connect the button through the [Flic Hub Studio bridge](https://github.com/tjuuljensen/flic-hub-home-assistant).
   In **Developer Tools > States**, check that `binary_sensor.flic_<address>`
   changes with each press and that its `_connectivity` sensor is on.
2. Choose how to recognize gestures.
   - **Custom timing** (default) supports one to five taps and a hold.
     [Install the package](#install-a-package) before using this mode.
     Save [flic_timing.yaml](packages/flic_timing/flic_timing.yaml) as
     `/config/packages/flic_timing.yaml` and check that
     `script.flic_timing_measure` exists after restarting.
     Start with a 500 ms gap from release to the next press
     and an 800 ms hold. Actions run after one quiet gap.
   - **Native Flic** uses the hub's single tap, double tap and hold events
     immediately. It needs REST 1.3.0 or MQTT 2.0.0-mqtt.2 or newer and
     works without the package. A new gesture interrupts the previous
     action list. Custom thresholds and taps 3-5 are ignored.
3. Import the blueprint below and create an automation. Select the main
   button sensor, choose **Gesture recognition** and expand the gestures
   you want to configure. Disable any replaced handlers before testing.

[![Import Flic button gestures into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/blob/main/blueprints/flic_button/flic_button.yaml)
[View the Flic blueprint](blueprints/flic_button/flic_button.yaml)

**Did a double tap arrive as two single taps?** The
[Flic timing tester](packages/flic_timing/README.md) shows the gap between
presses and compares the hub and Home Assistant readings. Start with
**Feedback only**. To use the tester, install the timing package and paste
[flic-timing-card.yaml](packages/flic_timing/flic-timing-card.yaml) into a
**Manual** dashboard card. The tester works without the blueprint.

**Switching bridges?** Stop the old bridge first. Keep the same button and
connectivity entity IDs. Native Flic checks the button's `bridge_transport`
attribute automatically and ignores missing or unknown values. For MQTT,
check that `event.flic_<address>_action` updates with each gesture.

## See which batteries need replacing

Battery Alert finds your battery sensors automatically. Choose a warning level
and a time of day to get one message listing the devices that need attention.
You can include sensors that have stopped reporting, skip individual devices,
or keep a notice in Home Assistant until the problem clears.

**Battery Alert requires both files.** [Enable packages](#install-a-package)
and download the matching YAML and template together.

| Download | Save as |
| --- | --- |
| [battery_alert.yaml](packages/battery_alert/battery_alert.yaml) | `/config/packages/battery_alert.yaml` |
| [battery_alert.jinja](custom_templates/battery_alert.jinja) | `/config/custom_templates/battery_alert.jinja` |

After restarting, check `binary_sensor.low_batteries`. Choose **Persistent**
for a Home Assistant notification or set your own `notify.*` action for
**Notify**. See the [notification settings](packages/battery_alert/README.md#helpers)
and [optional dashboard card](packages/battery_alert/README.md#recommended-dashboard-card).

## Copy or move to-do items

Keep a master packing list and copy it before each trip, or move unfinished
tasks from this week’s list to next week’s. You can select completed items,
open items, or both.

**Use the same two lists each time?** Import the blueprint, create a script,
and choose the two lists and the items to include.

[![Import the to-do list script into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/raw/refs/heads/main/blueprints/copy_move_todo_list/copy_move_todo_list.yaml)
[View the to-do blueprint](blueprints/copy_move_todo_list/copy_move_todo_list.yaml)

**Want to choose the lists each time?** Use the [package](#install-a-package)
on its own. Save [copy_move_todo_list_package.yaml](packages/copy_move_todo_list/copy_move_todo_list_package.yaml)
as `/config/packages/copy_move_todo_list_package.yaml`. After restarting,
try [an example call](packages/copy_move_todo_list/README.md#example-calls)
to `script.todo_list_copy`.

Start with **Copy** to keep the original items. **Move** removes each item
from the source after copying it. Repeating a copy can create duplicates.

<a id="adjust-a-hue-motion-sensor"></a>

## Adjust Hue motion sensitivity

Adjust a physical Hue motion sensor or a MotionAware area and edit existing
schedule start times. [Upgrading an existing installation?](packages/hue_motion_sensor_sensitivity/README.md#upgrade-and-rollback)

**Hue requires both files.** Check [compatibility](packages/hue_motion_sensor_sensitivity/README.md#compatibility)
and [enable packages](#install-a-package). The helper needs Python 3.9+
inside Home Assistant and stores bridge credentials under `/config/data/`.

| Download | Save as |
| --- | --- |
| [hue_motion_sensor_sensitivity.yaml](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.yaml) | `/config/packages/hue_motion_sensor_sensitivity.yaml` |
| [hue-motion-sensor-hub-data.py](utils/hue-motion-sensor-hub-data.py) | `/config/utils/hue-motion-sensor-hub-data.py` |

After restarting, add the [dashboard controls](packages/hue_motion_sensor_sensitivity/README.md#suggested-lovelace-layout),
[register your bridges](packages/hue_motion_sensor_sensitivity/README.md#register-your-hue-bridges)
and run the [read-only compatibility report](packages/hue_motion_sensor_sensitivity/README.md#read-only-compatibility-report).

<details>
<summary>Adjust sensitivity and edit a schedule</summary>

You can [change a schedule start time](packages/hue_motion_sensor_sensitivity/README.md#edit-a-schedule-start-time)
for a physical Hue motion sensor or a MotionAware area. Select an existing
time slot, set its new start and confirm **Apply start time**. The previous
slot ends at the new start. Scenes, timeouts and sensitivity stay the same.

You can also [edit a start time from an automation](packages/hue_motion_sensor_sensitivity/README.md#change-a-time-from-an-automation).
Read the schedule first so the change uses its current revision. Use the
Hue app to create schedules or add slots.

For [MotionAware areas on Hue Bridge Pro](packages/hue_motion_sensor_sensitivity/README.md#adjust-a-motionaware-area),
you can adjust convenience and security sensitivity separately.
If your hallway lights come on too easily, lower the area's convenience
sensitivity and leave security sensitivity unchanged. To change security
sensitivity in an automation, specify `motion_service: security`.

Physical sensors stay paired with the Hue Bridge. The dashboard offers the
three or five levels each sensor supports. Existing physical sensor
automations still work without a `motion_service` field.

</details>

## Track days spent at a location

How many days did you work at the office this month? Choose a person and
a zone, then let Zone Registration log arrivals and departures. You can add
missed days by hand and review monthly and yearly totals.

**Zone Registration requires all three files.** [Enable packages](#install-a-package)
and make sure Home Assistant can run Bash, GNU utilities and Python 3.9+.

| Download | Save as |
| --- | --- |
| [zone_registration.yaml](packages/zone_registration/zone_registration.yaml) | `/config/packages/zone_registration.yaml` |
| [zone_registration.sh](packages/zone_registration/zone_registration.sh) | `/config/packages/zone_registration.sh` |
| [zone-registration-statistics.py](utils/zone-registration-statistics.py) | `/config/utils/zone-registration-statistics.py` |

The Bash script records visits. The Python script calculates totals. After
restarting, [save a person, zone and label](packages/zone_registration/README.md#core-flow)
and choose whether to log arrivals, departures or both. Check
`sensor.zone_registration_statistics` after recording a visit.
Retrieve your records from `/config/data/csv/` over SSH, SFTP or a private file share.

> **Upgrading from public storage?** The package won’t move existing records.
> Back up your files, pause writes and move them from `/config/www/csv/` to
> `/config/data/csv/`. Update any custom readers and writers, verify the totals,
> then remove the public copies and download links.
> [Read the migration notes](packages/zone_registration/README.md#statistics-contract-and-activation).

## Check the pollen forecast in Denmark

Choose **Øst** or **Vest** and enter the pollen types you want to see first,
such as `birk` or `græs`. The dashboard shows recent measurements alongside
the forecast and tells you when today’s readings haven’t arrived yet.

If you use the old `pollen_dk` integration, review the migration step in the
[Pollen Denmark guide](packages/pollen_denmark/README.md#installation) first.

**Pollen Denmark requires one file.** [Enable packages](#install-a-package)
and save [pollen_denmark.yaml](packages/pollen_denmark/pollen_denmark.yaml)
as `/config/packages/pollen_denmark.yaml`. After restarting, set
[the region and allergy helpers](packages/pollen_denmark/README.md#main-helpers-and-entities).
Check `sensor.pollen_feed_last_fetched` after a refresh.
The [custom cards](packages/pollen_denmark/README.md#optional-dashboard)
are only needed for the forecast display.

<details>
<summary>Preview the pollen dashboard</summary>

![Pollen measurements and forecasts for the selected region](packages/pollen_denmark/images/pollen_forecast_card.png)

[Before today’s update](packages/pollen_denmark/images/pollen_forecast_card_no_update_today.png) ·
[Region and allergy settings](packages/pollen_denmark/images/pollen_config.png) ·
[Button card](packages/pollen_denmark/images/button_card_example.png)

</details>

## Follow local fire service reports in Denmark

ODIN Feedparser counts incidents at your local stations over the past **24 hours**.
You can temporarily check a feed more often while you wait for a new report.

**Before you start**, [enable packages](#install-a-package), install the
[Feedparser custom integration](https://github.com/custom-components/feedparser)
and [configure your ODIN feeds](packages/odin_feedparser/README.md#source-feeds).
In **Developer Tools → States**, find each feed’s entity ID and check its
`entries` attribute.

**Download both files.** The package imports `odin.jinja` to count incidents,
even if you never add the dashboard card.

| Download | Save as |
| --- | --- |
| [odin_feedparser.yaml](packages/odin_feedparser/odin_feedparser.yaml) | `/config/packages/odin_feedparser.yaml` |
| [odin.jinja](custom_templates/odin.jinja) | `/config/custom_templates/odin.jinja` |

1. In the YAML, [match the source entity IDs and station filters to your feeds](packages/odin_feedparser/odin_feedparser.reference.md#main-dependencies).
   Aarhus and Odense are examples.
2. Reload custom templates, check the configuration and restart Home Assistant.
3. After a feed update, [compare the summary sensors with the feed entries](packages/odin_feedparser/README.md#validation)
   for the same station and 24-hour period.

**Optional dashboard.** The [Markdown card](packages/odin_feedparser/README.md#optional-dashboard) shows **48 hours**
of reports. Set its `odin_entity` and `station` separately.
[Full setup and upgrade guide](packages/odin_feedparser/README.md).

## Maintain your Home Assistant setup

Run these tools from a terminal on your computer. Point them at your own
configuration or backup. Each linked file starts with examples.

| Task | Tool | Requirements |
| --- | --- | --- |
| Check for broken file references after reorganizing YAML | [Check includes](utils/ha-include-check.py) | Python 3.6+ |
| Find sensors that might be unused | [Find unused sensors](utils/find-unused-sensors.py) | Python 3.10+ and PyYAML |
| Reuse [button-card](https://github.com/custom-cards/button-card) templates in another dashboard | [Export templates](utils/export-button-card-templates.py) | Python 3.10+ and PyYAML |
| List the contents of a backup or extract selected archives | [Unpack a backup](utils/hass-backup-unpack.py) | Python 3.10+ and `securetar` for extraction |

Review findings before deleting files or sensors. Templates can build names
dynamically, so a search can miss references. Keep exports and unpacked
backups private because they can contain credentials.

<details>
<summary>Run the tools on Windows or Linux</summary>

From the repository folder, use `--help` to see the options. Use `python3`
if that’s the name of the Python command on your system.

```text
python utils/ha-include-check.py --help
python utils/find-unused-sensors.py --help
python utils/export-button-card-templates.py --help
python utils/hass-backup-unpack.py --help
```

Install only the dependencies you need with `python -m pip install PyYAML`
or `python -m pip install securetar`. For dashboard exports, merge the
exported `button_card_templates` into the top level of the dashboard YAML.

</details>

<details>
<summary>Check include paths before moving or reloading configuration files</summary>

On Windows, replace the example path with your own configuration file.

```powershell
python utils/ha-include-check.py -c "C:/path/to/ha/configuration.yaml"
python utils/ha-include-check.py -c "C:/path/to/ha/configuration.yaml" -u includes
```

In a Home Assistant shell, copy the checker to `/config/utils/` first.

```bash
python3 /config/utils/ha-include-check.py -c /config/configuration.yaml --json
```

The checker reads one file and resolves paths relative to it. It checks
`!include`, `!include_dir_merge_list` and `!include_dir_merge_named`. It skips
nested includes, `!include_dir_named` (including the package example above)
and `!include_dir_list`. Comments and quoted paths can affect the results.
Always run Home Assistant’s configuration check before reloading.

- Without `-c`, the checker reads `configuration.yaml` in the current folder.
- `-u includes` lists files in the `includes/` folder without an explicit
  reference. It skips subfolders and some `customize*` files.
- `--json` produces structured output. `-q` suppresses normal text output.
- Exit codes are `0` for no findings, `1` for findings or a read error, and
  `2` for invalid arguments.

</details>

<details>
<summary>Test a dashboard by temporarily changing an entity’s state</summary>

Copy [set_state.py](python_scripts/set_state.py) to
`/config/python_scripts/set_state.py`. Enable `python_script:` in
`configuration.yaml` and restart Home Assistant. If you already use Python
scripts, reload them after adding the file.

Call `python_script.set_state` with `entity_id` and the new `state` or
attributes. Use `delete_attribute` to remove an attribute. This changes
Home Assistant’s copy of the state. The device itself stays unchanged and
the next integration update can replace your edits.

</details>

## Component index

[Blueprints](#blueprints) · [Packages](#packages) ·
[Templates and scripts](#templates-and-scripts) ·
[Command-line tools](#command-line-tools) ·
[Dashboard examples](#dashboard-examples)

### Blueprints

| File in [`blueprints/`](blueprints/) | Type | Use |
| --- | --- | --- |
| [`copy_move_todo_list.yaml`](blueprints/copy_move_todo_list/copy_move_todo_list.yaml) | Script | Copy or move items between two preset lists |
| [`device_charger_control_always_on.yaml`](blueprints/device_charge_control/device_charger_control_always_on.yaml) | Automation | Control a charger using battery level |
| [`device_charger_control_plugged_in_and_out.yaml`](blueprints/device_charge_control/device_charger_control_plugged_in_and_out.yaml) | Automation | Control a charger using battery level and device presence |
| [`flic_button.yaml`](blueprints/flic_button/flic_button.yaml) | Automation | Assign actions to Flic gestures with custom or native timing |

### Packages

For installation, [enable packages](#install-a-package) and follow the file paths
under [your task](#what-would-you-like-to-do). Use this index to browse the source files.

| Package and guide | YAML in [`packages/`](packages/) | Required companion files |
| --- | --- | --- |
| [Battery Alert](packages/battery_alert/README.md) | [`battery_alert.yaml`](packages/battery_alert/battery_alert.yaml) | [`battery_alert.jinja`](custom_templates/battery_alert.jinja) |
| [Copy/Move To-Do List](packages/copy_move_todo_list/README.md) | [`copy_move_todo_list_package.yaml`](packages/copy_move_todo_list/copy_move_todo_list_package.yaml) | None |
| [Flic timing](packages/flic_timing/README.md) | [`flic_timing.yaml`](packages/flic_timing/flic_timing.yaml) | None |
| [Hue Motion Sensor Sensitivity](packages/hue_motion_sensor_sensitivity/README.md) | [`hue_motion_sensor_sensitivity.yaml`](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.yaml) | [`hue-motion-sensor-hub-data.py`](utils/hue-motion-sensor-hub-data.py) |
| [ODIN Feedparser](packages/odin_feedparser/README.md) · [Entity reference](packages/odin_feedparser/odin_feedparser.reference.md) | [`odin_feedparser.yaml`](packages/odin_feedparser/odin_feedparser.yaml) | [`odin.jinja`](custom_templates/odin.jinja) |
| [Pollen Denmark](packages/pollen_denmark/README.md) | [`pollen_denmark.yaml`](packages/pollen_denmark/pollen_denmark.yaml) | None |
| [Zone Registration](packages/zone_registration/README.md) | [`zone_registration.yaml`](packages/zone_registration/zone_registration.yaml) | [`zone_registration.sh`](packages/zone_registration/zone_registration.sh) and [`zone-registration-statistics.py`](utils/zone-registration-statistics.py) |

### Templates and scripts

| File | Where it runs | Purpose |
| --- | --- | --- |
| [`battery_alert.jinja`](custom_templates/battery_alert.jinja) | `/config/custom_templates/` | Select batteries and format alerts |
| [`odin.jinja`](custom_templates/odin.jinja) | `/config/custom_templates/` | Filter, count and format incident reports |
| [`set_state.py`](python_scripts/set_state.py) | `/config/python_scripts/` | Temporarily edit states and attributes with `python_script.set_state` |
| [`hue-motion-sensor-hub-data.py`](utils/hue-motion-sensor-hub-data.py) | `/config/utils/` | Check compatibility, adjust sensitivity and edit schedule start times for Hue sensors and MotionAware areas |
| [`zone_registration.sh`](packages/zone_registration/zone_registration.sh) | `/config/packages/` | Write visit records to CSV |
| [`zone-registration-statistics.py`](utils/zone-registration-statistics.py) | `/config/utils/` | Calculate monthly and yearly totals from CSV |
| [`Send-LaptopBatteryStatus.ps1`](blueprints/device_charge_control/scripts/Send-LaptopBatteryStatus.ps1) | Windows laptop | Send battery and power readings to Home Assistant |
| [`send_laptop_battery_status.sh`](blueprints/device_charge_control/scripts/send_laptop_battery_status.sh) | Linux laptop | Send the same readings on a [schedule or power event](blueprints/device_charge_control/scripts/linux_trigger_configuration.md) |

### Command-line tools

| File in [`utils/`](utils/) | Purpose |
| --- | --- |
| [`export-button-card-templates.py`](utils/export-button-card-templates.py) | Extract reusable templates from dashboard YAML or storage |
| [`find-unused-sensors.py`](utils/find-unused-sensors.py) | Find sensor definitions with no static references |
| [`ha-include-check.py`](utils/ha-include-check.py) | Check include paths and flag potentially unreferenced files |
| [`hass-backup-unpack.py`](utils/hass-backup-unpack.py) | List or extract Home Assistant backup contents |

See [requirements and command examples](#maintain-your-home-assistant-setup).

### Dashboard examples

- [Flic timing card](packages/flic_timing/flic-timing-card.yaml) with [setup steps and example results](packages/flic_timing/README.md).
- [Battery Alert card](packages/battery_alert/README.md#recommended-dashboard-card)
  and [Hue controls](packages/hue_motion_sensor_sensitivity/README.md#suggested-lovelace-layout)
  are in the package guides.
- [ODIN Markdown card](packages/odin_feedparser/README.md#optional-dashboard) and
  [Pollen Denmark cards](packages/pollen_denmark/README.md#optional-dashboard) are in
  the comments at the top of each YAML file.
- [Zone Registration cards](packages/zone_registration/README.md#optional-dashboard) include visit controls and charts.
- Pollen Denmark screenshots show the [settings](packages/pollen_denmark/images/pollen_config.png),
  [button](packages/pollen_denmark/images/button_card_example.png) and forecast
  [before](packages/pollen_denmark/images/pollen_forecast_card_no_update_today.png)
  and [after](packages/pollen_denmark/images/pollen_forecast_card.png) the daily update.

[Back to the task list](#what-would-you-like-to-do)

## Contributing

[Report a bug](https://github.com/tjuuljensen/Home-Assistant-Contributions/issues/new?template=bug_report.md),
[suggest a feature](https://github.com/tjuuljensen/Home-Assistant-Contributions/issues/new?template=feature_request.md)
or open a pull request. If something went wrong, include what you tried,
what you expected and what happened. Remove private details from examples.

## License

[MIT License](LICENSE)
