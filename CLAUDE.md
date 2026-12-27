# Marlee 4 Kids: site and 3D neighbourhood model

Static site served by GitHub Pages at ourmarlee.ca from `main`. **Pushing `main` publishes it.** No build step: `index.html` loads ES modules from `model/`. Run locally with `python3 -m http.server 8000` (a `file://` page cannot load the model).

## Owner's preferences
- Accuracy first; say plainly what is guessed. The "How the model was made" section on the page must stay true when the model changes.
- Rich, crafted, slightly painterly look. Tell the story **gently** and keep it **direct**: open on the first-person ride with a today / as designed switch, then Marlee today, then what the City designed (before/after), then winter (before/after too), then the route. After the opening it is one fixed isometric angle, long lens, tied to scroll. No camera flights: where the view changes place it dissolves (`dissolve()`). Leave out anything that does not argue for the project (the subway cutaway was cut from the story for that; it is still in Explore).
- Page look: frosted glass, never solid white cards. One short caption at a time in a fixed spot, the today / as designed switch always right below it, facts pinned to the street (`pins` in `app.js`) instead of bullet lists, Join and Explore in the top bar. On phones captions stay under about 40% of the screen. Type is Bricolage Grotesque; the handwriting font is only for 'We ❤ Safe Streets'. No 13,000-vehicles paragraph.
- Never put house numbers, people's names, plates or e-mails of private people in the model. Street and business names are fine.
- Do not push, publish or contact anyone without being asked. Check every claim on the page against a City source: an early draft wrongly said no hydro poles would move (the City drawing says "explore relocation options").

## Frame
Metres. x = map east, z = map south, y = elevation - 165. Origin MTM10 (EPSG:2952) 309871.44, 4840178.57, rotated 14.199 degrees so streets run square. Area is 1176 x 1224 m (HX 588, HZ 612). Marlee is near x -285, Eglinton near z 320, Roselawn z -154, Allen x 0, Cedarvale station (13, 250).

## Code (`model/js`)
- `core.js` state `S`, shared uniforms `U`, `mat()` (Lambert patched with sky visibility, bounce light, lamps, snow, haze, today/built curtain), mesh builder `B`, sun and climate.
- `ground.js` `buildings.js` `trees.js` `props.js` `station.js` `traffic.js` `sky.js`.
- `bake.js` maps drawn at load: surface class, roof height, sky visibility. `post.js` HDR, two-scale AO, bloom, shafts, AgX colour, grain.
- `beyond.js` invented surroundings, grass blades, downtown skyline at its true bearing. NOT survey data; kept in haze on purpose.
- `bike.js` handlebars seen by the rider.
- `app.js` story (`STOPS`, `storyPose`), explore mode, views, curtain. `window.marlee` is the console/test handle.

Today vs built: `S.builtT` 0..1 is the screen position of the curtain (`U.uSplit`, pixels). Ground groups `now`/`next`, trees `gone`/`born` and `sweep: -1/1` materials discard on either side of it.

Mist (`uFow`, `uFowR`): wide views fade everything away from the route. Distance to the route is baked by `corridor()` into the blue channel of the lamp map.
Ride (`riderStep`): follows today's lane and the new track at once and blends by `S.builtT`, so the switch only moves the rider sideways. `traffic.me` keeps cars and bikes off the camera.
Trees (`planting()`): any within the new street are `gone` when built; ones on bridges, rails or inside buildings are lidar errors and dropped.

## Loading (keep it fast)
- `model/still-*.webp` are the ride's first frame (wide/tall, built/today). The page shows them at once and the switch works on them; the live model fades in on the same view. Retake them if the opening view, light or date changes (freeze the rider at `START`, hide the cards, 1920x1080 and 600x1298).
- `boot()` only compiles what the ride can see. `late` objects arrive afterwards, spaced out so the ride does not stutter; the underground waits for the cutaway.
- Shaders are the main cost (about 50 ms each on first draw, more for big ones). Reuse materials: `mat()` shares a program when the code is the same. Smooth noise is a texture lookup (`uNz`); do not go back to computing it.
- Compile with `renderer.setRenderTarget(post.main)` set, or every shader is built twice. `renderer.info.programs.length` should be about 43 at `first`, 56 at `all` (`marlee.boot`).
- Never resize the canvas to change sharpness: that blanks a frame (this was the flashing). `S.res` scales the internal picture instead.

## Data
`model/data/*.gz` comes from `tools/build` in this order: `download/*`, `rasters`, `drawings`, `ground`, `buildings`, `trees`, `net`, `pack`, `tree_fix`, `building_fix`, `cover_fix`, `squeeze` (run the last four on a copy, then move it into `model/data`) (set `MARLEE_RAW` to the raw downloads; needs numpy shapely pyproj rasterio scipy opencv pymupdf mapbox_earcut). Raw downloads are not in the repo.
Sources: City of Toronto GIS and preliminary drawings T952L100-01/-02, OpenStreetMap, NRCan 1 m lidar. The City's 2025 aerial photo was only used to MEASURE colours and paving; its licence is unclear, so never publish it.

