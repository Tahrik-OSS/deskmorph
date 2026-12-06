## What does this change?

<!-- Describe the change and link the issue it fixes, for example "Fixes #12". -->

## How was it tested?

<!-- Which looks did you apply? Which distribution and GNOME version? Add screenshots for visual changes. -->

## Checklist

- [ ] `python3 -m unittest discover -s tests` passes
- [ ] `ruff check .` passes
- [ ] Layout changes were made in `tools/gen_layouts.py` and the `.ini` files regenerated
- [ ] New downloads are pinned in `data/manifest.json` with SHA-256 and credited in `README.md`
- [ ] `deskmorph restore` brings the desktop back exactly as before
