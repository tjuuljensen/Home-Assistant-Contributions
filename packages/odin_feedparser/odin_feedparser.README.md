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
5. [Set the source IDs and station patterns](odin_feedparser.reference.md#main-dependencies)
   in the package and any dashboard cards to match your feeds.
6. Check the Home Assistant configuration and restart to load the package.

Packages can be enabled in `configuration.yaml` with:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Merge this into an existing `homeassistant:` block if you already have one.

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

Reload the updated macros and [edit existing Markdown cards](odin_feedparser.reference.md#updating-an-existing-markdown-card)
separately. Unfamiliar incident types count toward the 24-hour total and can
stop rapid polling. The example card shows them with 🚨 and the full RSS
summary, including the station. The card and rapid-poll buttons look back
48 hours. The [shared exclusions](odin_feedparser.reference.md#shared-exclusions)
for `Indsatsleder` and standalone `ISL` apply to all three uses and leave the
source feed unchanged.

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
