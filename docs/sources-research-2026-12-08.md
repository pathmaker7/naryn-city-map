# Additional open data for Naryn City (bbox 75.85,41.38,76.10,41.47), beyond OSM

Queried 2026-12-08 (about 15:40 Bishkek time, 09:40 UTC). Tag meaning: [QUERIED] = I ran a request or read a real file listing this session and quote the result. [DOCS] = read from a documentation page this session. [UNVERIFIED] = from memory or not reachable, do not rely on it.

## Verdict table

| Source | Covers Naryn? | Licence | Usable for the project |
|---|---|---|---|
| OpenAerialMap | NO imagery (0 items) [QUERIED] | CC-BY 4.0 (catalogue) | No imagery to use |
| Copernicus GLO-30 DEM (via HOT STAC) | yes, 2 elevation tiles [QUERIED] | Copernicus licence | Elevation only, not aerial |
| Microsoft ML Building Footprints | YES, 12,204 footprints in bbox [QUERIED] | CDLA Permissive 2.0 in repo README; ODbL in Overture's page. Conflict, see section | Yes, geometry only |
| Google Open Buildings | NO, Kyrgyzstan not in country list [DOCS] | CC BY 4.0 or ODbL | No |
| Overture buildings | Indirect: repackages Microsoft/Google/OSM [DOCS]; Naryn not queried | ODbL | Redundant with Microsoft, adds ODbL share-alike |
| Overture addresses | No Kyrgyzstan source listed [DOCS] | per source | No |
| Overture places | Not queried | CDLA Permissive 2.0 (Meta, Microsoft) [DOCS] | Unverified for Naryn |
| data.gov.kg | No street or address dataset found [QUERIED] | mostly "not specified" or cc-by | No |
| Esri World Imagery | imagery exists; permission text differs from Bing | Esri Master Licence Agreement | Yes for tracing vector data, wording needs a legal read |
| Bing | imagery exists | OSM editor only | No for an independent project |
| Mapbox Satellite | not checked | not verified | No (unverified) |
| Sentinel-2 | yes, free | free and open | Too coarse (10 m) for buildings |
| Maxar Open Data | NO event near Naryn [QUERIED] | CC-BY-NC-4.0 | No |
| HDX Kyrgyzstan | OSM derivatives for roads and settlements [QUERIED] | ODbL | No new information |

---

## 1. OpenAerialMap (aerial imagery)

- Publisher: HOT / OpenAerialMap community. Catalogue licence stated by the API: CC-BY 4.0. Individual images may carry their own licence field.
- Coverage verified: [QUERIED] none for Naryn.
- Classic API, query and response (2026-12-08):
  - `https://api.openaerialmap.org/meta?bbox=75.85,41.38,76.10,41.47&limit=100`
  - `{"meta":{"provided_by":"OpenAerialMap","license":"CC-BY 4.0","website":"http://beta.openaerialmap.org","page":1,"limit":100,"found":0},"results":[]}`
  - A wider control bbox `75,40.5,77,42` also returned `"found":0`. The API itself works: `https://api.openaerialmap.org/meta?limit=1` returned `"found":21492` items worldwide.
