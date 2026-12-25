# Outpost for Home Assistant

Shows the weather from [Outpost](https://github.com/maxtrax04/outpost), a self-hosted weather dashboard, in Home Assistant: a weather entity with daily and hourly forecasts, sensors, and official alerts. No YAML needed.

Home Assistant reads what Outpost already fetched, from your own server, once a minute. It sends nothing to the weather services.

You need Home Assistant 2026.11 or later and Outpost 0.6.0 or later (2026.12 or later is best).

## Install

With [HACS](https://hacs.xyz):

1. In HACS, open the menu (⋮), choose **Custom repositories**, add `https://github.com/maxtrax04/outpost-homeassistant` with the type **Integration**, then download **Outpost**.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration**, choose **Outpost**, and enter the address you open the dashboard at, such as `http://outpost.local:8088`.

Without HACS, copy `custom_components/outpost` into the `custom_components` folder of your Home Assistant configuration, then do steps 2 and 3.

**Using the Outpost add-on?** Give it a port on its **Network** settings first, then use Home Assistant's own address with that port, such as `http://homeassistant.local:8088`.

If Outpost moves to another address, choose **Reconfigure** in the integration's menu. Entities and their history are kept.

## What you get

| Entity | Notes |
|---|---|
| Weather | Current conditions, with daily and hourly forecasts |
| Temperature, feels like, dew point, humidity, pressure, visibility, UV index | |
| Wind speed, gust, and direction | "Unknown" when the source reports none, such as the direction when it is calm |
| Air quality | The index, with its scale (US or European), category, and pollen as attributes. Added when Outpost has air quality |
| PM2.5, PM10, ozone, nitrogen dioxide, sulphur dioxide, carbon monoxide | Off until you enable them |
| Alerts | How many there are, with each one's title, severity, times, and text in the `alerts` attribute |
| Severe alert | On while there is a severe or extreme alert |
| Data problem | On while Outpost can't update and shows its last good data |
| Last update | When Outpost fetched the readings. Off until you enable it |

Home Assistant converts to your own units.

"Alerts" and "Severe alert" are **unknown**, not 0 or off, when Outpost has no official alerts source for your location. Don't rely on them as your only warning of dangerous weather.

### Example: a notification for a severe alert

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.outpost_severe_alert
    from: "off"
    to: "on"
actions:
  - action: notify.notify
    data:
      title: "{{ state_attr('sensor.outpost_alerts', 'alerts')[0].title }}"
      message: "{{ state_attr('sensor.outpost_alerts', 'alerts')[0].description[:200] }}"
```

## Moving from the YAML sensors

If you set up the REST sensors and template weather entity from Outpost's guide, remove them from `configuration.yaml` before adding this integration, so names such as `weather.outpost` are free. Entity names are close but not all the same, so check your automations and dashboards.

## Problems

Download the diagnostics from the integration's menu and attach them to an [issue](https://github.com/maxtrax04/outpost-homeassistant/issues). They leave out your Outpost address, location, and alerts.

## License

[MIT](LICENSE)
