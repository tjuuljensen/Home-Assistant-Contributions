# Flic timing tester

Find a comfortable double tap, see why two presses were counted separately,
or try a hold without changing your everyday automation. The tester reads
presses and releases from one physical Flic button. You can use it with
either [Flic Hub Studio bridge](https://github.com/tjuuljensen/flic-hub-home-assistant).

The [Flic button blueprint](#apply-your-timings) needs this package for
**Custom timing**. **Native Flic** works without it. To measure taps without
the blueprint, install the package and [add the tester card](#install-the-tester).

## Installation

Pair your button with the hub and run **one** bridge for it.
In **Developer Tools → States**, check that `binary_sensor.flic_<address>`
turns on while pressed and off on release. The matching
`binary_sensor.flic_<address>_connectivity` must be on.

[Enable packages](../../README.md#install-a-package) if needed. **Download one package file.**
You can also [open the raw package directly](https://raw.githubusercontent.com/tjuuljensen/Home-Assistant-Contributions/main/packages/flic_timing/flic_timing.yaml).

On GitHub, open the file and choose **Download raw file**.

| Download | Save as |
| --- | --- |
| [flic_timing.yaml](flic_timing.yaml) | `/config/packages/flic_timing.yaml` |

Check the configuration and restart Home Assistant. Confirm that
`script.flic_timing_measure` exists in **Developer Tools → Actions**.

## Install the tester

After [installing the package](#installation), copy the complete
[card YAML](flic-timing-card.yaml) ([raw file](https://raw.githubusercontent.com/tjuuljensen/Home-Assistant-Contributions/main/packages/flic_timing/flic-timing-card.yaml)) into a **Manual** dashboard card and save.
Keep this file out of `/config/packages/`. It uses built-in cards.
Select a button and [try a double tap](#try-a-double-tap) in **Feedback only** mode.

The button list refreshes every 15 seconds. If it stays empty, check that
the bridge has republished its sensors and that their IDs have no extra
suffix such as `_2`.

## Try a double tap

1. Select the button. The address alongside the name distinguishes buttons
   with the same name. Start with **Goal → Any gesture** and **On match →
   Feedback only**.
2. Enable **Pause automations for this button** if you use the Flic button
   gestures blueprint. Other listeners can still run. Check them before
   pressing a button that controls anything important.
3. Set **Max gap** to **500 ms** and **Hold from** to **800 ms**. Tap twice
   at your usual speed. Wait for one full gap after release.
4. Set **Goal** to **2** to check for exactly two taps and repeat the test.
   A green result confirms the goal. Red tells you what Home Assistant
   received instead. Changing a setting clears the current result.

The screenshots use the Home Assistant frontend with sample button and timing
data. Both examples below use a 500 ms gap.

| Two taps recognized | Two taps split into separate attempts |
| --- | --- |
| ![Green result for two taps with a 112 ms gap and 388 ms to spare](images/double-tap.png) | ![Red result for one tap after a prior gap of 525 ms exceeded the 500 ms limit](images/split-taps.png) |

## Tune the two sliders

**Max gap** measures the time from one release to the next press. On the
left, Home Assistant measured 112 ms. That leaves 388 ms before the 500 ms
limit. On the right, the next press arrived after 525 ms, so the tester
started another attempt. Try **550 ms** and repeat. If separate taps start
merging, reduce the gap again. A longer gap also delays the final result.

**Hold from** measures a single press from down to release. At 800 ms, a
press lasting 800 ms or longer counts as a hold. Raise the threshold if
long taps become holds, or lower it if deliberate holds count as taps.

**Any gesture** accepts one to five taps or one hold. Mixed taps and holds,
multiple holds or more than five taps fail. A missing release times out
after 15 seconds.

## Compare Hub and HA timings

Use REST 1.3.0 or MQTT 2.0.0-mqtt.2 or newer for the comparison table.
Older bridges can still provide HA-only feedback.

| Column | What it measures |
| --- | --- |
| Hub | Milliseconds between button events on the hub |
| HA | Milliseconds between the corresponding sensor changes in Home Assistant |
| HA − Hub | The difference between the two intervals. A positive value means HA measured a longer interval. |

In the green example, **Press 2** lasted 225 ms on the hub and 240 ms
in HA. The difference is +15 ms. **HA decides the match.** The comparison
helps diagnose timing differences. It cannot measure one-way network latency.

A dash means consecutive hub timestamps could not be paired. **Prior gap**
shows the pause before the current attempt when it exceeded **Max gap**
but was no longer than five seconds. If the table is missing, check for
`bridge_transport`, `timestamp_edge`, `timestamp_ms` and
`previous_timestamp_ms` on the main button sensor after pressing it.

## Try an action

Choose a specific goal before testing a real action. With **Any gesture**,
every valid gesture runs the selected action. Choose **On match**, then
select a **Target** by entity ID.

| On match | What happens when the goal is met |
| --- | --- |
| Feedback only | Shows the result and clears the test target. |
| Light | Toggles the light. The next match reverses it. |
| Script | Starts the script without parameters. |
| Automation | Runs an enabled automation if its conditions pass. Its usual trigger is skipped, so it must work without trigger data. |

<img src="images/light-action.png" width="370" alt="The tester is set to toggle light.desk_lamp only after two taps.">

Green confirms the gesture. Check the target or its trace to confirm the
action ran. Test actions can have real effects even while the normal
blueprint actions are paused.

## Finish testing

The tester is shared across dashboards. Pause applies to the selected
button's Flic blueprint automations in both modes. It leaves enabled states
alone and does not stop actions already running. Changing buttons transfers
the pause. Closing the dashboard leaves the test active.

Wait for the result and the hub's click event, note your settings and choose
**Finish testing**. Selecting **Disabled** does the same thing. Both release
the pause and reset the test action. While paused, the tester checks once
a minute for 15 minutes of inactivity and ends an idle session. Restarting
Home Assistant also ends testing.

## Apply your timings

[![Import Flic button gestures into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https://github.com/tjuuljensen/Home-Assistant-Contributions/blob/main/blueprints/flic_button/flic_button.yaml)
[View the blueprint](https://github.com/tjuuljensen/Home-Assistant-Contributions/blob/main/blueprints/flic_button/flic_button.yaml)

1. Open or create one **Flic button gestures** automation for the main
   button sensor. Under **Gesture recognition**, choose **Custom timing**.
2. Expand **Custom timing settings**. Copy **Max gap** into **Maximum gap
   from release to next press** and **Hold from** into **Minimum hold duration**.
3. Add actions to the gestures you want, save and disable any handlers
   you replaced. Try the button again with the tester disabled.

The tester never changes your automation or hub settings. **Native Flic**
uses the hub's single tap, double tap and hold events and ignores both
sliders. The tester still measures raw presses in this mode.
