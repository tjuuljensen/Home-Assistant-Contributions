# ODIN Feedparser Package

Count incidents at selected stations over the past 24 hours and temporarily
poll a feed more often while you wait for a new report. The examples cover
Østjyllands Brandvæsen (Aarhus) and Beredskab Fyn (Odense).

## Installation

[Enable packages](../../README.md#install-a-package) if needed. Install the
[Feedparser custom integration](https://github.com/custom-components/feedparser)
and [configure the source feeds](#source-feeds) in its UI.
In **Developer Tools → States**, note each feed’s entity ID and check its
`entries` attribute.
If you already use ODIN, read the [upgrade notes](#upgrading-an-existing-installation) first.

<a id="files-and-configuration"></a>

**Download both files.** The YAML creates summary sensors and polling controls.
It imports `odin.jinja` to count incidents even without a dashboard.

On GitHub, open each file and choose **Download raw file**. Create any missing folders.

| Download | Save as |
| --- | --- |
| [odin_feedparser.yaml](odin_feedparser.yaml) | `/config/packages/odin_feedparser.yaml` |
| [odin.jinja](../../custom_templates/odin.jinja) | `/config/custom_templates/odin.jinja` |

1. [Set the source IDs and station patterns](odin_feedparser.reference.md#main-dependencies)
   in the YAML. Keep the summary sensor IDs and `unique_id` values unchanged.
2. Reload custom templates in **Developer Tools → YAML**, check the
   configuration and restart Home Assistant.
3. After the next feed update, [check the summary sensors](#validation)
   against the entries for your stations over the past 24 hours.

The [optional dashboard](#optional-dashboard) shows individual reports.
The [entity reference](odin_feedparser.reference.md) explains the sensors
and polling controls.

## Source feeds

Feedparser creates the two RSS sensors used in this example. **You can keep
your own sensor names and entity IDs.** Use the IDs shown in Developer Tools →
States wherever the package or card reads a feed. Leave the commented
`sensor:` block at the end of the YAML as a settings reference.

| Fire service | Example RSS URL | Example source entity ID | Station in templates |
| --- | --- | --- | --- |
| Østjyllands Brandvæsen | `http://odin.dk/rss/RSS.aspx?beredskabsID=1212` | `sensor.odin_ostjyllands_brandvaesen_feed` | `Aarhus` |
| Beredskab Fyn | `http://odin.dk/rss/RSS.aspx?beredskabsID=1207` | `sensor.odin_beredskab_fyn_feed` | `Odense` |

For each feed, include `title`, `summary` and `published`. Set the date format
to `%Y-%m-%d %H:%M:%S%z`. The examples use local time and a 15-minute refresh
interval. Leave `match` and `exclude_match` empty so all consumers can filter
the same entries by station and time.

The numeric feed IDs in the URLs come from the [Beredskabsstyrelsen RSS address list](https://www.brs.dk/da/nyheder/2016/nye-internetadresser-til-rss-feed-for-1-1-2-alarmer/).
Station areas are documented by [Østjyllands Brandvæsen](https://www.ostbv.dk/brandstationer)
and [Beredskab Fyn](https://beredskabfyn.dk/beredskab). The filters match city
names within report text, potentially covering multiple stations.
Verify current feed IDs and exact station text with the
[ODIN feed selector](http://www.odin.dk/RSS/Getberedskab.aspx) before relying on
these examples.

## Upgrading an existing installation

If the previous package defined your RSS sensors, record their settings and
entity IDs before replacing the YAML. Configure each feed once in Feedparser
and check that the package references still match after the switch.

Replace [`odin.jinja`](../../custom_templates/odin.jinja) and reload custom
templates. Updating the package leaves your dashboard cards unchanged.

If you use the example card, note your settings for `header`, `station`,
`odin_entity`, `remove_station` and `hours_cutoff`. Replace the card using
the steps below and reapply your settings.

## Optional dashboard

The example Markdown card reads reports from Feedparser for the last **48 hours**.
Its time window is independent of the **24-hour** summary sensors.

1. Copy the [card example](odin_feedparser.yaml#L79-L140) into a **Manual**
   dashboard card. Remove the first `#` and the following space from each
   line, preserving indentation and any remaining `#` characters.
2. Set `odin_entity` to the source feed’s entity ID and `station` to your
   station pattern. Adjust `header` and `hours_cutoff` if needed, then save.

## Validation

After a feed update, compare recent station entries with the
[summary sensors](odin_feedparser.reference.md#main-entities). If an incident
is missing, check its publication time, station text and
[feed filters](odin_feedparser.reference.md#feedparser-integration-filters).

After editing `/config/custom_templates/odin.jinja`, reload custom templates from Developer Tools or call `homeassistant.reload_custom_templates`.

## Attribution

The original dashboard example was based on code by
[Erik Maach Madsen](https://pastebin.com/KSgMNzUp).
