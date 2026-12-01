# CFT Gramplet — Development notes

[README.md](README.md) ● [DEVELOPMENT.md](DEVELOPMENT.md)
Version 0.9.0 — Gramps 6.0.

This beta release is based on internal development build 1.0.59.
The version numbers in the historical notes below refer to internal builds, not to previous distributed releases.

For installation and usage, see [README.md](README.md).

The CFT visualization implements the design introduced in the 2019 paper in *Information Visualization*. See the in-application Help for usage, the paper, the University of Porto project website and the Charles II case study. The Gramplet and its independent window also include a clickable citation to [Borges (2019)](https://doi.org/10.1177/1473871619845095) below the canvas.
This citation is not part of the exported image.

## Source organization

| Module | Responsibility |
| --- | --- |
| `CFTGramplet.gpr.py` | Gramps add-on registration and version metadata |
| `CFTGramplet.py` | GTK interface, Gramps lifecycle, scene selection, navigation and dialogs |
| `cft_gramps_adapter.py` | Read-only conversion of Gramps records to the CFT input schema |
| `cft_preprocessing.py` | In-memory binary ancestry traversal, date estimates and child classification |
| `cft_cairo_renderer.py` | Layout, glyphs, connectors, hit regions, legend and export |
| `cft_viewport.py` | Independent zoom and pan geometry |
| `cft_preferences.py` | Shared persistent preferences and change notifications |
| `cft_person_details.py` | Recorded names, dates, places and marriages for contextual lookup |

## Data flow and conventions

1. The adapter lazily reads the active database into a shared people and family snapshot. The snapshot is reused while the database records and name formats are unchanged.
2. For each complete root couple of the active person, preprocessing builds the binary couple slots, including one auxiliary generation.
3. The renderer draws visible couples once (type-3 collapse), then draws the connectors from the child anchors to the correct descendant boxes.
4. The GTK controller manages the selected scene. Each viewport has its own zoom and pan; the inverse transform maps clicks to the renderer's hit regions. Person details are read directly from the database using stored handles.
5. Export renders the full scene independently of the viewport. PNG and JPEG use exact raster dimensions; PDF uses a vector surface.

The implementation retains the original CFT field names (`nasc`, `last`, `cas`, `filhos`, `genero`, `status`, etc.) to preserve compatibility with the original algorithm. `_h` and `_m` identify the two partner slots. The root is generation 0 in the UI but generation 1 in the internal binary traversal. For `g` UI ancestor generations, the controller requests `g+2` internal generations and displays `g+1`; the auxiliary generation supplies connector geometry.

Estimated dates are used only for drawing. Their certainty flags are preserved; the contextual details use recorded Gramps values instead. The add-on itself does not write genealogy records; Edit person delegates editing and saving to the native Gramps editor.

## Runtime and maintenance

- Keep the `CFTGramplet` directory intact when installing or updating it.
- The target is Gramps 6.0 with its GTK, Cairo, Pango and GdkPixbuf stack. No additional numerical or plotting libraries are required.
- The generation count, visual options, export directory and export options are shared and persisted through the Gramps configuration manager. The first launch of version 1.0.8 uses the new common defaults (two ancestor generations); legacy per-view preferences are not imported.
- Keep layout and rendering independent of GTK widget dimensions where possible. Changes to zoom must not affect exported files.
- When adjusting glyphs, keep the legend and click targets consistent with the intended encoding.

## Maintenance release validation (1.0.5)

Compared with version 1.0.4, this release changes formatting, comments, docstrings and version metadata only. All seven Python files compile.
Their abstract syntax trees match the previous release after excluding comments/docstrings and the version string. Headless regression comparisons using synthetic families confirmed identical preprocessing results, Cairo rendering and click regions at 2–7 visible generations, identical legend pixels, viewport transforms, export dimensions and byte-identical PNG output.

Actual GTK/Gramps integration, Pango and JPEG were not exercised in this maintenance environment. No new runtime dependencies have been introduced.

## Experimental layout refinement (1.0.7)

Root and parent couple widths are 150% and 125% of the base width. The original height, chronological scale, font scale and child glyph widths are retained. The wider boxes use two given-name and surname words where available, with the existing abbreviation threshold. Long connectors blend towards local Bézier handles to reduce horizontal overshoot while preserving arrival at the appropriate box edge. This is not an obstacle-avoidance router.

## Shared preferences and live windows (1.0.8)

- The initial view shows the root couple and two ancestor generations.
- All CFT instances in People, Relationships and Charts share the generation count, visual settings and export preferences. Changes are saved in the Gramps user configuration directory.
- Each instance retains its own root-couple selection and one-step Back history; Gramps still controls the active person. Back restores the previous root and sidebar viewport, not the shared generation count.
- Open window creates a live view of its owning Gramplet. Root, generation and visual changes update the drawing, click targets, title and export target; a missing scene disables interaction and export. Each detached canvas retains its own zoom and pan.
- In-application Help covers these behaviours, zoom, pan, Fit to window, person details, navigation, settings, legend and export.

### Validation and manual checks

All eight Python files compile. Headless tests with simulated Gramps/GTK interfaces checked the initial defaults, propagation to existing and newly created instances, reload of saved preferences, independent navigation history, live window refresh, current-scene click and export callbacks, independent zoom, invalidation of empty scenes, and window/subscriber cleanup. Actual Gramps 6.0 and GTK integration have not been tested in this environment. No renderer, preprocessing or adapter changes were made.

To update, close Gramps, replace the existing plugin folder with the supplied CFTGramplet directory, and restart Gramps. Check the Help dialog, change ancestor generations and colours in one view and switch to another, and verify settings persist after restarting. Open a detached window, change root (including via a person glyph), use Back, change generation count and verify the detached view and its export follow the active CFT. Also test an active person without a complete root couple.

## Name labels and legend (1.0.9)

Generations 0 and 1 use structured Gramps name components, omit isolated common particles, and prioritize the first given name and last surname.
The renderer measures candidate lines with the active font and available width before abbreviating. The name abbreviation threshold determines which words are eligible for the four-letter abbreviation. A single available component may supply both display lines; this does not alter the recorded name. Deeper generations retain their previous label algorithm.
The standalone legend illustrates the previous and subsequent marriage edge ticks regardless of whether they are enabled in the main visualization. No genealogy data or layout geometry has been changed.

### Validation (1.0.9)

All eight Python files compile. Headless tests cover label selection and width constraints, Portuguese name particles, absent name components, unchanged deeper-generation label logic, and rendering at all supported depths and two canvas sizes. The legend was rendered and visually inspected. Actual GTK/Pango and Gramps integration remain to be checked.

## Rendering refinements (1.0.10)

- In generations 0 and 1, omit only recognised one- and two-letter name particles; retain longer particles such as `van` and `von` when they fit.
- Blend stronger local Bézier handles into long and nearly horizontal connectors, including links to the root. Ordinary short links retain their previous geometry. The user curvature setting still controls the bend.
- Reduce missing-date marker radius in the tree by 30% relative to 1.0.9, preserving the existing spacing and saved preferences. The explanatory legend retains its marker size.

## Assumed lifespan (1.0.11)

The existing preprocessing parameter `max_age` is now a shared, persistent visual preference (default 95, integer range 65–130). A change rebuilds the scene in every subscribed controller and refreshes any open detached window. The threshold is passed into `compute` without changing its existing comparison or child-status rules. Recorded death dates take precedence; `avg_age` remains an internal 65-year estimate. Restore defaults resets the threshold. Older preference files without this key receive the default.

## Reverse-side connectors (1.0.12)

Reverse arrivals use a rounded detour outside the destination couple's footprint, including the child strip. Clearance scales with the couple's width and height and the curvature setting. Ordinary connectors are unchanged. This is destination-local routing, not global obstacle avoidance.

## Connector arrival refinement (1.0.15)

Replaces the rounded detours introduced in 1.0.12 with the original single
cubic Bézier geometry from 1.0.11. Only the final control point is changed
when the source is on the opposite side or the original arrival tangent
points outward. For reverse arrivals its outward and downward displacement
scales with link span, target size and curvature. Crossings with other
boxes are allowed; there are no straight detour segments. The 1.0.13 legend
and all other features are retained.

## Compact reverse arrivals (1.0.16)

Nearby reverse-side connectors with vertical separation use a compact
turn with the controls between the two endpoint heights. The correction
fades smoothly with distance and shallowness; long links and normal
arrivals keep the 1.0.15 controls. This is still a single cubic, not
obstacle routing.


## Visual controls (1.0.17)

The return clearance factor scales only the final lateral Bézier handle of
reverse-side links (0.5–2.5; default 1). Title font size is independent of
individual labels and export font size. Missing-date dot size is exposed
without changing its default. The automatic title follows Settings.
No legend is embedded in exports.

## Title layout (1.0.18)

The preview and exports use the same fixed `CFT for X and Y` title, built from full name components. A separate title band is reserved and the tree is uniformly scaled only when its highest visible box would overlap it. Hit regions follow the tree transform. The export-only custom title has been removed.

The footer is enabled by default and independently configurable. It uses the Gramps database name and local render date in ISO format. Only the title reserves an annotation band; the footer uses the lower-right corner without changing the tree scale. The clickable paper reference in the interface is right-aligned. The date of an exported figure is the date of rendering, not a genealogy event date.

## Interaction refinements (1.0.20)

Person-detail labels are non-selectable to avoid initial text-selection highlighting.
The navigation button is labelled Set as CFT root; its behaviour is unchanged.
The shared, persistent `show_interaction_hints` boolean defaults to true and
controls only the canvas hover hint, in all sidebar and detached views.

## Citation spacing (1.0.21)

The shared clickable citation label uses 16 px end, 8 px start and 6 px bottom margins in both views. Figure rendering and export are unchanged.

## Horizontal fitting (1.0.22)

The renderer computes canonical connector paths before painting and fits their
exact cubic Bézier horizontal extrema and visible box widths within a symmetric
2% safety inset. The existing vertical title fit and the horizontal fit share a
uniform scale; connector geometry, root centring and hit regions are preserved.
The same fitting applies to interactive views and exports.

## Presumed living children (1.0.23)

The shared `missing_news_age` preference defaults to 30 (range 1–65).
For children without a recorded death, partner or descendants, a known
birth year yielding an age from zero through the threshold produces status
`l` and a corresponding `child_ages` entry. The maximum assumed lifespan
remains an upper bound. Children above the threshold, with unknown birth
year or explicitly recorded but undated death retain the missing-news
triangle. Dated death categories and ancestry/partner/descendant precedence
are unchanged. Since 1.0.24, the living glyph uses age divided by 18 (adulthood),
capped at full height, as its fraction of the existing child strip
(minimum 4% for visibility). This scale is independent of the
configured missing-news threshold, which affects classification only.
Ages use reference year minus birth year, as elsewhere in the CFT. Changing
the threshold rebuilds shared scenes and updates detached windows.

## Native person editing (1.0.25)

The details popover offers Edit person for any represented person, independently of
root navigation. It delegates to Gramps EditPerson using the current database and
stable person handle. A read-only database disables the action. Record signals
rebuild the current scene; the sidebar restores its captured zoom and pan when
the same root is still selected. Detached windows keep their own transforms.
No Back entry is created by editing. If an edit removes the selected complete
root couple, the normal root-selection fallback applies.


## Last evidence of life (1.0.26)

Replaces the separate `missing_news_age` preference from 1.0.23–1.0.25.
Old saved values are ignored; `max_age` remains the shared upper bound for
assuming a person is living (inclusive, as in the existing lifespan rule).
For children without a recorded death, partner or descendants, use current
age up to `max_age`; otherwise use the latest eligible life event relative
to a known birth year. An undated recorded death cannot trigger a living
assumption. Status `l` represents both kinds of age with the same bar scale
(full at 18). If no usable evidence exists, retain status `n`. Existing
recorded-death and relationship categories keep their priority and geometry.
The adapter accepts selected standard life-event types and explicit participant
roles, excludes posthumous and unknown/custom event types, and the preprocessing
rejects events before birth, after the reference year, or with only an upper
bound (BEF). Ages retain the original year-level precision. No database writes.

## Double-click navigation (1.0.27)

The viewport defers single-click details for the GTK double-click interval plus
30 ms. A native double-button press must target the same person as the first
click; navigation takes place on release only if no drag occurred. The shared
`navigate_person` method enforces complete-couple eligibility and one-step Back.
Pending clicks are cancelled on scene invalidation, zoom, resize, unmap, destroy
and drag. Both sidebar and detached windows use the same interaction controller.
No changes to the renderer or genealogical computation.


## Couple time scale and grouped settings (1.0.28)

`auto_couple_span` defaults to true, preserving the existing automatic
scale. `couple_time_span` (100–250 years, default 100) is used only in
manual mode. The renderer applies a single scale across the tree in
preview, detached view and export. These preferences trigger a redraw,
not preprocessing. They are independent of the assumed lifespan (`max_age`)
and child age scale. The settings dialog has Display, Geometry & dates,
and Colours tabs. Restore defaults re-enables automatic mode.

## Export dialog simplification (1.0.29)

Removed the raster memory estimate and large-image confirmation. Valid
exports proceed directly to the file chooser. Dimension and format validation,
overwrite confirmation and actual export error handling are unchanged.


## Categorical child glyphs and legend (1.0.30)

The former `l` status is merged into `s`. Presumed or last-known life uses
a full bar, even in infancy; the age is used only to decide whether sufficient
evidence exists, not to scale the glyph. `child_ages` is no longer emitted.
Only recorded deaths under 5 (`i`) or at ages 5–17 (`m`) use reduced bars.
Adult deaths, missing-news triangles and the precedence of ancestor, descendant
and partner symbols are unchanged. Both the tree and legend share categorical
bar fractions. The legend adds three colour swatches before Children, uses
seven status examples in categorical order, and increases vertical spacing.


## Settings refinements (1.0.31)

Clarified the individual label font factor and previous/subsequent marriage
option; added explanatory tooltips for these controls and reverse arrow
clearance. The default arrowhead factor is 1.5 (existing saved arrowhead
choices remain unchanged). The missing-value dot reference factor is now 1.0,
with twice the previous base radius; its range is rescaled to 0.25–2.0.
The persisted visual schema migrates old dot factors by dividing by two
exactly once, preserving the rendered dot size. No changes to tree geometry,
child classification or legend layout.


## Reference arrowheads and settings tooltips (1.0.32)

Arrowhead factor 1.0 now corresponds to the previous 1.5. The supported
range is 0.3–2.0, maintaining the previous maximum physical size. Visual
schema 3 maps legacy 1.0 to the new reference (the old default cannot be
distinguished from an explicit selection); other valid factors are divided
by 1.5. The schema 2 dot migration remains independent. The legend keeps
its original arrowhead size. Every visual setting, including colour labels
and buttons, has an explanatory tooltip. No genealogy or layout changes.


## Simplified vertical time scale selector (1.0.33)

The Settings checkbox and manual spin button are replaced by one
**Years per generation box** selector: Auto or 100–250 years in five-year
steps (including a previously saved off-step value if needed). The
existing `auto_couple_span` and `couple_time_span` preference keys and
renderer remain unchanged. Choosing Auto resets the inactive manual value
to 100. Restore defaults selects Auto. Help and the tooltip explain the
shared vertical scale and its effect on overlaps.


## Settings margins and title-free layout (1.0.34)

The Settings dialog action area has an additional 8-pixel bottom and end
inset. Other dialogs and toolbars are unchanged. When the title is hidden,
the existing horizontal fit is retained and the vertical drawing scale can
expand by up to 10%, subject to the highest visible box and safety margin.
The shared time scale and child-symbol proportions remain consistent; hit
regions follow the same transform as the drawn tree. Title-visible geometry
is unchanged. The footer already uses the lower-right corner and never
reserves a separate band, so toggling it does not alter tree geometry.


## Chronological marriage order (1.0.35)

One normalized date key orders marriage details, root couples and additional
marriage marks by recorded start year, month and day. Missing dates come
last; ties retain Gramps record order. For partial dates, missing month/day
sort before known month/day within the same year/month; qualified dates and
ranges use the recorded start. Earlier/later tick positions for undated
marriages reflect this convention, not established chronology. The existing
merge of repeated unions with the same partner is retained. No changes to
visual settings or genealogical records.


## Visual refinement (1.0.36)

Child rectangles use the existing rounded-rectangle primitive (radius 10%
of the shorter side). Child triangles use gently softened vertices (8%
of their shortest edge). The shared stroke and connector arrowheads use
#555555; text and missing-date dots retain their original colours. Adult
boxes retain their existing rounded corners. The legend uses the same
child glyphs as the tree. Layout, hit regions, line widths and all user
preferences are unchanged.


## Visual refinement follow-up (1.0.37)

- Reduced the default line width factor from 1.0 to 0.7 for a lighter overall appearance.
- Reduced the maximum height of offspring bars slightly by changing the strip height from 8% to 7.5% of the couple box height.
- Rounded direct-ancestor arrows subtly by using round caps/joins on the connector shaft and a softly rounded arrowhead.


## Marriage and divorce date line visibility (1.0.38)

- Keep the chronological origin identical to 1.0.36, shortening child bars without moving the adult boxes or marriage dates. Move child triangles, hit regions and connector departure anchors together.
- Apply a minimum 0.65 logical canvas unit stroke to known marriage and divorce date lines, including the legend; retain existing certainty and status conditions.
- Fill rounded arrowheads directly, without a zero-width stroke.


## Label positioning refinement (1.0.39)

- Replaced fixed name/date/age offsets with lightweight geometric positioning per individual.
- Kept shared ideal positions relative to the marriage line, then clamped per box only when labels would collide with the box boundaries.
- Removed empty reserved lines inside date/age blocks so ages move up when a death date is absent.


## Connector curvature and missing values (1.0.40)

- Separate short and long connector curvature factors (0–2.5; default 1.0). Long links have a normalized horizontal span of at least 0.18, consistent with the existing long-link bending threshold. Both drawing and horizontal fitting use the same factor. Existing saved settings initialize the new factor from the previous arrow curvature.
- Missing-value dots use STROKE (#555555), retaining their white clearance, size and placement.


## Label margins and curvature reference (1.0.41)

- Use font-scaled clearance from marriage lines and box boundaries; preserve compact, aligned labels when space permits. When a block cannot fit, move only colliding lines and their successors away from the marriage line.
- Apply a 1.4 multiplier to both curvature controls before the shared routing/fitting calculation. Defaults remain 1.0 and saved numeric settings are retained (their curvature increases accordingly).
- No change to chronological geometry, date formatting or child symbols.


## Offspring and missing-value refinement (1.0.42)

- Reduced offspring strip height from 7.5% to 6% of the reference couple height, across all generations. Child height fractions, triangle sizes and adult chronological geometry are unchanged. Child hit regions and connector origins follow the shortened strip.
- Removed the white halo from missing-value dots in the tree and legend; dot colour, size and spacing remain unchanged.


## Plot annotation and footer (1.0.43)

- Added persistent multiline annotation and corner selection, independent of the source-tree footer.
- The note is drawn by the shared renderer in the lower corner, fitting its text to available space without changing tree geometry.
- Centred the existing clickable GTK paper citation; exported figures include a centred credit.


## Annotation font size (1.0.44)

The annotation tab exposes a persistent, independently adjustable font size factor (0.5–2.0, default 1.0). Annotation text is rendered at the selected size, with explicit line breaks and automatic wrapping. No fit-to-corner font reduction or height limit is applied to annotations. Very long notes may overlap the tree or exceed the canvas; the user controls the text length and font size. Tree geometry and other labels are unchanged.


## Annotation layout (1.0.45)

- Configurable annotation block width (10–50% of plot, default 30%); independent of the root box width.
- Left-aligned text in both corners, with a reduced gap above the footer.
- Larger multiline Settings editor. Font size remains fixed at the selected factor.


## Annotation anchor (1.0.46)

- Replaced corner selection with independent top-left anchor coordinates (0–100% from the left and top, defaults 1.5% and 75%). Text grows downwards at the chosen width and font size. No automatic repositioning or resizing. Old right-corner preferences migrate to the equivalent horizontal anchor. Tree and footer geometry are unchanged.


## Near-vertical arrows (1.0.48)

Based on 1.0.46, including its normal-weight labels. Descending nearly vertical links use outward, higher cubic Bézier handles with mirrored left/right geometry and a horizontal arrival. The rule blends into the original route between horizontal-to-vertical spans of 0.30 and 0.75 and between normalized horizontal spans of 0.075 and 0.12. Long links retain the original control points. Curvature and reverse-return clearance preferences remain effective. No new settings or iterative optimization are required.


## Near-vertical arrow refinement (1.0.49)

Reduce the outward control-handle offsets by 37.5% in the symmetric near-vertical branch. Retain the vertical control positions, blending thresholds, horizontal arrival tangent, and original geometry outside that branch.


## Near-vertical arrow arrival (1.0.50)

Increase outward offsets by 20% relative to 1.0.49 and lower the departure control from 28% to 36% of the vertical span. Raise the arrival control by at most 14% of the vertical span (and at most 45% of its horizontal offset) for a gently oblique arrival. Preserve the existing blending, mirroring, curvature preferences and all other branches.


## Marriage/divorce line emphasis (1.0.51)

- Increased the minimum stroke width of the lines marking marriage and divorce, both in the tree and in the legend, to improve legibility.
- Left the outline thickness of boxes and connectors unchanged.


## Title font default (1.0.52)

- Increased the default title font factor from 1.0 to 1.3. Existing saved preferences remain valid. The title fitting and all other font defaults are unchanged.


## Marriage and divorce strokes, compact name blocks (1.0.53)

- Use the same nominal and minimum stroke width for marriage/divorce date lines, rings, and divorce slash in the plot and legend. Other strokes are unchanged.
- Place names as a single block, retaining the original positions when possible. Compact line spacing only when needed; if even compact spacing cannot fit above the marriage level, move the complete name above the box. Font size and date/age positioning are unchanged.


## Name block fit refinement (1.0.54)

- Prefer keeping both name lines inside the person box: try the original placement, smaller margins, then two levels of compact leading before moving the entire block outside. Font size and all other geometry remain unchanged. The tightest fit uses an estimated Sans ink envelope, with no additional text measurement.


## Line width default restored (1.0.55)

- Restored the default line width factor from 0.7 to 1.0 after user validation in Gramps showed the overall drawing had become too light.
- Kept the enhanced minimum thickness for marriage and divorce lines.


## Shared database snapshot (1.0.56)

The adapter retains one in-memory snapshot for the active database, shared
across CFT controllers. Preprocessing treats these mappings as read-only.
Person, family, event and place add/update/delete/rebuild signals invalidate
the snapshot before scheduling a refresh. Record-triggered refreshes are
coalesced on the GTK idle loop so several controllers can reuse the next
snapshot. A different database, database closure or destruction of the last
controller releases cached data. The name format configuration is checked
on each access because the snapshot contains displayed names. No processed
scenes or renderer geometry are cached in this release.

## Long-arrow curvature refinement (1.0.57)

- Reworked the shallow long-link bend in `bezier_controls()`.
- Replaced small hard caps with span-aware soft limits so the *Long arrow curvature* slider keeps having visible effect at higher settings.
- The change specifically targets long shallow links in the outer generations, while preserving the previous behaviour of ordinary short connectors.

## Screen-only article citation (1.0.58)

- Restored the clickable citation below the on-screen canvas only; removed the article credit from PNG, JPEG and PDF exports.
- Title, source-tree name and generation date retain their existing independent visibility settings.

## Annotation canvas fitting (1.0.59)

- Wrap notes to the actual remaining canvas width, with a 1.5% safety margin.
- Adjust the drawing anchor only when necessary; keep saved preferences and font size unchanged.
- Move the note above the footer and mark exceptionally long notes with an ellipsis if they cannot fit at the selected size.
- Use the same rule for preview and all export formats, without modifying tree geometry.
