"""One-off: build data/places.sqlite from the GeoNames files in data/geonames/.

    .\\.venv\\Scripts\\python.exe -m app.build_places
"""
from .places import build

if __name__ == "__main__":
    stats = build()
    print(f"places.sqlite: {stats['places']} places, {stats['keys']} search keys, "
          f"{stats['skipped']} rows skipped, {stats['bytes'] / 1e6:.1f} MB, {stats['seconds']} s -> {stats['path']}")
