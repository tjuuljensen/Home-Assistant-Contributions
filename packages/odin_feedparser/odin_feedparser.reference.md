# ODIN Feedparser Package

## What This Package Does

`odin_feedparser.yaml` counts incidents for selected fire stations and lets you
poll a feed until a new matching report arrives or the polling window expires.
The example Markdown card in the YAML header reads the individual reports
directly from Feedparser.

## Main Dependencies

Install the Feedparser custom integration and the shared macros in
`/config/custom_templates/odin.jinja`. Configure two ODIN feeds in Feedparser.
The package uses these example source entity IDs:

- `sensor.odin_ostjyllands_brandvaesen_feed`
- `sensor.odin_beredskab_fyn_feed`

**Your Feedparser sensors can have different names and entity IDs.** Find each
ID in Developer Tools → States and check that its `entries` attribute contains
the expected reports. For each feed, update the following references:

- In the YAML, use the actual source ID in the summary triggers and macros,
  the polling script's defaults, selector and timer selection, the buttons,
  and the polling binary sensors' `feed_entity` attributes.
- In each dashboard card, set `odin_entity` to the source ID. If you follow
  different stations, update the station patterns in both the YAML and the card.

Match the complete source ID when editing. A change to a feed ID does not
require renaming the package's summary sensors or changing any `unique_id`.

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

The station pattern matches the RSS summary case-insensitively. Entries must
have a valid publication time within the selected window and pass the shared
exclusions below. An unfamiliar incident type such as `Springtæppe` still qualifies.

| Consumer | Lookback | What happens to a matching report |
| --- | --- | --- |
| Summary sensors | 24 hours | Each entry counts. The most recent one determines the event age and color. |
| Example Markdown card | 48 hours | Known types get their usual icon and first report. Unknown types get 🚨 and the full RSS summary, including the station even when `remove_station` is true. |
| Rapid polling | 48 hours by default | A new matching entry can stop polling even if its type is unknown. The script compares the publication time, title and summary with the entries present when polling began. |

The polling script accepts an optional `exclude_report_regex`. This extra filter
applies only to that polling run. A custom card can apply its own filters
independently. Neither changes the summary sensors.

### Shared exclusions

`odin_incident_regex()` checks the entire summary against the exclusions in
`odin_excluded_report_regex()`. Matching ignores case and skips any summary
containing a word that starts with `Indsatsleder` or the whole word `ISL`.
For example, `Indsatslederen` and `ISL-Eftersyn` are excluded. `Islev` still passes.

Excluded entries stay in Feedparser. They do not appear in the example card,
affect the count, age or color, or stop rapid polling. In a custom card, use
`odin_incident_regex()` to select entries before calling `odin_report()` to
format their text.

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
filters. Use the commented YAML examples as a settings reference.
Leave them commented out to avoid creating duplicate feeds.

## Validation

After editing the YAML, check the Home Assistant configuration before loading
the package. Compare the summary count with the last 24 hours of matching
`entries` on the source sensor. The example card can show older reports because
it looks back 48 hours.

After editing `/config/custom_templates/odin.jinja`, reload custom templates from Developer Tools or call `homeassistant.reload_custom_templates`.

Summary sensors refresh on the next feed update or 15-minute refresh. Save the
card edits separately. These macro and card changes do not require a Core restart.
To roll back, restore the previous macro file and card content and reload custom
templates; this also restores the old keyword restriction.
