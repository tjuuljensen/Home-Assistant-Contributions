# ODIN Feedparser Package

## What This Package Does

`odin_feedparser.yaml` consumes ODIN RSS feed entities from the Feedparser custom integration and exposes normalized incident summary sensors.

The package is primarily used for dashboard badges, Markdown cards, conditional cards, and simple alerting around selected fire station events.

## Main Dependencies

- Feedparser custom integration.
- ODIN feed entities:
  - `sensor.odin_ostjyllands_brandvaesen_feed`
  - `sensor.odin_beredskab_fyn_feed`
- Custom template macros in `/config/custom_templates/odin.jinja`.

## Main Entities

- `sensor.odin_ostjyllands_brandvaesen_feed_summary`
- `sensor.odin_beredskab_fyn_odense_feed_summary`
- `input_number.odin_rapid_poll_duration_minutes` controls the rapid-poll
  window in whole minutes.
- `binary_sensor.odin_ostjylland_aarhus_rapid_polling` is on only while the
  Østjylland/Aarhus rapid-poll window and shared polling script are active.
- `binary_sensor.odin_fyn_odense_rapid_polling` is on only while
  the Fyn/Odense rapid-poll window and shared polling script are
  active.

The two binary sensors can be used as dashboard visibility conditions to hide
their corresponding manual poll controls during an active poll.

The shared polling script runs in parallel mode with a maximum of two active
runs, allowing the Østjylland/Aarhus and Fyn/Odense feeds to poll
at the same time. Each run only starts, checks, and cancels its own feed timer.

## Event selection and unknown reports

Recent entries for the selected station include unrecognized incident types such
as `Springtæppe`. Explicit exclusions take precedence. Known types keep their
existing icons.
Unknown types use 🚨, and `odin_report(summary, remove_station)` returns their
complete RSS summary, including the station and any additional text. Known types
keep the existing first-report formatting and optional station removal.

Counts and event age use a 24-hour window; the card example and rapid polling use
48 hours. Rapid polling also detects new unknown events. An explicit
`exclude_report_regex` still takes precedence for rapid polling and cards that
configure one. The summary sensors do not apply these per-card exclusions.
Missing entries and invalid dates retain the existing empty-result behavior.

### Shared exclusions

`odin_excluded_report_regex()` in `/config/custom_templates/odin.jinja` is the
single shared exclusion list. It excludes `Indsatsleder` (including longer words
starting with it) and the standalone abbreviation `ISL`, case-insensitively.
This covers the feed's `ISL-Forespørgsel` and `ISL-Eftersyn` reports.

Excluded reports never enter the ODIN card's event list or summary count, do not
affect event age or color, and do not stop rapid polling. Additional per-card
or per-poll exclusions still apply. Raw Feedparser entries remain available for
inspection; cards must use `odin_incident_regex()` as shown below rather than
displaying the unfiltered source entries directly.

### Updating an existing Markdown card

The complete card example is in the `odin_feedparser.yaml` header. For an existing
card, keep its station, time window, and explicit exclusions, and make these
changes:

1. Import `odin_report` alongside `odin_icon` and `odin_incident_regex`.
2. Keep the existing `odin_incident_regex()` inclusion test. It now allows unknown
   types while enforcing the shared exclusions. If the test was removed, add
   `and summary is search('(?i)(' ~ odin_incident_regex() ~ ')')` to the condition
   that selects entries, alongside the station and time checks.
3. Replace the report extraction block with:

   ```jinja
   {% set report = odin_report(summary, remove_station) %}
   ```

4. Render the report cell as `<td>{{ report | e }}</td>` so literal characters
   such as `<` and `&` are displayed as text.

`odin_incident_regex()` remains compatible with older cards. Reloading the
macros replaces their keyword allowlist with the shared exclusions, but those
cards need the report change above to preserve the full summary for unknown
types. Updating the package does not save UI-managed dashboard cards.

### Feedparser integration filters

Keep `match` and `exclude_match` empty on the shared source feeds for this setup.
Station selection, time windows, icons, and report formatting remain in the
templates. In particular, do not use an incident-type allowlist in either layer.
The shared `Indsatsleder`/`ISL` exclusion is already applied by the ODIN macros,
so it does not need to be repeated in the integration settings.

[Feedparser entry filters](https://github.com/custom-components/feedparser#configuration-reference)
search both title and summary, ignore case, and run before `show_topn`. They are
useful for a dedicated station feed: for example, `match: Aarhus` or
`match: Odense`, with `exclude_match` empty. Only use that approach when every
consumer of the feed should see the same station subset. A feed-level exclusion
also removes events from counts and rapid polling, and downstream templates
cannot recover discarded entries. It does not replace the 24/48-hour windows.

Keep the `title`, `summary`, and `published` fields in `inclusions`, with
`date_format: "%Y-%m-%d %H:%M:%S%z"`. Field inclusions are separate from entry
filters. The source feeds are currently UI-managed; the commented YAML examples
are references and should not be enabled as duplicate feeds.

## Validation

After editing this package:

```bash
python utils/ha-include-check.py --json
```

Then run a Home Assistant config check in the live runtime.

After editing `/config/custom_templates/odin.jinja`, reload custom templates from Developer Tools or call `homeassistant.reload_custom_templates`.

Summary sensors refresh on the next feed update or 15-minute refresh. Save the
card edits separately. These macro and card changes do not require a Core restart.
To roll back, restore the previous macro file and card content and reload custom
templates; this also restores the old keyword restriction.
