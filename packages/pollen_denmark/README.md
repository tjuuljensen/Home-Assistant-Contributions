# Pollen Denmark Package

Track pollen measurements and forecasts for eastern or western Denmark.
The package fetches data directly from Astma-Allergi Danmark.

## Installation

[Enable packages](../../README.md#install-a-package) if needed. If you’re replacing `pollen_dk`, record the
entity IDs used in your dashboards and automations before removing that
integration. Eastern sensors now use the `_ost` suffix and forecast attributes
have changed. See the [migration examples in the YAML](pollen_denmark.yaml).

**Download one file.** The sensors and helpers work without custom cards.

On GitHub, open the file and choose **Download raw file**.

| Download | Save as |
| --- | --- |
| [pollen_denmark.yaml](pollen_denmark.yaml) | `/config/packages/pollen_denmark.yaml` |

1. Check the configuration and restart Home Assistant.
2. Choose **Øst** or **Vest** in `input_select.pollen_region`. Enter the
   pollen types you want to prioritise in `input_text.pollen_allergies`,
   for example `birk` or `græs`.
3. Press `input_button.pollen_update_feed` and check
   `sensor.pollen_feed_last_fetched` in **Developer Tools → States**.
   The source’s own publication time is shown in `sensor.pollen_update_time`.

## Optional dashboard

The [YAML header](pollen_denmark.yaml) contains two commented examples.
Copy the one you want into a **Manual** dashboard card and remove the leading
`#` and following space from each line. Keep the remaining indentation.

- The [configuration card](images/pollen_config.png) uses built-in controls.
- The [forecast display](images/pollen_forecast_card.png) uses
  [Auto-Entities](https://github.com/thomasloven/lovelace-auto-entities) and
  [ApexCharts Card](https://github.com/RomRider/apexcharts-card) for the charts,
  plus [Hui Element](https://github.com/thomasloven/lovelace-hui-element) and
  [Card Mod](https://github.com/thomasloven/lovelace-card-mod) for the formatted forecast.

## What This Package Does

`pollen_denmark.yaml` provides a full pollen monitoring package for Denmark using:

1. REST sensors for East (`48`) and West (`49`) pollen feed data.
2. Template sensors with normalized state and attributes for UI and automations.
3. Helpers and automations to control update timing and region selection behavior.

The package is designed to replace the old `pollen_dk` integration style with package-native entities.

## Main Helpers And Entities

- `input_button.pollen_update_feed`
  - Manual refresh trigger.
- `input_text.pollen_allergies`
  - Free-text allergy terms used by `binary_sensor.pollen_in_the_air` attributes.
- `input_select.pollen_region`
  - Region selector (`Øst` / `Vest`) used by region-aware logic.
- `sensor.pollen_timestamp_start_of_today`
  - Start-of-day timestamp helper.
- `binary_sensor.pollen_updated_today`
  - Indicates whether feed data has been updated today and exposes `in_pollen_season`.
- `binary_sensor.pollen_in_the_air`
  - Region-aware in-season status with allergy reporting attributes.
- `sensor.pollen_update_time`
  - Source feed update time from astma-allergi.dk.
- `sensor.pollen_feed_last_fetched`
  - Last fetch time from Home Assistant.

## Data Flow

1. REST sensors fetch and normalize raw pollen JSON.
2. Template sensors map each pollen type to stable entity states/attributes.
3. Update automation refreshes `sensor.pollen_update_time` using seasonal/time-window logic.
4. Region and allergy helpers drive dashboards and health-related automations.
