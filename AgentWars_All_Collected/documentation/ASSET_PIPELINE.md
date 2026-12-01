# Asset Pipeline

The eight bot PNGs were extracted from a generated 4x2 sheet, cropped into separate files, resized to 512x512 canvases and processed with a bright-neutral background cleanup pass. Original sheet is in `assets/source/`.

Other props/effects in this bundle are procedural stand-ins from the first bundle. Replace these with individually generated artwork before shipping.

Run `python tools/generate_manifest.py` to rebuild metadata. `asset_processor.py` supports crop/resize and optional white-background removal.
