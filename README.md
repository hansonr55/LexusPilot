# LexusPilot 4.5

**Public preview for comma 3X** · Based on openpilot 1.0 · Independent community fork

LexusPilot puts current speed and cruise set speed together at the upper left, keeps the road view clear, and adds a short trip summary when you park. The **Ice** layout below uses a blue path and a gold lead-vehicle chevron.

[Install on a 3X](#install-on-a-3x) · [Return to stock](#return-to-stock) · [Changelog](docs/lexuspilot/CHANGELOG.md) · [V4.5 source](https://github.com/hansonr55/openpilot/tree/e467e7762d95b275025623a1485b8756af66f6dd)

![Engaged Ice layout with speed at upper left, illuminated Lexus wordmark, and a blue path](docs/lexuspilot/engaged.jpg)

*Engaged · V4.5 design mockup. The light strips and underline appear around the wordmark.*

## Reading the display

**The blue border is visible in both states.** When engaged, the frame thickens from 5 to 7 pixels and the light strips brighten. A silver bar at the top marks override. In the Centered layout, the accents frame the speed units instead of a wordmark.

![Disengaged Ice layout with the thinner blue frame and no illuminated underline](docs/lexuspilot/disengaged.jpg)

*Disengaged · V4.5 design mockup. Compare the top center of the two images. These are illustrations, not recordings of a drive.*

| While parked | What you can change or review |
| --- | --- |
| **Settings → Display** | Choose Ice, Graphite, Champagne, Original, Centered or Stock. |
| **Automatic brightness** | Set the day ceiling from 70–100% and the night floor from 30–65%. |
| **Home** | A brief welcome screen can appear on startup. After a trip, review distance, elapsed time, time engaged, average speed, assisted distance and disengagements. Tap to close. |

## Before you install

> [!WARNING]
> This independent preview changes how you see driving information. Stay attentive and ready to take over. If you cannot clearly identify system status, warnings or driver-monitoring prompts, do not use driver assistance. Never rely on the path color or decorative border alone.

- **Hardware** — comma 3X only. This build uses the `release-tizi` base. Do not install it on comma four. Confirm your vehicle and harness are compatible with the underlying [openpilot release](https://docs.comma.ai/cars/).
- **Scope** — [The V4.5 commit](https://github.com/hansonr55/openpilot/commit/e467e7762d95b275025623a1485b8756af66f6dd) changes ten UI files. It adds no vehicle support and makes no changes to steering, braking or acceleration control code.
- **Testing** — One 3X booted after an SSH migration. Its UI process, ten UI files, updater target and Wi-Fi profiles were verified after reboot. A fresh installation through the URL below and full on-road alert behavior remain unverified.
- **Updates** — The `lexus` branch follows this fork. New comma releases and safety fixes require the maintainer to integrate them. Choose official openpilot if you need direct upstream updates.

## Install on a 3X

This installs a complete openpilot fork. Back up any unsynced footage you want to keep. Settings, pairing and calibration may need to be restored. Keep the car parked with the ignition off, reliable power and Wi-Fi throughout setup.

1. Save the recovery address `openpilot.comma.ai` before removing your current software.
2. If openpilot is installed, open **Settings → Software → Uninstall openpilot** and follow the restart prompts. If already at setup, skip this step.
3. Choose **Custom Software** on the device. Enter this address exactly.

   ```text
   installer.comma.ai/hansonr55/lexus
   ```

4. Let setup finish. While parked, open **Settings → Display** and confirm the LexusPilot styles appear. Check the software branch is `lexus` and review any device alerts. Follow calibration instructions before using assistance.
5. If installation fails, the UI is missing, or you see unexpected warnings, stay parked and use the recovery steps below.

The [comma installation guide](https://docs.comma.ai/how-to/turn-the-speed-blue/#6-run-your-fork-on-your-comma-device) describes installing a fork. No personal SSH keys or maintainer scripts are needed for this setup path.

## Return to stock

**For the original appearance**, choose **Settings → Display → Stock** with the ignition off. This keeps the fork and its update source installed.

**For official software and updates**, uninstall the fork through **Settings → Software** while parked. At setup, select the official release or enter `openpilot.comma.ai`. Complete setup and check the installed software and calibration status. If the device cannot reach setup, consult [comma support](https://comma.ai/support) before attempting a reset.

---

LexusPilot is independent of Lexus, Toyota and comma.ai. Names and marks belong to their respective owners. See the [license](LICENSE), [original openpilot README and data disclosures](README-openpilot.md) and [upstream project](https://github.com/commaai/openpilot).
