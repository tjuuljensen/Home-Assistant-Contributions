# Home Assistant Contributions

These are tools I built for [Home Assistant](https://www.home-assistant.io/)
to help with everyday tasks, from keeping a wall tablet charged to tracking
days at the office. Pick a task below and install just the files you need.

**Looking for a specific file?** Browse the [component index](#component-index)
by type, with links to the source files, companion scripts and guides.

## What would you like to do?

| I want to… | What I’ll need |
| --- | --- |
| [Control when a device charges](#control-when-a-device-charges) | A battery percentage and a smart plug or switch |
| [Use a Flic button](#use-a-flic-button) | A Flic button and a Flic Hub running the Flic Hub Studio bridge |
| [See which batteries need replacing](#see-which-batteries-need-replacing) | Devices that report battery levels to Home Assistant |
| [Copy or move to-do items](#copy-or-move-to-do-items) | Two Home Assistant to-do lists |
| [Adjust Hue motion sensitivity and edit start times](#adjust-hue-motion-sensitivity) | The Philips Hue integration and either a bridge-connected motion sensor or a MotionAware area on a Hue Bridge Pro |
| [Track days spent at a location](#track-days-spent-at-a-location) | A person and a zone, such as Work |
| [Check the pollen forecast in Denmark](#check-the-pollen-forecast-in-denmark) | Your region and the pollen types you care about |
| [Follow local fire service reports in Denmark](#follow-local-fire-service-reports-in-denmark) | ODIN feeds and the Feedparser integration |
| [Check configuration files or unpack a backup](#maintain-your-home-assistant-setup) | Python on your computer |

**New to Home Assistant?** There are two ways to get started with these automations.

- **Import a blueprint** with one of the buttons below. Create an automation
  for charging or Flic buttons, or a script for to-do lists. Select the
  blueprint, fill in the form and save.
- **[Install a package](#install-a-package)** to add a feature such as pollen
  forecasts. You’ll copy a configuration file and any supporting files into
  your Home Assistant folder.

<details>
<summary>Import a blueprint without the button</summary>

Open the blueprint’s YAML link and copy its raw file URL. In Home Assistant,
go to **Settings → Automations & scenes → Blueprints → Import blueprint**
and paste the URL.

</details>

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
     [Install the package](#install-a-package) using
     [flic_timing.yaml](packages/flic_timing/flic_timing.yaml) before using
     this mode. Start with a 500 ms gap from release to the next press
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

**Find comfortable timings.** With the package installed, paste the
[tester card](packages/flic_timing/flic-timing-card.yaml) into a Manual
dashboard card. Select a button, **Any gesture** and **Feedback only**.
Pause this button's blueprint actions while testing. Other listeners may
still run. Try a double tap and adjust **Max gap** until both taps register
together. Choose **Finish testing** and copy your timings into the
automation's **Custom timing settings**. The tester always measures raw
presses, even if the automation uses Native Flic.

**Switching bridges?** Stop the old bridge first. Keep the same button and
connectivity entity IDs. Native Flic checks the button's `bridge_transport`
attribute automatically and ignores missing or unknown values. For MQTT,
check that `event.flic_<address>_action` updates with each gesture.

## See which batteries need replacing

Battery Alert finds your battery sensors automatically. Choose a warning level
and a time of day to get one message listing the devices that need attention.
You can include sensors that have stopped reporting, skip individual devices,
or keep a notice in Home Assistant until the problem clears.

[Set up Battery Alert](packages/battery_alert/battery_alert.README.md)
with the [package](packages/battery_alert/battery_alert.yaml) and its
[notification template](custom_templates/battery_alert.jinja). The guide also
includes a [dashboard example](packages/battery_alert/battery_alert.README.md#recommended-dashboard-card).

## Copy or move to-do items

Keep a master packing list and copy it before each trip, or move unfinished
tasks from this week’s list to next week’s. You can select completed items,
open items, or both.

**Use the same two lists each time?** Import the blueprint, create a script,
and choose the two lists and the items to include.

[![Import the to-do list script into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/raw/refs/heads/main/blueprints/copy_move_todo_list/copy_move_todo_list.yaml)
[View the to-do blueprint](blueprints/copy_move_todo_list/copy_move_todo_list.yaml)

**Want to choose the lists each time?** [Install the package](#install-a-package)
using the [to-do script file](packages/copy_move_todo_list/copy_move_todo_list_package.yaml).
The [examples](packages/copy_move_todo_list/copy_move_todo_list_package.README.md#example-calls)
show how to pass different lists and filters from an automation.

Start with **Copy** to keep the original items. **Move** removes each item
from the source after copying it. Repeating a copy can create duplicates.

<a id="adjust-a-hue-motion-sensor"></a>

## Adjust Hue motion sensitivity

**Version 2.7.0** lets you [change a schedule start time](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#edit-a-schedule-start-time)
for a physical Hue motion sensor or a MotionAware area. Select an existing
time slot, set its new start and confirm **Apply start time**. The previous
slot ends at the new start. Scenes, timeouts and sensitivity stay the same.

You can also [edit a start time from an automation](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#change-a-time-from-an-automation).
Read the schedule first so the change uses its current revision. Use the
Hue app to create schedules or add slots.

For [MotionAware areas on Hue Bridge Pro](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#adjust-a-motionaware-area),
you can adjust convenience and security sensitivity separately.
If your hallway lights come on too easily, lower the area's convenience
sensitivity and leave security sensitivity unchanged. To change security
sensitivity in an automation, specify `motion_service: security`.

Physical sensors stay paired with the Hue Bridge. The dashboard offers the
three or five levels each sensor supports. Existing physical sensor
automations still work without a `motion_service` field.

Check [hardware compatibility](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#compatibility)
and follow the [installation guide](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#installation).
Install the [YAML package](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.yaml)
and [Python helper](utils/hue-motion-sensor-hub-data.py) together. The helper
requires Python 3.9+ and stores bridge credentials under `/config/data/`.

**Upgrading from 2.6.0?** Keep your registrations on the same bridges.
Update both files, check the configuration and restart Home Assistant.
Append the final **Edit schedule** card from the
[daily dashboard stack](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#suggested-lovelace-layout)
to your existing stack. The [upgrade guide](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#upgrade-and-rollback)
covers older versions. The [read-only report](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#read-only-compatibility-report)
shows physical sensor ranges and the status of both MotionAware services.

## Track days spent at a location

How many days did you work at the office this month? Choose a person and
a zone, then let Zone Registration log arrivals and departures. You can add
missed days by hand and review monthly and yearly totals.

[Set up Zone Registration](packages/zone_registration/zone_registration.README.md)
with the [package](packages/zone_registration/zone_registration.yaml),
[CSV writer](packages/zone_registration/zone_registration.sh) and
[statistics reader](utils/zone-registration-statistics.py). You’ll need Bash,
GNU utilities and Python 3.9+. Retrieve your records from `/config/data/csv/`
over SSH, SFTP or a private file share.

> **Upgrading from public storage?** The package won’t move existing records.
> Back up your files, pause writes and move them from `/config/www/csv/` to
> `/config/data/csv/`. Update any custom readers and writers, verify the totals,
> then remove the public copies and download links.
> [Read the migration notes](packages/zone_registration/zone_registration.README.md#statistics-contract-and-activation).

## Check the pollen forecast in Denmark

Choose **Øst** or **Vest** and enter the pollen types you want to see first,
such as `birk` or `græs`. The dashboard shows recent measurements alongside
the forecast and tells you when today’s readings haven’t arrived yet.

[Explore Pollen Denmark](packages/pollen_denmark/pollen_denmark.README.md) ·
[Install the package](#install-a-package) ·
[Get the YAML and dashboard examples](packages/pollen_denmark/pollen_denmark.yaml)

<details>
<summary>Preview the pollen dashboard</summary>

![Pollen measurements and forecasts for the selected region](packages/pollen_denmark/images/pollen_forecast_card.png)

[Before today’s update](packages/pollen_denmark/images/pollen_forecast_card_no_update_today.png) ·
[Region and allergy settings](packages/pollen_denmark/images/pollen_config.png) ·
[Button card](packages/pollen_denmark/images/button_card_example.png)

</details>

## Follow local fire service reports in Denmark

See how many incidents your local stations reported in the past **24 hours**.
The example dashboard card shows **48 hours** of reports. If you’re waiting
for a new report, you can temporarily check the feed more often.

[Configure ODIN Feedparser](packages/odin_feedparser/odin_feedparser.README.md)
with the [package and example card](packages/odin_feedparser/odin_feedparser.yaml)
and [incident template](custom_templates/odin.jinja). Aarhus and Odense are
examples. Use [your own feed IDs and stations](packages/odin_feedparser/odin_feedparser.reference.md#main-dependencies)
in both the package and the card.

## Install a package

1. Open `configuration.yaml` in your Home Assistant configuration folder.
   If you already load packages, keep your current setup. Otherwise, create
   a `packages` folder next to `configuration.yaml` and add the following
   setting. If you already have a `homeassistant:` section, add only the
   indented line to it.

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

2. Open the file links for your task and choose **Download raw file** on
   GitHub. Keep the filenames and place the files as shown below. Create
   any missing folders. Here, `/config/` means your configuration folder.

   | File | Where it goes |
   | --- | --- |
   | The package’s `.yaml` file | `/config/packages/` |
   | Battery Alert or ODIN `.jinja` template | `/config/custom_templates/` |
   | Hue or Zone Registration `.py` helper | `/config/utils/` |
   | Zone Registration `.sh` writer | `/config/packages/` |

3. Follow the feature’s guide to set up any required integrations and replace
   example device or feed names with your own. Reload custom templates if you
   added or changed a `.jinja` file.
4. Run Home Assistant’s configuration check. Once it passes, restart Home
   Assistant and try the feature. You can add dashboard cards separately.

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

Each row lists the files from this repository needed for one package.
See the linked guides for external requirements and [package setup](#install-a-package)
for file locations.

| Package and guide | YAML in [`packages/`](packages/) | Required companion files |
| --- | --- | --- |
| [Battery Alert](packages/battery_alert/battery_alert.README.md) | [`battery_alert.yaml`](packages/battery_alert/battery_alert.yaml) | [`battery_alert.jinja`](custom_templates/battery_alert.jinja) |
| [Copy/Move To-Do List](packages/copy_move_todo_list/copy_move_todo_list_package.README.md) | [`copy_move_todo_list_package.yaml`](packages/copy_move_todo_list/copy_move_todo_list_package.yaml) | None |
| [Flic timing](#use-a-flic-button) | [`flic_timing.yaml`](packages/flic_timing/flic_timing.yaml) | None |
| [Hue Motion Sensor Sensitivity](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md) | [`hue_motion_sensor_sensitivity.yaml`](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.yaml) | [`hue-motion-sensor-hub-data.py`](utils/hue-motion-sensor-hub-data.py) |
| [ODIN Feedparser](packages/odin_feedparser/odin_feedparser.README.md) · [Entity reference](packages/odin_feedparser/odin_feedparser.reference.md) | [`odin_feedparser.yaml`](packages/odin_feedparser/odin_feedparser.yaml) | [`odin.jinja`](custom_templates/odin.jinja) |
| [Pollen Denmark](packages/pollen_denmark/pollen_denmark.README.md) | [`pollen_denmark.yaml`](packages/pollen_denmark/pollen_denmark.yaml) | None |
| [Zone Registration](packages/zone_registration/zone_registration.README.md) | [`zone_registration.yaml`](packages/zone_registration/zone_registration.yaml) | [`zone_registration.sh`](packages/zone_registration/zone_registration.sh) and [`zone-registration-statistics.py`](utils/zone-registration-statistics.py) |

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

- [Flic timing tester](packages/flic_timing/flic-timing-card.yaml) needs the [Flic timing package](#use-a-flic-button).
- [Battery Alert card](packages/battery_alert/battery_alert.README.md#recommended-dashboard-card)
  and [Hue controls](packages/hue_motion_sensor_sensitivity/hue_motion_sensor_sensitivity.README.md#suggested-lovelace-layout)
  are in the package guides.
- [ODIN Markdown card](packages/odin_feedparser/odin_feedparser.yaml) and
  [Pollen Denmark cards](packages/pollen_denmark/pollen_denmark.yaml) are in
  the comments at the top of each YAML file.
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