- STAC (HOT's endpoint `https://api.imagery.hotosm.org/stac`):
  - Collections listed: `cop-dem-glo-30, maxar-opendata, noaa-emergency-response, openaerialmap, planet-opendata, vantor-opendata`.
  - POST `/stac/search` with `{"collections":["openaerialmap"],"bbox":[75.85,41.38,76.10,41.47]}` returned 0 features. Same 0 for `maxar-opendata`, `vantor-opendata`, `planet-opendata`, `noaa-emergency-response`.
  - Search with no collection filter returned 2 features, both `cop-dem-glo-30`: `Copernicus_DSM_COG_10_N41_00_E076_00_DEM` (bbox 75.9998,41.0001,76.9998,42.0001) and its western neighbour. These are elevation tiles, NOT aerial photographs. Reported separately: aerial image items = 0, elevation tiles = 2.
- Verdict: no usable aerial imagery. Not usable.

### 1b. Copernicus GLO-30 DEM (elevation, separate)
- 30 m digital surface model, COG on S3 (`https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/Copernicus_DSM_COG_10_N41_00_E076_00_DEM/...tif`). Licence link in STAC: `https://spacedata.copernicus.eu/documents/20126/0/CSCDA_ESA_Mission-specific+Annex.pdf` (terms not read in full, [UNVERIFIED] for exact attribution wording). Useful for terrain and hillshade only, not for buildings or streets.

---

## 2. Microsoft Global ML Building Footprints

- Publisher: Microsoft. Repo `github.com/microsoft/GlobalMLBuildingFootprints`.
- Index file downloaded: `https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv`, 7,171,802 bytes, 30,345 lines, header `Location,QuadKey,Url,Size,UploadDate`. Release folder `2026-02-03`, upload date 2026-02-23 for the Kyrgyzstan rows.
- Quadkey: lon 75.99, lat 41.43 at zoom 9 is tile x=364, y=191, quadkey `121323322` (computed with the standard Bing tile system).
- Row exists [QUERIED]:
  `Kyrgyzstan,121323322,https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/global-buildings.geojsonl/RegionName=Kyrgyzstan/quadkey=121323322/part-00197-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz,1.8MB,2026-02-23`
- I downloaded that one file (1,938,728 bytes) and parsed it. 23,682 polygons in the tile. 12,204 have their first vertex inside the Naryn bbox (a first vertex test, so a few edge buildings may differ by one or two). Extent of the tile: lon 75.936 to 76.636, lat 40.983 to 41.509. Sample record, exactly as stored: `{"type": "Feature", "properties": { "height": -1.0, "confidence": -1.0},"geometry": {"type": "Polygon","coordinates": [[[75.93749633245893, 41.42610882613503], ...`
- Attributes verified: geometry only. `height` and `confidence` are both -1.0 on every sampled record, meaning absent. No names, no addresses, no building type.
- Licence, conflicting sources, both read this session:
  - Repo README [DOCS]: "This data is licensed by Microsoft under the [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/)."
  - Overture attribution page [DOCS], `https://docs.overturemaps.org/attribution/`: "Global ML Building Footprints. Licensed by Microsoft under the Open Database License."
  - The ODbL statement is the older one (earlier Microsoft releases were ODbL). The current repo README says CDLA Permissive 2.0, which has no share-alike. Re-read the README for the release folder you download before shipping. Attribution to give in either case: "Microsoft Global ML Building Footprints".
- Known gaps: ML-derived from imagery, quality varies between rural and urban and mountains; README warns "Inspect quality locally". No ground check was done for Naryn here, so positional and omission quality is [UNVERIFIED].
- Usable: YES for building outlines in an independent project, geometry only. Names and addresses must come from elsewhere.

---

## 3. Google Open Buildings (v3)

- Publisher: Google Research. `https://sites.research.google/gr/open-buildings/`
- Coverage [DOCS, read this session]: "The dataset contains 1.8 billion building detections, across an inference area of 58M km 2 covering Africa, South Asia, South-East Asia, Latin America and the Caribbean. The current dataset is in its 3rd version." The FAQ country list ("What countries are currently geographically covered by the Open Buildings V3 data set?") runs from ARG to ZWE and contains NO `KGZ`. Neighbours also absent from the list as printed. I did not run a tile query; the country list is the evidence.
- Licence: "The data is shared under the Creative Commons Attribution (CC BY-4.0) license and the Open Data Commons Open Database License (ODbL) v1.0 license ... you can pick which of the two licenses you prefer".
- Attributes: footprint, confidence, Plus Code only: "There is no information about the type of building, its street address, or any details other than its geometry."
- Caveat: Overture's buildings theme lists "Google Open Buildings. Available under CC BY 4.0." but with no Kyrgyzstan coverage in Google's list, no Google contribution is expected near Naryn [inference, not queried].
- Usable: NO, no coverage.

---

## 4. Overture Maps

- Publisher: Overture Maps Foundation. Page read: `https://docs.overturemaps.org/attribution/` (last updated May 15, 2026, v2.0.0).
- Licence per theme [DOCS]:
  - Addresses: "The addresses data comes from a variety of sources. All carry permissive open licenses. Some have special terms or require attribution."
  - Base: ODbL ("Open Database License", attribution "© OpenStreetMap contributors, Overture Maps Foundation").
  - Buildings: ODbL. Sources listed: OpenStreetMap contributors (ODbL), Esri Community Maps contributors (CC BY 4.0), Global ML Building Footprints ("Licensed by Microsoft under the Open Database License"), Google Open Buildings (CC BY 4.0), USGS 3DEP, Qian Shi et al. East Asian buildings (Zenodo 8174931, CC BY 4.0), plus a few national sources.
  - Divisions: ODbL.
  - Places: CDLA Permissive 2.0 for Meta and Microsoft sources.
  - Transportation: ODbL (OSM) plus TomTom.
- Addresses and Kyrgyzstan: I searched the whole attribution page text for "kyrg": 0 matches. The addresses sources listed are national registers of countries such as Australia, Austria, Belgium, Brazil, Canada, Chile, Colombia, Croatia, Czechia, Estonia, Finland, France, Germany, Italy, Japan, Latvia, Lithuania, Luxembourg and others. Kyrgyzstan is not a listed source, so the addresses theme very likely has no Kyrgyz data. Not confirmed by a data query (that would need a parquet read, which I did not run).
- Attributes: buildings geometry (plus height or class where a source has it); places names and categories where Meta or Microsoft have them.
- Usable: Buildings, redundant (it is the same Microsoft footprints, with ODbL share-alike strings attached). Addresses, NO. Places, unknown for Naryn, would need a query of the release parquet (`overturemaps download` or DuckDB over the S3 release) filtered to the bbox. [Not done.]

---

## 5. Kyrgyz government open data

- Portal: `https://data.gov.kg` (CKAN, 200 OK). 1,425 datasets from `package_list`. Licence vocabulary includes `cc-by`, `odc-odbl`, `cc-zero`, `notspecified`.
- Queries run against `https://data.gov.kg/api/3/action/package_search?q=<term>&rows=30` on 2026-12-08:
  - `address`: 0. `street`: 0. `улиц` (street): 0. `кадастр` (cadastre): 0. `карта` (map): 0. `здани` (building): 0. `OSM`: 0. `geo`: 0.
  - `адрес` (address): 11 hits, all unrelated registers, for example "Реестр частных нотариусов", "Адреса центров по оказанию бесплатной юридической помощи" (licence notspecified, XLSX), IP rights registers (cc-by).
  - `Нарын`: 22 hits, all election results (deputies of local councils) except "Анкета по профилям компаний г. Нарын" (company profile survey, CSV, notspecified).
- Other hosts tried and not resolving: `data.egov.kg`, `opendata.gov.kg`, `www.gosreg.kg`, `map.gosreg.kg`, `dpt.kg` (DNS failure from this network, which may be a network or VPN matter, not proof they do not exist).
- Verdict: no street name, address or cadastre dataset for Naryn found on the national portal. No open licence terms to quote for such a dataset because none exists there. The state cadastre (Gosregister) geoportal was not reachable, so its terms are [UNVERIFIED]; it is generally a paid or restricted service, not an open download. Usable: NO.

---

## 6. Imagery that may be traced

Key distinction for this project: some permissions cover only contributing to OSM through OSM editors, others cover tracing for vector data in general.

### Esri World Imagery
- Permission text [DOCS], quoted on the OSM wiki page `https://wiki.openstreetmap.org/wiki/Esri` ("Legal permissions"): "Esri and its imagery contributors grant Users the non-exclusive right to use the World Imagery map to trace features and validate edits in the creation of vector data. Users that create vector data from the World Imagery map may want to publicly share that vector data through a GIS data clearinghouse of its own or through another open data site." OSM is given as one option, not the only one.
- Esri's own item `https://www.arcgis.com/sharing/rest/content/items/10df2279f9684e4a9f6a7f08febac2a9` [QUERIED]: licence "This work is licensed under the Esri Master License Agreement", with a "Data Collection and Editing" paragraph: "This layer may be used in various ArcGIS apps to support data collection and editing, with the results used internally or shared with others, as described for these use cases." The use cases item `8e90a00a0a6845a49262e0b756f57a10` is titled "Esri World Imagery Uses Permitted"; its body is a link to the PDF and I did not read the PDF. Note "in various ArcGIS apps": the permission is framed around ArcGIS apps, so tracing in a non-Esri tool for an independent project is a grey area. Needs a legal read of the Master Licence Agreement before relying on it.
- Credits [QUERIED]: "Esri, Vantor, Earthstar Geographics, and the GIS User Community".
- Native resolution in Naryn: [UNVERIFIED]. Esri's World Imagery metadata map would show it; I did not query it. Not 10 m coarse, but resolution and capture date near Naryn must be checked in Esri's "World Imagery Metadata" layer.
- Usable: tracing building outlines to produce your own vector data is permitted by the quoted text; copying or republishing the imagery itself is not.

### Bing Maps aerial imagery
- Permission [DOCS], `https://wiki.openstreetmap.org/wiki/Bing_Maps`: "the only legal use of Bing maps is to use the aerial imagery layer as background to do your own OSM drawing (also known as "tracing")". Microsoft's terms (section 2): "The rights that you have under this agreement are limited solely to aerial imagery use in a non-commercial online editor application of OpenStreetMap maps". Microsoft's terms link: `https://www.microsoft.com/en-us/maps/product/imagery-service-editor-app-apis-terms`.
- This is OSM editors only. Not usable for an independent derived dataset.

### Mapbox Satellite
- I could not retrieve a permission text this session (the pages I fetched held only the OSM-data statement "Mapbox Streets contains data from OpenStreetMap"). Commonly understood as tracing allowed only to improve OSM; [UNVERIFIED]. Treat as not permitted for an independent project. Requires an access token anyway, which this task forbids.

### Sentinel-2
- Free and open under the Copernicus regime. I fetched `https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice` (HTTP 200) but did not extract the quote; wording [UNVERIFIED] here. Native resolution: 10 m for the visible and near infrared bands (from my knowledge, not re-read). 10 m is too coarse to outline individual buildings, which are typically 5 to 15 m across. Suitable only for land cover or settlement extent.
- Usable for buildings: NO.

### Maxar Open Data
- STAC collection licence [QUERIED] `https://api.imagery.hotosm.org/stac/collections/maxar-opendata`: `CC-BY-NC-4.0`. The S3 catalogue `https://maxar-opendata.s3.amazonaws.com/events/catalog.json` lists 55 event collections; none has a name containing kyrg, asia, naryn, bishkek or kazakh. STAC search over the Naryn bbox returned 0 features. The NC clause also bars commercial reuse.
- Usable: NO, no coverage, and non-commercial only.

---

## 7. HDX (Humanitarian Data Exchange) for Kyrgyzstan

- Query: `https://data.humdata.org/api/3/action/package_search?q=kyrgyzstan&rows=60`, 139 datasets [QUERIED].
- Roads and settlements:
  - `hotosm_kgz_roads`, `hotosm_kgz_buildings`, `hotosm_kgz_populated_places`, `hotosm_kgz_waterways`, etc.: licence `hdx-odc-odbl`. For `hotosm_kgz_roads`, `dataset_source` is "OpenStreetMap contributors", last modified 2026-12-03, notes: "Road network across the area tagged `highway=*` ... Coverage reflects where volunteer mappers have been active." Straight OSM exports, no new information.
  - `kyrgyzstan-road-surface-data` (HeiGIT, 2024-11-19): paved or unpaved classification derived from OSM roads with deep learning. OSM derivative.
  - `kontur-boundaries-kyrgyzstan` (ODbL), `kontur-population-kyrgyzstan` (CC BY): admin boundaries and 400 m population hexagons, not streets.
  - `cod-ab-kgz` (CC BY IGO, source Ministry of Emergency Situations): official subnational boundaries, not streets.
  - `geoboundaries-admin-boundaries-for-kyrgyzstan` (ODbL), `whosonfirst-data-admin-kgz` (CC BY): boundaries and settlement points.
- Verdict: roads and buildings on HDX are OSM derivatives under ODbL. The only non-OSM items are official boundaries (OCHA COD) and population grids. Usable for boundaries and population context only.

---

## Bottom line for the project

1. Extra building geometry: only the Microsoft ML footprints cover Naryn (12,204 polygons in the bbox, geometry only). Check the licence statement of the exact release (CDLA Permissive 2.0 in the README versus ODbL on the Overture page).
2. No additional aerial imagery: OpenAerialMap, Maxar, Planet and NOAA collections return 0 items for the bbox.
3. No openly licensed street name or address dataset from Kyrgyz government sources or Overture. Street names and house numbers must come from OSM or field work.
4. For tracing: Esri World Imagery has the broadest permission text found (tracing for vector data), Bing is OSM editors only, Mapbox unverified, Sentinel-2 too coarse.
5. HDX adds only OSM copies, official boundaries and population grids.

## Not verified, list of gaps
- Overture parquet contents for the Naryn bbox (addresses, places, buildings) were not queried.
- Esri World Imagery capture date and resolution near Naryn, and the full Master Licence Agreement text.
- Mapbox satellite tracing terms. Sentinel legal notice quote.
- Whether the Microsoft footprints align with real buildings in Naryn (no ground or imagery comparison done).
- Gosregister and cadastre geoportal terms (host not reachable from this network).

## Follow-up by the lead engineer, 2026-12-08

- Microsoft licence conflict resolved from the publisher itself: the repo README ("This data is licensed by Microsoft under the CDLA Permissive 2.0") and the repo LICENSE file ("Data in this repository has been licensed by Microsoft under CLDA Permissive 2.0", spelling as in the file), repo main at commit 82577ce04b0e30668a4eecef124c38ba08b86c13 (2026-11-18). The ODbL line on the Overture page describes Overture's repackaging. This project uses the Microsoft file directly under CDLA Permissive 2.0, as a separate candidate layer only.
- Esri World Imagery: not used. Its permission is framed around ArcGIS apps and needs a legal read, and it is a hosted tile service, which this project may not call at runtime.