Measured: terrain, footprints, heights, kerbs, poles, tree positions, stops, signals. Guessed: most wall materials (about 150 of 2,695 are tagged), windows, porches, tunnel depths and interiors, new tree spots, traffic and bike numbers. Some sites under construction in 2025 may be out of date.

Known gaps in the sources, already corrected: overhead wires in the lidar looked like trees (`tree_fix`, 88 removed); the City outlines miss newer buildings such as the townhouses at Eglinton and Fairleigh (`building_fix`); OSM sidewalk lines are off by up to 2 m (`net` centres them). The owner knows the street: their photos beat every dataset, so put such corrections in these scripts.

## Behaviour
- Walkers have two courses (`net.walk` items: a, b, crossing, today, half width, as designed or 0, half width). They start across a signal only with enough green left, elsewhere they wait for a gap.
- Bikes and the opening ride stop at signals (`stopAt`); the ride also 'presses the button' (`press`) so it never waits long. Cars stop behind crosswalks (`L.hb`).
- Pavement symbols follow the City drawing: upright for the traveller, keep right; on the shared path the order is person, bike, arrow (`lane()` in `net.py`).
- Porches and stairs measure the free space first (`street()` in `buildings.js`) and turn along the wall if short of room.
- Last caption (`ride`): four still camera views (`SPOTS`, `setSpot`, `body.spot`) and one 'Ride the track' button. The today / as designed switch shows only after a view is picked; the ride has its own in the top bar.
- Noise walls on both sides of the Allen (`net.noise`, drawn in `props.js`; owner confirmed they are solid walls, not fences). The west piece from Ridelle to Elm Ridge and the 3.1 m height are estimates; none is drawn north of Elm Ridge.
- Explore opens on `VIEWS.above`: 75 m over Eglinton looking up Marlee.

- Turning cars give way (`conflicts`, `yielding` in `traffic.js`): each turn knows where it meets crosswalks and new bike routes. Today, turning cars stay behind bikes in the lane.
- Buses: 109B/109C and 164 both ways on Marlee, turning round on Cedarvale's one-way driveway (`net.busway`, `L.loop`), plus 34 and 63 on Eglinton. Signs from the TTC feed, December 2026 (`SIGN`). There is no 163. The body follows a photo of TTC electric bus 6000. They stop only at their own stops and run more often than real ones.
- The captions are switched by the small script in `index.html` (`caps`), so they also work before the model loads.

## Testing
- `node tools/test/shot.mjs OUT "name|js|seconds" ...` takes GPU screenshots in WSL (env `PLAYWRIGHT`= path to playwright-core, `W H Q TOUCH EXPLORE=0`). About 20 s of start-up there is WSL shader compiling, not the page.
- `node tools/test/winbench.mjs` times the page in real Windows Edge, and stops only its own browser. `X=file.js` can define `window.__x` for extra measurements.
- Always LOOK at the pictures.

## Lessons
- The model sleeps under the text at the end (`paused`). `frame()` itself must check for waking up: a check inside `app.step` never runs while asleep. Always test scrolling down AND back up, and leaving Explore.
- OSM splits Marlee into two one-way strands by Roselawn; `strand()` in `net.py` keeps them in their own lanes, or cars drive on the centre line.
- Road pieces of 2 to 3 m hide queues: cars must look past them (`carStep`), or they pile up.
- `shot.mjs` splits its arguments on `|`, so no `||` in the code given to it, and it serves the copy of the site it sits in.
- To test a rare conflict, force it (place the car and the rider) and also run it with the fix off, or a clean result means nothing.
- A wire in `net.wires` points to its poles by number: renumber when removing a pole.
- See-through two-sided materials are drawn twice with flipped normals: set `forceSinglePass`.
- Traffic must start on whichever street `S.built` says; the page now opens built.
- Roselawn/Elm Ridge is ground class 4 (trail), not 3 (track): check both when changing the track. The City section shows it as dark asphalt.
- Load time in Edge swings from 5 to 12 s with the state of the laptop; compare against the previous commit in the same minute.
- Precompile after rendering one clipped mesh, or three.js builds every shader twice.
- Shader hashes must use integers: `fract(sin())` style hashes gave seams on this GPU.
- `poly()` keeps its distance table in `cum`; lanes keep road class in `c`. Sharing one name once made every moving car invisible with no error.
- Check behaviour with numbers too: Marlee runs at 600 to 930 cars/h at rush hour between test runs; the real street has about 13,000 a day, so aim for the upper end.
- Killing a Windows program started from WSL does not stop it; use PowerShell and match the profile name.
- Vertices, not pixels, limit the wide view: keep far trees light.

## Project status (as of December 2026, recheck)
Council approved June 2024 (2024.IE14.4). May 2025 (2025.MM30.13) removed the Marlee and Elm Ridge bridge parts and paused the rest. Line 5 opened February 2026. No later decision was found.

The 3D page went live on 27 December 2026. Use `https://ourmarlee.ca` without `www`: the certificate does not cover `www`, so browsers block it.

## Phone preview
A private claude.ai artifact holds a copy for checking on a phone (site files minus the visitor counter). It is a preview, not the live site.
