# Getting closer to 2GIS and Yandex without breaking any rule

The benchmark score rises only when OpenStreetMap gets better. OSM only gets better
legally from what a person sees on the street (or from a source whose licence allows
it). Nothing from 2GIS or Yandex may be copied, traced or typed in:

- Yandex Maps terms 4.6: "любое копирование Данных, их воспроизведение, переработка,
  распространение ... без предварительного письменного разрешения правообладателя запрещается"
  https://yandex.ru/legal/maps_termsofuse/
- 2GIS licence 5.1.8: no scripts, programs or bots "для сбора, выгрузки ... каких-либо данных"
  https://law.2gis.ru/licensing-agreement
- OSM: "Do not use data from copyrighted maps or any other proprietary data!"
  https://wiki.openstreetmap.org/wiki/Copyright

Looking at them to SCORE our map (same / different / missing, a count) records no
data of theirs. Using what you saw there as the value of a fix does, so every fix
comes from the street.

## The loop

1. **Score.** Open `benchmark.html` (link at the bottom of the map panel). Work
   through the 60 cards; each opens the spot in 2GIS and Yandex in a new tab.
   Press same / different / missing, or type the count for area cards.
2. **Export tasks.** Press "Download survey tasks CSV". It lists only the cards
   that were different or missing, with what to check on the street.
3. **Walk.** Go to each spot (the "Phone map" link opens it in your phone's map app).
   Read the street sign, the house number plate, the shop sign.
4. **Fix OSM** with a free OpenStreetMap account (create it at
   https://www.openstreetmap.org/user/new) and one of these free phone apps:
   - **Every Door**: shops, cafes, offices, house numbers. Best for the area cards.
   - **StreetComplete**: answers small quests (house numbers, road surface, names).
   - For a street name, in a browser: openstreetmap.org, Edit (iD editor), click the road, set `name`.
   Write only what you saw. Add `name:ky` / `name:ru` only from a sign that shows it.
5. **Rebuild** the next day (Geofabrik publishes a new Kyrgyzstan file daily):
   ```sh
   scripts/all.sh
   ~/shared-pages/deploy.sh naryn-city-map "$PWD/web"
   ```
6. **Record the review** of fixed items in `reviews/completed.csv`
   (format in `reviews/completed.example.csv`, `fact` = street_name, place, address...);
   the audit then counts them as verified.
7. **Re-score** with a NEW sample later (change `SEED` in `scripts/benchmark.py`),
   since the old 60 items are the ones you just fixed and would flatter the score.

## Street photos: Mapillary (map from home after one walk or drive)

Mapillary is a free street photo service (owned by Meta). Film streets once with its
phone app, upload, then read street signs, house numbers and shop signs at home in
the OSM editor, where the "Fix" and "Add" links of this map open with the Mapillary
photo layer switched on (`photo_overlay=mapillary`, documented in iD's API.md).

Allowed, in Mapillary's own terms, section 13 (https://www.mapillary.com/terms):
"we permit you and others to use the Mapillary Services, and all Content included
therein, to develop, edit and contribute content to OpenStreetMap". The OSM wiki adds:
"The images on Mapillary can be used under Creative Commons Attribution-ShareAlike 4.0
International License (CC-BY-SA). There is special permission to derive data from the
photos for contributing to OpenStreetMap." (https://wiki.openstreetmap.org/wiki/Mapillary)

So the path is always: photo, then edit OpenStreetMap, then this map rebuilds from OSM.
Do not copy anything from the photos straight into this project's files.

This map only LINKS to Mapillary ("Street photos here"). It does not load Mapillary
photos itself: the Mapillary API needs an access token (a request without one answered
HTTP 500 on 2026-12-08), and the project uses no keys and no runtime calls to outside
services. For the same reason, how much of Naryn Mapillary already covers is not
verified here; open the link to see.

## Order of work for the highest score per hour

The benchmark scores (a) whether what our map shows matches (street, place, address
cards) and (b) how many places it shows next to them (area cards). So:

1. **Fix every card you scored different or missing** (survey tasks CSV). Each one
   raises the score directly.
2. **Places walk** (raises the area cards): sort `report/field_plan.csv` by
   `unnamed_places` and walk the top cells with **Every Door**, adding every shop,
   cafe, pharmacy and office sign you pass. Main streets first (Ленин көчөсү, the bazaar).
3. **Street names**: `report/field_roads.csv`, longest first. 68 of 283 unnamed
   segments carry a hint from OSM itself (a straight continuation of a named road,
   or the addr:street of buildings next to it). A hint tells you which sign to look
   for; enter the name only after you have read the sign.
4. **House numbers**: the map layer "Field plan" (#1 = most gaps) and
   `report/field_plan.csv` rank 300 m cells. 11,275 buildings of 50 m2 or more have
   no address in OSM, so this is the long tail: Every Door shows them on the walk.

Not reachable from a desk under any access: every step above needs someone on the
street. A legitimate shortcut for names and numbers is an official street and
address register from the Naryn city office (мэрия) released under an open licence
or with written permission for OSM use; ask for that, do not take it from a website.

## Where the gap is biggest (from the audit of 2026-12-07 data)

- House numbers: 296 objects with `addr:housenumber` vs 15,859 buildings.
  Every Door on a walk adds them fastest.
- Unnamed car roads: 283 of 549 segments have no `name`.
- Businesses: OSM has 1,169 places; the area cards measure how many 2GIS / Yandex show.
- Routing facts (oneway, maxspeed): almost none; StreetComplete asks for some.

Edits go to OSM under your account and are public (ODbL). Do not use any app or
script to bulk-upload; the OSM import guidelines apply to anything automated.
