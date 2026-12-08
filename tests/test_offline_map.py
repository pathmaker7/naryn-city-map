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
        assert "OpenStreetMap contributors" in page.inner_text(".maplibregl-ctrl-attrib")
        assert "OpenStreetMap data as of" in page.inner_text("#status")
        assert n(["water"]) > 0 and n(["land"]) > 0, "landcover and water did not render"
        drawn = page.evaluate("window.__map.queryRenderedFeatures({layers: ['water']}).map(f => f.properties)")
        assert all(p.get("water") or p.get("natural") == "water" or p.get("landuse") == "reservoir" for p in drawn), \
            "non-water polygons drawn as water"

        # Zoom in so street labels need the local glyphs.
        page.evaluate("window.__map.jumpTo({center: window.__map.getCenter(), zoom: 16})")
        page.wait_for_function("window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)
        page.wait_for_timeout(500)
        assert n(["road-labels"]) > 0, "street labels did not render (glyphs?)"
        assert n(["buildings"]) > 0

        # Search uses a name taken from the current data, not a hard-coded one; result opens a card.
        pois = json.loads((ROOT / "web/data/pois.geojson").read_text())["features"]
        name = next(f["properties"]["name"] for f in pois if f["properties"].get("name"))
        page.fill("#q", name)
        first = page.locator("#body .item").first
        assert first.locator("b").inner_text() == name
        first.click()
        assert page.locator(".card h2").inner_text() == name
        assert page.locator(".card a", has_text="Fix this in OpenStreetMap").count() == 1
        page.fill("#q", "")

        # Category button lists that group and filters the map to it.
        page.click(".chip[data-group='shops']")
        assert page.locator("#body .item").count() == sum(f["properties"]["group"] == "shops" for f in pois)
        assert page.evaluate("JSON.stringify(window.__map.getFilter('pois'))") == '["==",["get","group"],"shops"]'
        page.click(".chip[data-group='shops']")

        # Improve mode: steps, field plan, warnings, "add here" on an empty click.
        page.click("#tab-improve")
        assert page.locator(".steps li").count() == 7
        page.check("#t-field")
        page.evaluate("window.__map.jumpTo({zoom: 14})")
        page.wait_for_function("window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)
        assert n(["field-cells"]) > 0 and n(["field-rank"]) > 0
        page.uncheck("#t-field")
        page.check("#t-review")
        assert page.evaluate("window.__map.getLayoutProperty('review', 'visibility')") == "visible"
        page.mouse.click(1100, 760)
        assert page.locator(".card a", has_text="Add a missing place here").count() == 1
        assert "photo_overlay=mapillary" in page.locator(".card a", has_text="Add a missing place here").get_attribute("href")
        assert page.locator(".card a", has_text="Street photos here").get_attribute("href").startswith("https://www.mapillary.com/app/?lat=")
        page.click("#tab-map")
        assert page.evaluate("window.__map.getLayoutProperty('review', 'visibility')") == "none"
        page.screenshot(path=str(ROOT / "report/screenshot.png"))

        # Deep link from the benchmark lands on that spot, and labels still load there.
        # A fresh page: goto() with only a new #hash would not reload the document.
        page.close()
        page = browser.new_page(viewport={"width": 1200, "height": 800})
        page.route("**/*", gate)
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.on("response", lambda r: r.status >= 400 and failed.append(f"{r.status} {r.url}"))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        reqs = []
        page.on("request", lambda r: reqs.append(urlparse(r.url).path))
        page.goto(server + "#18/41.4290/76.0026")
        page.wait_for_function("window.__map && window.__map.loaded() && window.__map.areTilesLoaded()", timeout=60000)
        page.wait_for_timeout(500)
        c = page.evaluate("[window.__map.getZoom(), window.__map.getCenter().lat, window.__map.getCenter().lng]")
        assert round(c[0]) == 18 and abs(c[1] - 41.4290) < 1e-3 and abs(c[2] - 76.0026) < 1e-3, c
        # Rendered-feature counts do not show a failed font, so check the requests:
        # glyphs must load as .pbf files and the page itself must be fetched once only.
        assert any(r.endswith(".pbf") for r in reqs), reqs
        assert reqs.count("/") == 1, reqs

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
