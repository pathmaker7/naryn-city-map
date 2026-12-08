"""Load the map in Chromium with every non-local request blocked and recorded."""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve.py"), str(port)])
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    yield f"http://127.0.0.1:{port}/"
    proc.terminate()


def test_map_renders_with_network_blocked(server):
    external, failed, errors = [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"])
        page = browser.new_page(viewport={"width": 1200, "height": 800})

        def gate(route):
            if urlparse(route.request.url).hostname == "127.0.0.1":
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        page.route("**/*", gate)
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.on("response", lambda r: r.status >= 400 and failed.append(f"{r.status} {r.url}"))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(server)
        page.wait_for_function("window.__map && window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)

        n = lambda layers: page.evaluate(
            "(l) => window.__map.queryRenderedFeatures({layers: l}).length", layers)
        assert n(["roads"]) > 0
        assert n(["buildings"]) > 0
        assert "OpenStreetMap contributors" in page.inner_text(".maplibregl-ctrl-attrib")
        assert "OSM data as of" in page.inner_text("#status")

        # Zoom in so street labels need the local glyphs.
        page.evaluate("window.__map.jumpTo({center: window.__map.getCenter(), zoom: 16})")
        page.wait_for_function("window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)
        page.wait_for_timeout(500)
        assert n(["road-labels"]) > 0, "street labels did not render (glyphs?)"

        # Search uses a name taken from the current data, not a hard-coded one.
        pois = json.loads((ROOT / "web/data/pois.geojson").read_text())["features"]
        name = next(f["properties"]["name"] for f in pois if f["properties"].get("name"))
        page.fill("#q", name)
        assert page.locator("#results li").first.inner_text().startswith(name)

        page.check("#t-field")
        page.evaluate("window.__map.jumpTo({zoom: 14})")
        page.wait_for_function("window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)
        assert n(["field-cells"]) > 0 and n(["field-rank"]) > 0
        page.uncheck("#t-field")
        page.check("#t-review")
        assert page.evaluate("window.__map.getLayoutProperty('review', 'visibility')") == "visible"
        page.screenshot(path=str(ROOT / "report/screenshot.png"))

        # Deep link from the benchmark lands on that spot.
        page.goto(server + "#18/41.4290/76.0026")
        page.wait_for_function("window.__map && window.__map.loaded()", timeout=60000)
        c = page.evaluate("[window.__map.getZoom(), window.__map.getCenter().lat, window.__map.getCenter().lng]")
        assert round(c[0]) == 18 and abs(c[1] - 41.4290) < 1e-3 and abs(c[2] - 76.0026) < 1e-3, c

        # Benchmark page: cards render, a verdict updates the score; their sites are never fetched.
        page.goto(server + "benchmark.html")
        page.wait_for_selector(".card")
        assert page.locator(".card").count() == 60
        page.locator("#street_name-1 button[data-provider='2gis']", has_text="same").click()
        assert "1/1 same" in page.inner_text("#score")
        page.evaluate("localStorage.clear()")
        browser.close()
    assert external == [], f"map tried to reach the network: {external}"
    assert failed == [], failed
    assert errors == [], errors
