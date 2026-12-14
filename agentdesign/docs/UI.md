# Workbench Visual Specification v1

The single source of truth for frontend styling. FastAPI serves [`web/design/ui.css`](../web/design/ui.css) directly to the React workbench, with component references in [`web/design/template.html`](../web/design/template.html).

Confirmed baseline: **warm paper background, dark ink left rail, 33px table density**.

## Three Principles

1. **Paper and Ink**: The interface is paper and text is primary. Panels sit one step lighter than paper without pure white or card drop-shadows; sections are separated by `1px` warm-gray rules.
2. **Status = Color + Word + Dot**: Every status displays a text label alongside color. Tables and queues use only a dot plus a word; pills appear only in header rows.
3. **Vermilion in Three Places Only**: Live connection dot, keyboard focus ring, and section-heading square.

## Tokens

| Item | Value | Usage |
| --- | --- | --- |
| Paper `--bg` | `#f4f1ea` | Page background |
| Surface `--surface` / `--surface-raised` | `#fbf9f4` / `#fffdf8` | Topbar & drawers / active edit row |
| Rule `--line` | `#ded7c8` | All dividers (no card shadows) |
| Ink `--text` | `#191713` | Primary text and primary buttons |
| Muted Ink `--text-2/3/4` | `#4b463d` / `#837c6e` / `#a9a294` | Body / metadata / placeholders & line numbers |
| Vermilion `--accent` | `#b7491f` | Live dot, focus ring, section square |
| Pass · Pending · Risk · Locked · Active | `#2b6b46` · `#8d5c17` · `#a8321c` · `#565b66` · `#39536b` | Status labels and dots |
| Left rail | `#16140f` | Sole dark surface on screen |

Type scale: metadata `10` / metadata body `11` / UI `12.5` / body `14` / side-by-side reading `14.5` (`1.8` line-height) / page title `21` / key metric `29`. No faux italics on Chinese text; hierarchy relies on size and ink weight.

Dimensions: left rail `224`, topbar `50`, page padding `19/24/17`, table row `33`, queue row `56`, border radius `2` (`3` for overlays). Shadows are restricted to modals and inline popovers.

## Status Mapping

| Status | Pill | Dot | Placement |
| --- | --- | --- | --- |
| Completed · Committed · Passed | `pill--ok` | `dot--ok` | Header / Table |
| Awaiting Review · Needs Human · Awaiting Input | `pill--warn` | `dot--warn` | Header / Table |
| Version Conflict · Failed | `pill--bad` | `dot--bad` | Header / Table |
| Locked | `pill--lock` | `dot--lock` | Header / Table |
| Running · Building Graph | `pill--info` | `dot--info` | Header / Table |
| Excluded · Untranslated · Retained | `pill` | `dot` | Header / Table |

## Layout

- Section heading = `4px` vermilion square + `11.5px` label + `1px` rule (`.section`).
- Three-column review: queue `268` / fluid comparison pane / evidence drawer `340` (minimum desktop width `1180`).
- All numbers are tabular/monospace (`.mono`), with `9px` monospace for line numbers and IDs.
- Source blocks use a warm tint plus a `2px` left bar; target blocks use a raised surface plus a `1px` border.

## Conventions

- Class names use base + BEM modifiers (`.btn` / `.btn--primary`, `.queue__item--active`).
- Colors, spacing, radii, and font sizes reference tokens only; hex literals live exclusively in `ui.css` `:root`.
- Register new components in `template.html` before using them in application views.
- Column widths belong to page templates via inline `style="grid-template-columns: …"` on table rows.

## Avoid

- Gradients, saturated large fills, frosted glass, and card drop-shadows.
- Colored pills inside table rows or multiple status colors on the same row.
- Relying on color alone to indicate status, required fields, or errors.
- Heavy `700` bold stacks, faux Chinese italics, glowing/3D buttons, or multiple primary buttons on one screen.

## Implementation Contracts

- Action buttons derive from `next_actions`, never hardcoded from `status`.
- SSE events trigger query invalidation rather than client-side event sourcing.
- Errors display localized user copy plus the small machine `reason` code from the backend.
- Model credentials reside in server environment variables; raw secret inputs never appear in the UI.
