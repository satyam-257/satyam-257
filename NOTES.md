# Setup notes

Profile art for [@satyam-257](https://github.com/satyam-257). Every card is a
hand-written SVG generated from live GitHub data, so the profile stays current
without any third-party badge services.

## One-time setup

1. Create a public repo named exactly `satyam-257` and push this directory to
   `main`. GitHub renders its `README.md` on your profile.
2. Optional but recommended: add a repo secret named `PROFILE_TOKEN` holding a
   classic personal access token with `read:user` scope. Without it the
   workflow still works (it scrapes the public contribution calendar), but with
   it private contributions are included, exactly like your profile graph.
3. Run the `Update profile art` workflow once from the Actions tab.

After that the workflow refreshes the data and re-renders every card daily at
05:23 UTC.

## Local regenerating

```bash
pip install requests numpy pillow scipy
python scripts/fetch_data.py      # data/*.json
python scripts/render_profile.py  # *.svg
```

## The ASCII portrait

`ascii-portrait.svg` needs a source photo and is only regenerated locally (the
workflow skips it):

```bash
python scripts/prep_portrait.py work/avatar.png work/source-prepped.png
python scripts/render_profile.py
```

`prep_portrait.py` keys out a flat backdrop, keeps the largest blob and writes a
grayscale cutout. If you switch to a photo with a busy background, use `rembg`
with the `u2net_human_seg` model instead and save the same grayscale PNG.

## Editing content

- Name, rotating roles, tagline: `scripts/render_profile.py`, constants at the
  top of the header section.
- The neofetch rows: `_info_rows()`.
- Globe destinations: `HOME` and `REGIONS`.
- Tech sphere categories: `TECH`.
- Project cards: `PROJECT_CARDS`.
- Data source and chip selection: `scripts/fetch_data.py`.
