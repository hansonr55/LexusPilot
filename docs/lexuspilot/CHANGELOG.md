# LexusPilot changelog

## 4.5 · December 31, 2026 · Public preview

[View the UI changes](https://github.com/hansonr55/openpilot/commit/e467e7762d95b275025623a1485b8756af66f6dd) · [Installation and recovery](../../README.md#install-on-a-3x)

### Engagement cues

- A continuous ice-blue frame is 5 pixels wide when disengaged and 7 when engaged.
- Engaged mode adds tapered blue accents and an underline. In Centered mode the accents surround the speed units.
- One status check drives the frame and accents. It requires a current, valid driving state to show engagement. Override retains a separate silver marker.

### Included in this first public preview

Five custom layouts, a stock display option, automatic brightness limits, revised speed and set-speed typography, a custom lead chevron, an ice-blue path, a revised driver-monitoring icon, a parked welcome sequence and a trip summary.

### Build and validation

| Reference | Value |
| --- | --- |
| Target | comma 3X, openpilot 1.0 |
| Stock base | `4cbaf87aa42dba546c8b9cc019bf1a6a6733d2e7` |
| V4.5 | `e467e7762d95b275025623a1485b8756af66f6dd` |
| Public update branch | [lexus](https://github.com/hansonr55/openpilot/tree/lexus) |
| Original device branch | [lexus-release-45](https://github.com/hansonr55/openpilot/tree/lexus-release-45) |

The two branches started at the same commit. Existing installations on the original branch keep their own update target. The public branch may advance in future releases.

An SSH migration on one 3X passed the post-reboot file and process checks. A fresh install, subsequent update cycles, and warning visibility across layouts and lighting conditions still need testing. The preview carries no claim of safety certification.
