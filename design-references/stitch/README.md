# Stitch design references

This directory is a read-only archive of the current Google Stitch project **Text-to-SQL Analytics Design System** (`9538267694280435357`).

## What is preserved

- Raw generated HTML for all eight current Stitch screens.
- Embedded CSS and the inline Tailwind token configuration.
- Per-screen metadata and visual-asset inventories.
- Local high-resolution Chromium renderings of each raw HTML screen.
- Embedded interactive states that Stitch stores inside screen HTML rather than as standalone screens.
- The Stitch design-system markdown and project thumbnail.

See [manifest.json](manifest.json) for the authoritative screen-to-ID-to-route mapping.

## Important provenance

Stitch did not return source screenshot files for any screen. Every `reference.png` and every image under `states/` is therefore a local rendering of the unmodified Stitch HTML, not a downloaded Stitch screenshot. The original HTML is preserved as `source.html`.

The application code has not been changed as part of this archive.

## Current vs proposed routes

The existing application currently exposes `#home`, `#ask`, and `#sources`. Schema Explorer, SQL Studio, Query History and Saved Insights are design references for proposed routes; their presence here does not mean the backend or application currently implements them.

## Inventory notes

- Eight unique screen IDs; no duplicate current screens were found.
- Interactive Demo is embedded in Landing Page.
- Connection modal states are embedded in Data Sources.
- Loading, empty, no-results and delete confirmation states are embedded in Query History.
- Library, detail, empty and delete confirmation states are embedded in Saved Insights.
- Stitch exposes no version history in the retrieved records, so superseded/outdated screen versions cannot be determined.

