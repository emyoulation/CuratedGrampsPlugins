# Contextual Family Trees (CFT) Gramplet

[README.md](README.md) ● [DEVELOPMENT.md](DEVELOPMENT.md)
**Version 0.9.0 · Gramps 6.0 · Beta release for testing**

Contextual Family Trees (CFT) is a visualization design that reveals the family context of ancestors, including their lifespans, marriages and children, rather than showing only ancestral relationships.
![CFT Gramplet](media/screenshot.png)

The Gramplet brings the CFT design into Gramps as an interactive visualization.
It reads the active family tree without modifying genealogical records.

## Features

- Compare lifespans, family size, birth order and childhood mortality.
- Explore marriage, divorce, multiple marriages, missing data and pedigree collapse.
- Select a root couple, adjust the number of ancestor generations and navigate to other couples.
- Zoom, pan or open a larger, synchronized independent window.
- Single-click people or child symbols for details; double-click to navigate to a complete root couple.
- Customize the visualization and export the complete tree as PNG, JPEG or vector PDF.

## Requirements and installation

Requires Gramps 6.0. No additional Python packages are required beyond the
libraries supplied by Gramps.

1. Close Gramps.
2. Extract the ZIP archive into your Gramps 6.0 user add-ons (`plugins`) directory.
   Keep the `CFTGramplet` folder intact; it should contain `CFTGramplet.gpr.py` directly.
   If updating an earlier version, replace its `CFTGramplet` folder rather than nesting the new one inside it.
3. Restart Gramps.
4. In People, Relationships or Charts, use the Gramplet sidebar's add menu to add **Contextual Family Trees**.

## Getting started

Select a person and choose a root couple from the drop-down list. Root couples and individual marriage details are sorted by recorded marriage date, with undated entries last in Gramps record order. By default, the visualization displays the root (generation 0) and two ancestor generations. The generation control allows one to six ancestor generations; for legibility, up to four ancestor generations (five levels including the root) are recommended.

Use **Open window** for a larger view that follows the Gramplet's current tree. Scroll or use **+/−** to zoom, drag to pan when zoomed in, and choose **Fit to window** to restore the complete view. Click a person or child symbol for further details (after a short double-click interval). Double-click to navigate directly to that person's CFT when a complete root couple exists; otherwise the root is unchanged. Both actions work in the sidebar and independent window. **Edit person** opens the native Gramps editor without changing the root, and saving refreshes the CFT. **Set as CFT root** navigates to the selected person when a complete root couple exists. **Back** returns to the previous root selection. **Show interaction hints** in Settings toggles the canvas hover hint.

**Settings** groups options into Display, Geometry & dates, and Colours. Individual label size and title size are independent. The arrowhead size factor and the missing-value dot size factor both default to 1.0 (their visual reference sizes). The arrowhead reference is the former factor 1.5. Hover over any setting to see its explanation. Previous and subsequent marriages can be shown using edge ticks. The **Years per generation box** setting controls the common vertical time scale for the lifespan boxes. **Auto** (at least 100 years) is the default; select a manual value from 100 to 250 years to help prevent overlap in couples with large age differences. This is independent of the maximum assumed lifespan (95 years by default) used to represent people with unknown death dates. Children without recorded death, partner or descendants are presumed alive up to that same threshold. For older children, or those with an undated recorded death, dated life events such as confirmation or residence establish the minimum known age. Without sufficient evidence, the missing-news triangle is used. A full bar indicates presumed or last-known life, or death in adulthood, regardless of age at the last evidence of life. Reduced bars are reserved for recorded deaths under 5 or at ages 5–17. Relationship symbols retain their priority.
These estimates do not change the genealogical records.

**Legend** explains the visual encoding; **Save As** exports the current tree with configurable dimensions, resolution and font size. The fixed automatic title uses full names in natural order. The optional lower-right footer identifies the source tree and figure generation date; both title and footer follow Settings. Hiding the title allows the tree to use more vertical space, without changing its horizontal fit. The footer uses otherwise unused space and does not reserve a separate band. **Help** provides more detailed instructions.
![CFT Legend](media/Legend.png)

Visual and export settings and the generation count are shared across the supported Gramps views and retained between sessions. Root selection, Back history and viewport state remain independent between Gramplet instances.

## Reference and examples

Borges, J. (2019). A contextual family tree visualization design.
*Information Visualization*, 18(4), 439–454.
[https://doi.org/10.1177/1473871619845095](https://doi.org/10.1177/1473871619845095)

- [CFT project website](https://pages.up.pt/~up211706/cft/contextual-family-tree.html)
- [Charles II of Spain case study](https://revealinginformation.blogspot.com/2023/11/charles-ii-of-spain-analysis-of-his.html)

## Feedback and development

This is a beta release for testing. Feedback on usability, visualization correctness and installation is welcome.
For source organization, implementation notes and validation, see [DEVELOPMENT.md](DEVELOPMENT.md).

The Annotation tab accepts optional multiline text at a configurable top-left anchor (X from left, Y from top, both 0–100%, defaults 1.5% and 75%). Its independent font size factor ranges from 0.5 to 2.0 (default 1.0), with automatic line wrapping and no automatic font reduction. Explicit line breaks are preserved. The block is left-aligned and grows downwards; its width is configurable from 10% to 50% of the plot (default 30%). The multiline editor retains its larger size. The block wraps to the available width and its anchor is adjusted when needed to stay within the canvas and above the footer. If the note is too long to fit at the chosen size, an ellipsis marks omitted text. Choose the anchor and text length to avoid overlap with the tree. It is saved with the shared visual preferences and included in exports. The clickable paper citation is centred below the preview only and is not included in exported plots. The optional tree name and generation date remain on the right.
