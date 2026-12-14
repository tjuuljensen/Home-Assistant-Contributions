# ODIN Feedparser Package

The example feeds cover Østjyllands Brandvæsen (Aarhus) and Beredskab Fyn
(Odense). Select feeds and station filters for the areas you want to follow.
The YAML header includes a Markdown dashboard card example.

## Installation

1. Install the [Feedparser custom integration](https://github.com/custom-components/feedparser).
2. [Configure the source feeds](#source-feeds) in the Feedparser UI. Check
   the entity IDs and the `entries` attribute in Developer Tools → States.
3. Enable Home Assistant packages and copy
   [`odin_feedparser.yaml`](odin_feedparser.yaml) into `/config/packages/`.
4. Copy [`odin.jinja`](../../custom_templates/odin.jinja) into
   `/config/custom_templates/odin.jinja` and reload custom templates.
5. If your entity IDs or stations differ, update the summary templates,
   triggers, polling script defaults, buttons and dashboard card together.
6. Check the Home Assistant configuration and restart to load the package.

Packages can be enabled in `configuration.yaml` with:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Merge this into an existing `homeassistant:` block if you already have one.

## Source feeds

The package expects two existing RSS sensors. The `sensor:` block at the end
of the YAML is commented out. Use it as a settings reference and avoid
creating duplicate feeds.

| Fire service | Example RSS URL | Expected entity ID | Station in templates |
| --- | --- | --- | --- |
| Østjyllands Brandvæsen | `http://odin.dk/rss/RSS.aspx?beredskabsID=1212` | `sensor.odin_ostjyllands_brandvaesen_feed` | `Aarhus` |
| Beredskab Fyn | `http://odin.dk/rss/RSS.aspx?beredskabsID=1207` | `sensor.odin_beredskab_fyn_feed` | `Odense` |

For each feed, include `title`, `summary` and `published`. Set the date format
to `%Y-%m-%d %H:%M:%S%z`. The examples use local time and a 15-minute refresh
interval. Leave `match` and `exclude_match` empty so all consumers can filter
the same entries by station and time.

IDs come from the [Beredskabsstyrelsen RSS address list](https://www.brs.dk/da/nyheder/2016/nye-internetadresser-til-rss-feed-for-1-1-2-alarmer/).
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

Reload the updated macros and [edit existing Markdown cards](odin_feedparser.reference.md#updating-an-existing-markdown-card)
separately. The updated card shows unfamiliar incident types with 🚨 and the
full RSS summary. The macros exclude `Indsatsleder` and standalone `ISL` reports
from the card, 24-hour summaries and rapid polling. The example card and
rapid polling look back 48 hours.

## Files and configuration

| Origin in this repo | Destination in your config | Purpose | Example / configuration |
| --- | --- | --- | --- |
| [odin_feedparser.yaml](odin_feedparser.yaml) | `/config/packages/odin_feedparser.yaml` | Summary sensors, helpers and polling controls | Markdown dashboard example in the YAML header |
| [odin.jinja](../../custom_templates/odin.jinja) | `/config/custom_templates/odin.jinja` | Required incident parsing/display macros | Imported by the package; reload custom templates after installing |
| [Entity reference](odin_feedparser.reference.md) | Documentation only | Package entities and current behavior | Adapt its example entity IDs consistently when choosing other feeds |

## Validation

After a feed update, compare recent station entries with the
[summary sensors](odin_feedparser.reference.md#main-entities). If an incident
is missing, check its publication time, station text and
[feed filters](odin_feedparser.reference.md#feedparser-integration-filters).

After editing `/config/custom_templates/odin.jinja`, reload custom templates from Developer Tools or call `homeassistant.reload_custom_templates`.

## Attribution

The original dashboard example was based on code by
[Erik Maach Madsen](https://pastebin.com/KSgMNzUp).
