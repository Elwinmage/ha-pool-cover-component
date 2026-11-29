# Brand artwork

Home Assistant reads the icon of a custom integration from the
[home-assistant/brands](https://github.com/home-assistant/brands) repository,
never from the integration's own repository. What lives here is the source to
submit there.

## Submitting

Copy `custom_integrations/pool_cover/` into a fork of home-assistant/brands,
keeping that exact path, and open a pull request. Once it is merged, remove the
`ignore: brands` line from `.github/workflows/hacs.yaml` — it is only there to
keep the HACS validation green until the icons exist upstream.

## Files

| file | size | required |
|---|---|---|
| `icon.png` | 256 × 256 | yes |
| `icon@2x.png` | 512 × 512 | yes |
| `logo.png` | 512 × 256 | no |
| `logo@2x.png` | 1024 × 512 | no |

## Regenerating

```bash
python3 tools/make_brand_icons.py brands/custom_integrations/pool_cover
```

The drawing is built from primitives — a pool seen from above, half open water
and half under the bubble cover, which is the distinction the integration
reports. Colours and proportions are constants at the top of the script, so a
different palette is a one line change. Nothing here is taken from a
third-party logo.
