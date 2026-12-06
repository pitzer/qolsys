# Qolsys IQ Panel - `qolsys`

[![hacs](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
![build](https://github.com/pitzer/qolsys/actions/workflows/build.yaml/badge.svg)
![validation](https://github.com/pitzer/qolsys/actions/workflows/hacs-validation.yaml/badge.svg)

Qolsys IQ Panel (`qolsys`) is a custom [Home Assistant][hass] integration
for Qolsys IQ Panels ([2][qolsys-panel-2], [2+][qolsys-panel-2-plus] or
[4][qolsys-panel-4]). It talks directly to the panel over its local Control4
interface: **no MQTT broker and no AppDaemon are needed**.

For each partition of your panel you get an `alarm_control_panel` entity you
can arm, disarm or trigger, for each zone a `binary_sensor`, and a diagnostic
`sensor` with the last error raised. Everything is pushed in real time by the
panel (`local_push`).

> **Migrating from the AppDaemon version?** Remove the `qolsysgw` app from
> your AppDaemon `apps.yaml` and the retained MQTT discovery topics
> (`homeassistant/+/qolsys_panel/#`), then set up the integration as
> described below. Entities are recreated, so update your automations and
> dashboards if the entity ids change.

## Installation

### With HACS (recommended)

1. Install [HACS][hacs-install] if you have not already.
2. In HACS, open the three-dots menu, choose **Custom repositories**, add
   `https://github.com/pitzer/qolsys` with the category **Integration**.
3. Search for **Qolsys IQ Panel**, download it and restart Home Assistant.

### Manually

Copy the `custom_components/qolsys` directory of this repository to the
`custom_components` directory of your Home Assistant configuration, and
restart Home Assistant.

## Preparing your Qolsys IQ Panel

If you already have the Control4 token for your Qolsys IQ Panel, you can
skip that step. If you do not understand what that sentence is about, you
definitely need to go through that step.

The integration communicates with your Qolsys Panel using a protocol that
exists for communications with Control4 automation. That protocol is not
enabled on your Qolsys Panel by default, so we will need to enable it and
note the token that will be provided to us.

To enable the feature and get your secure token, you will need to:

1. <details><summary>Connect your Qolsys Panel to your WiFi network (if not already done)</summary>

   1. Swipe down from the top menu bar and select `Settings`.
   2. Touch `Advanced Settings` and use either the _installer_ code or
      the _dealer_ code (you might have access with the main user code, too).
   3. Touch `Wi-Fi`.
   4. Check the `Enable Wi-Fi` box if not already active.
   5. Available networks will appear in a list.
   6. Touch the desired network and use the keyboard to type the password (if required).

   <p></p>

   <p align="center">
     <img src="./docs/images/qolsys-connecting-to-wifi.png"
          alt="Qolsys documentation to connect to WiFi" width="738" />
   </p>

   </details>

1. <details><summary>Enable 3rd party connections</summary>

   1. Swipe down from the top menu bar and select `Settings`.
   2. Touch `Advanced Settings` and use the _dealer_ code (you **might** have
      access with the _installer_ code, too).
   3. Touch `Installation`.
   4. Touch `Devices`.
   5. Touch `Wi-Fi Devices`.
   6. Touch `3rd Party Connections`.
   7. Check the `Control4` box to enable 3rd Party Connections.
   8. The panel will reboot in order to apply the change.
   9. Come back to the same menu once the reboot is done.
   10. Touch `Reveal secure token` and note the token that the panel is
       providing you, you will need it to configure the integration.
   11. If you ever leak that token, come back to this menu and touch
       `Regenerate secure token` in order to make sure that nobody can
       get access to control your alarm system.

   <p></p>

   <p align="center">
     <img src="./docs/images/qolsys-3rd-party-connections.png"
          alt="Qolsys documentation for 3rd party connections" width="738">
   </p>

   </details>

## Configuration

Go to **Settings > Devices & services > Add integration**, search for
**Qolsys IQ Panel** and provide:

- **Panel host:** hostname or IP address of the panel (a static IP or DHCP
  reservation is recommended).
- **Control4 port:** defaults to `12345`.
- **Secure token:** the token revealed on the panel above.
- **Name:** the name of the device in Home Assistant.

The integration then creates the device with its entities. Partitions and
zones appear as soon as the panel reports them.

### Options

Use **Configure** on the integration to change:

| Option | Description |
| --- | --- |
| Panel user code | Code used to disarm (and to arm when secure arming is on). If empty, the code typed in Home Assistant is forwarded to the panel. |
| Code to ask in Home Assistant | Code that users must type in Home Assistant, if different from the panel user code. |
| Require a code to arm / disarm / trigger | Ask for a code in Home Assistant for these actions. Arm and trigger need a panel user code, except when the panel uses secure arming. Disarm always needs a code when no panel user code is set. |
| Alarm type for the trigger action | `TRIGGER` (police), `TRIGGER_FIRE`, `TRIGGER_POLICE` or `TRIGGER_AUXILIARY`. |
| Exit delay when arming away / home | Seconds; the panel default is used when empty. |
| Bypass open sensors when arming away / home | Bypass open zones when arming. |
| Default device class for unknown sensor types | Used for sensor types the integration does not know. |
| Enable sensors that never report updates | Sensors such as keypads, key fobs or sirens are disabled by default. |

### Services

`qolsys.trigger` triggers the alarm of a partition with a specific
`alarm_type` (`police`, `fire` or `auxiliary`) and an optional `code`.

## Development

```
pip install -r requirements_test.txt
flake8 custom_components tests
pytest
```

The Qolsys protocol implementation lives in
`custom_components/qolsys/qolsys/` and does not depend on Home Assistant.

## Other documentation

- [The known Qolsys Panel interactions](./docs/qolsys-panel-interactions.md)
- [Qolsys IQ Panel integration entities](./docs/qolsys-entities.md)

## Acknowledgements and thanks

The initial findings that made this project possible are discussed
[in the community forum of Home Assistant][hass-community-thread], where the
Control4 interface was initially mentioned, as well as a number of the events
and actions that could be used once the connection initiated with the Qolsys
Panel. The [`ad-qolsys`][ad-qolsys] project by [@roopesh][roopesh] was an
early inspiration.

[ad-qolsys]: https://github.com/roopesh/ad-qolsys
[hacs-install]: https://hacs.xyz/docs/use
[hass-community-thread]: https://community.home-assistant.io/t/qolsys-iq-panel-2-and-3rd-party-integration/231405
[hass]: https://www.home-assistant.io/
[qolsys-panel-2]: https://qolsys.com/iq-panel-2/
[qolsys-panel-2-plus]: https://qolsys.com/iq-panel-2-plus/
[qolsys-panel-4]: https://qolsys.com/iq-panel-4/
[roopesh]: https://github.com/roopesh
