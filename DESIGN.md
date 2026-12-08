---
name: Budget Planner
---

# Budget Planner: Design System

Source of truth for the UI of the local web app (`src/budget_planner/web/`). The whole
look lives in one file, `static/style.css`; templates use classes only. This document
describes what exists today, marks the drift found in the audit (**Drift**), and states the
target rule to follow for new work (**Rule**).

## 1. Overview & design philosophy

- **Tone:** calm, quiet and utilitarian: a spreadsheet replacement, not a marketing site.
  Neutral blue-grey surfaces, one blue accent, colour used only to carry meaning (late, due
  soon, paid, money out).
- **Core UX goals:** (1) read the numbers at a glance, (2) edit in place (click a cell),
  (3) never hide money that is overdue, (4) work equally on desktop and phone, light and dark.
- **Hard constraints (security, they shape the CSS):** strict Content-Security-Policy means
  **no inline `style=""`, no inline `<script>`**. Style with classes, `<meter>`, and external
  files in `static/`. Nothing loads from other sites: no web fonts, no CDN, no icon fonts.
- **Single user, small app:** prefer one more class over a framework. No build step.

## 2. Color system & usage rules

All colours are tokens on `:root`, redefined under `@media (prefers-color-scheme: dark)`.
There is no manual theme toggle.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#f6f7f9` | `#11151b` | Page background; input fill; text on accent fills |
| `--surface` | `#ffffff` | `#1a2029` | Cards, header, default button |
| `--text` | `#1c2430` | `#e6eaf0` | Body text |
| `--subtle` | `#5d6b7e` | `#9aa7b8` | Secondary text, table headers, notes |
| `--border` | `#dde2ea` | `#2b3440` | All 1px lines, meter track, blank icon |
| `--accent` | `#2f5fd0` | `#7ea6ff` | Links, primary button, active nav/chip, focus ring, meter fill |
| `--danger` / `--danger-bg` | `#c4261d` / `#fdeceb` | `#ff7a70` / `#3a1e1c` | Overdue, errors, money out, destructive actions |
| `--warn` / `--warn-bg` | `#9a5b00` / `#fff3dc` | `#ffc666` / `#3a2d14` | Due in the current pay window |
| `--ok` / `--ok-bg` | `#1a7f37` / `#e6f6ea` | `#5fd07a` / `#16301f` | Success notice, paid hover, "saved" flash |
| `--callout-bg` | `#eaf1ff` | `#1c2a44` | Informational callout |

Rules:

- Meaning, not decoration: red = late/error/outflow, amber = this pay window, green =
  success, blue = interactive/selected. Never use red for a non-problem.
- Text on a solid `--accent` fill uses `var(--bg)` (passes contrast in both themes).
- Colour is never the only signal: overdue rows also say "OVERDUE", expenses carry a
  minus sign (`−$`), errors are prefixed "Problem:".
- **The sign follows the sum.** A minus sign and red mean "this is being subtracted from
  something", so they appear only where expenses sit next to income in a calculation: the
  Pay window card's Expenses line (income − expenses = take home) and every row, detail line
  and total of the Cash flow page (Income, Expenses, Net). There an expense is red with a real
  minus (`−$50.00`, the shared `outflow` macro in `macros.html`), income is plain, and a
  negative net or take home uses `.negative`. The Income Summary card on Income > Paychecks subtracts federal and state tax from before-tax income, so those two are red with a minus. Zero stays plain. The dashboard's Still To Pay
  card (total beside the heading, "N bills due by <day>", an "Includes $X overdue" note) is a standalone expense total, so it stays plain positive.
  A plain list or total of expenses has nothing to subtract from, so its amounts are
  **plain positive numbers**: Upcoming expenses, Spending by category, the Expenses page,
  and every amount field or cell you type into. Do not mark those red or negative.
  Quick test: is this number about to be subtracted from income? Yes → `outflow`; no → `|dollars`.
- No gradients are used; do not add any.
- Hover and detail-row backgrounds use `--hover` and `--tint` (translucent grey, so they work in both themes).

## 3. Typography & scale rules

- **Family:** system stack only: `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`.
  Base `16px / 1.5`. Numbers use `font-variant-numeric: tabular-nums` (class `.num`).
- **Weights in use:** 400 body, 600 emphasis (links in tables, field labels, primary
  button, overdue rows), 700 brand/badges/totals.

| Role | Size | Notes |
|---|---|---|
| Page title `h1` | 1.6rem | One per page, no margin |
| Card title `h2` | 1.1rem | Flex row so a count/badge can sit beside it |
| Body | 1rem | |
| Table text / buttons / secondary | 0.9rem | `.subtle`, `.btn`, `.chip`, `.check` |
| Notes, hints, row-level links | 0.8rem | `.note`, `.row-delete` |
| Table header | 0.8rem uppercase, `0.04em` tracking | `--subtle` |
| Cell error | 0.8rem / 600 | |
| Badge | 0.8rem / 700 | |
| Key figure | 1.15rem / 700 | `.strong` (leftover) |

- Keep text blocks short; this app has no long prose. Forms and notes stay within their
  card (max line ≈ 70 characters).
- **Headings and page titles are Title Case** ("Budget Dashboard", "Spending by Category",
  "Upcoming Expenses", "Delete 2 Expenses?", the browser tab title too): capitalize every word
  except short articles, conjunctions and prepositions (a, an, the, and, or, by, for, in, of,
  to) that are not first. Names that come from data go through `titled`. Buttons, field labels
  and notes stay sentence case ("Add expense", "Start tracking all").
- Only the page title is `h1`; card titles are `h2`; do not skip levels or restyle `h3`+.
- Capitalization is display-only (the `titled` filter); do not change stored data to style it.
  **One display rule everywhere:** a category (or card, merchant) is shown with `titled` in
  tables, forms, suggestion lists and cell editors alike, so the page never shows "Health" in
  one place and "health" in another. Typing a category that matches a saved one ignoring case
  files the expense under the *saved* spelling (`canonical_category`), so there is never a
  second spelling.
- **Rule:** use only these steps: `--text-xs 0.8rem`, `--text-sm 0.9rem`, `--text-md 1rem`,
  `--text-lg 1.1rem`, `--text-xl 1.6rem`; `.strong` may stay 1.15rem as the single "figure" size.

## 4. Layout, spacing & breakpoints

- **Container:** `.wrap` = `max-width: 1200px`, centred, 16px side gutter (10px at ≤640px).
  `main.wrap` has **32px** top and 48px bottom padding, so the page title never sits against the
  header. Write it as `main.wrap`: a bare `main` rule loses to `.wrap`'s `padding` shorthand
  (class beats element) and silently gives 0 top padding. Same trap for any element that also
  carries `.wrap`: raise the selector, do not add margins to each `h1`.
- **Header:** 56px tall, `--surface`, 1px bottom border; brand left, `nav` links right of it
  (16px gap). Current page link has a 2px `--accent` underline and `aria-current="page"`.
  On phones the header wraps and its height becomes automatic.
- **Dashboard grid:** `.grid` is one column; from 900px, `2fr 1fr` with `align-items: start`
  so side cards (`.side`, 16px gap) take only the height they need.
- **Spacing scale (observed):** 4, 6, 8, 10, 12, 16, 20, 24, 48 px. Gaps between cards and
  grid cells are 16px; inside a card 16px (12px on phones); between a label and control 4px.
- **Forms:** `.form-grid` is one column, two columns from 700px (20px column gap).
- **Tables:** wide tables sit in `.card` (which scrolls horizontally) or `.table-scroll`.
  Columns that are secondary carry `.hide-narrow` (≤640px) or `.hide-medium` (≤1100px).
- **Breakpoints (only these):** `640px` (phone), `900px` (two-column layouts, form grid),
  `1100px` (hide medium columns).
- **Shape & depth:** radii: 10px cards, 8px buttons/inputs/callouts/icons, 6px cell inputs,
  4px meter, 999px pills (badges, chips). **No shadows and no z-index anywhere:** depth is a
  1px `--border` only. Do not add shadows or overlays/modals; confirmation is a separate
  page (e.g. `expense_delete.html`).
- Tokens: `--radius-card: 10px`, `--radius-control: 8px`, `--radius-small: 6px`,
  `--radius-pill: 999px`. (The 4px meter radius stays a literal.)

## 5. Component specifications

### Buttons
`.btn` base: 0.9rem, `6px 14px` padding, 8px radius, 1px `--border`, `--surface` fill.

| Variant | Class | Use |
|---|---|---|
| Default | `.btn` (templates also pass `btn-plain`, see Drift) | Secondary actions |
| Primary | `.btn-primary` | One per card/form: Save, Add, Apply |
| Danger | `.btn-danger` | Delete/confirm-delete: red text and border, transparent fill |
| Paid | `.btn-paid` | Hollow circle that becomes a green check on hover; compact, no wrap |

States: hover = border turns `--accent` (paid: `--ok`); focus-visible = 2px `--accent`
outline, 2px offset; disabled = 50% opacity, `not-allowed`. Any button that changes data is
a `post_button` macro (POST form + CSRF + `next`), never a link.
**Drift:** `btn-plain` is used 21 times but has no CSS rule (works only because `.btn`
is the base). **Rule:** either define it as an alias of `.btn` or stop using it; the macro's
default `kind="plain"` is the source. Disabled and focus states exist only on `.btn`.

### Links & chips
Links are `--accent`; links inside table cells are 600-weight, underlined on hover only, and
inherit colour on overdue/in-window rows. `.chip` is a pill filter (0.9rem, 1px border);
`.chip.active` = accent fill. Chips live in `.toolbar` (flex-wrap, 8px gap, `.sep` divider).

### Inputs (forms)
**One look for every control.** A single `:where(input, select, textarea)` rule at the top of
`style.css` gives every text, date and number box, and every drop-down, the same fill,
border, radius and padding (hover darkens the border, focus shows the accent ring; the
select has a drawn arrow, files a styled "Choose file" button). Pages only set a *width*.
Never leave a browser-default control anywhere (the Forecast filters were the last ones);
`color-scheme: light dark` keeps date pickers and scrollbars in the theme. The compact
in-table version is `.cell-input`. Raw `<input>`/`<select>` need no class to look right.

**Tick boxes** are drawn by the page (`appearance: none`: 18px, 5px radius, accent fill with
a check when ticked), never the browser's. Use plain `<input type="checkbox">`.

**The `hidden` attribute always wins** (`[hidden] { display: none !important }`), so
`el.hidden = true` is safe on any element, including buttons.
Use the `field` / `select_field` macros: label (0.9rem, 600) above a full-width control
(`8px 10px` padding, 8px radius, 1px border, `--bg` fill), then a `.note` line that shows the
help text or `<strong>Problem:</strong>` plus the message. Errors: `.has-error` turns the
border `--danger`, `aria-invalid="true"`, and the message sits **beside its field**; a
failed form returns HTTP 400 and a `.callout-error` summary. Dates use `type="date"`,
amounts `inputmode="decimal"`. Never ask for or store a card number (nicknames only).
**Drift:** the same input style is written three times (`.field`, `.bulk-field`,
`.cell-input`, differing only in padding/radius). **Rule:** one rule for a "control" and
modifiers for compact (cell) size.

### Page headings: no descriptions
A page is its `h1` (or the Manage tabs) and its content. **Do not add explanatory paragraphs
under a heading**: the UI has to speak for itself with clear labels, buttons and empty-state
text. Short notes belong beside a field that needs one (`.note`) or in an error. The
exceptions are text that reports data (the dashboard's date, carried-over note).

### Cards
`.card`: `--surface`, 1px `--border`, 10px radius, 16px padding (12px phone), `overflow-x:
auto`. A card has one `h2`, optional `.subtle` line, then content. `.list-card` adds 16px
bottom margin when cards stack in a form page. Do not nest cards.

### Navigation
Two levels, both in `base.html` / `macros.html`:
- **Main menu (5 entries, in this order):** Dashboard, Expenses, Income, Cash flow, Manage.
  Keep it at five or fewer; each label is one word. Daily-use pages go here; set-up lists do
  not. `Manage` opens the first tab (Categories) and stays highlighted on every page under it
  (`manage_endpoints` in `base.html`). Add a page by adding its endpoint(s) to that entry's
  `aria-current` tuple. On a phone the menu sits on its own line under the name at 0.9rem.
- **Manage tabs:** Categories, Merchants, Cards, Jobs, shown as `.chip` pills under the `h1`
  ("Manage") via the `manage_tabs(current)` macro; the open tab is `.active` and
  `aria-current="page"`. A new set-up list goes here as a tab, not in the main menu.
  Rename/delete/edit sub-pages keep Manage highlighted but do not repeat the tabs.
- Notices (`.flash`, green; `.flash-error`, red) appear above the page content, with an Undo
  button when applicable; they show once.

### Tables and lists
`table.data`: full width, collapsed, 8px/10px cell padding (6px / 4px on small screens), 1px
row separators, uppercase 0.8rem `--subtle` header, `tfoot` bold. Numbers: class `.num`
(right-aligned, tabular, no wrap). Row states: `tr.overdue` (red text on `--danger-bg`,
600) and `tr.in-window` (amber on `--warn-bg`); badges `.badge-danger`, `.badge-warn`,
`.badge-muted` (dashed) repeat the state in words.

- **Editable tables (`table.editable`, Expenses, Income):** every cell is `td.cell` with
  `data-field`; click turns it into `.cell-input`, Enter/blur saves, Esc cancels; states
  `.saving` (60% opacity), `.cell-saved` (green fade), `.invalid` + `.cell-error` (red,
  message under the cell). Columns have fixed widths via `col-*` classes on `<th>`, except
  Description, which takes the remainder, so grouped tables line up. New draft rows use
  `.draft-row`. Keep the icon link as the no-JS fallback.
- **Rename in place (Categories, Cards, Merchants):** the name is a `td.name-cell`
  (`macros.html` `name_cell`, `static/rename.js`): click, type, Enter or click away saves,
  Escape cancels, a refused name shows `.cell-error` under the input. The server endpoint is
  POST-only and answers plain text (`400` + the problem, or `200`); the page then reloads with
  a notice. **There is never a separate "edit" page or form just to change a name.** Only
  delete (which must ask where to move things) has its own page.
- **Merchant picture:** the picture is a button (`.icon-edit`) in its own first column. Hover
  or keyboard focus greys it and shows "Edit"; a click opens the page's single `<dialog>`
  (`static/icon-dialog.js`): choose a file, Save, "Remove picture" (only when there is one),
  Cancel (Escape and a click outside also close it). Pictures are edited only here, never
  from an expense (expenses just show their merchant's picture).
- **Active and inactive expenses:** an expense that does not start until after the current pay
  cycle or has no bill left to pay (ended, and every bill confirmed or never tracked) is not in
  the Active list. A two-way switch at the left of the toolbar, `Active | Inactive (N)` (always
  visible, chips, the open side `.active`), changes the list. Inactive shows two titled sections,
  "Starts Later" (no Next Due column, since First Due says it; "in N days" under it) then "Finished".
  A state that hides records must be a visible switch with a count, never a hidden toggle.
  Anything still owed, even on an ended expense, stays in Active and overdue.
- **When a record has many settings (Jobs):** add and edit use a form page, not a draft row;
  the table keeps click-to-edit for simple values and an Edit link for the rest. Boxes that
  apply to only one choice carry `data-when`/`data-is` and are hidden by a small script; the
  form must still work without it (the server ignores what does not apply).
- **Sortable tables (Expenses):** every column that has a sensible order is a header link
  (`.sort-link`): click to sort ascending, click again for descending; the sorted header is
  brighter with a ▲/▼ (`aria-sort` is set). The Expenses table opens sorted by merchant, A to Z. Rows with no value for the column (no end date,
  nothing paid yet) go last either way; ties break by merchant. The sort lives in the address
  (`?sort=amount&dir=desc`) and every other link on the page (grouping, Active/Inactive)
  keeps it (`ExpensesView.params`). Sorting applies inside each group. Do not sort in the
  browser; the server does it so reloads and links agree.
- **Calendar (Income > Schedule):** a plain `table.calendar` (7 equal columns); every day is one link (`.cal-link`),
  so picking a day needs no script. Today is a filled pill on the number, the selected day an inset accent outline
  (no shadow), the selected day's pay period is `--tint`, days of other months are `--subtle`. Shifts are short
  chips (`9a–5p`, from `--callout-bg`); on a phone the chips give way to a count. The selected day's card and the
  Pay Period card sit in the side column (stacked under the calendar on a phone). Small forms with labelled boxes
  use `.shift-form` + `.mini` labels.
- **Expected From Shifts (Income > Paychecks):** a plain read-only `table.data` in its own card under the
  editable paychecks table (Check Date, Job, Based On, Hours, Take-Home). "Scheduled" and "Estimated" are words,
  not colours. Expected checks appear in Cash flow and the dashboard as ordinary income lines named
  "Cafe (Scheduled)" / "Cafe (Estimated)".
- **Cash flow detail lines** are visibly lighter than the period rows: a stronger `--tint`,
  an accent rail at the left edge, muted income lines, and the opened period row in bold.
- **Row actions:** checkbox column `.select-cell` + toolbar "Change / Delete selected";
  no per-row Delete column. Row-level destructive links use `.row-delete`.
- **Pivot (Cash flow page, `/forecast`):** `.pivot-row` is clickable (`tabindex=0`, Enter/Space, `aria-expanded`),
  `.chev` marks it. Its detail is **more rows of the same table** (`tr.detail-line`,
  `data-group`, hidden until opened; 0.9rem, `--tint` background), never a nested table, so
  every amount sits in its own column: income under Income, bills under Expenses, nothing
  under Net. A detail line is `date + name` only: no category and no explanatory suffix such
  as "(paycheck)" (the column already says what it is). Money out uses `.outflow` with a real
  minus sign; a negative net uses `.negative`.
- **Add a record (all list pages: Income, Categories, Cards, Jobs):** a primary `+ Add <thing>`
  button at the top (`.toolbar`) opens an empty draft row (`tr.draft-row`) as the first table
  row. Fill it and press Enter or leave the row to save; leave it blank, or press Escape, to
  cancel. Never a separate "Add" card with its own form above the table. Required fields are
  all required; the server decides and a refused entry comes back with the row open, the typed
  value kept and `Problem: …` under it (`macros.html` `add_row` / `add_form`, `static/add-row.js`;
  Income has its own multi-field version in `income.js`). The empty-state text says
  "No <things> yet. Use Add <thing>."
- **Merchant cell:** 32px rounded icon (24px phone) + name; a missing icon is a blank
  `.icon-blank` placeholder, never a broken image.
- **Meter:** category share uses `<meter>` (8px, 4px radius, accent fill); never an inline
  width style.
- **Summary lists:** `dl.totals`, two columns (label left, right-aligned tabular value).

### Empty & helper states
`.empty` (subtle text) for "nothing yet"; `.hint` and `.note` for guidance; `.sr-only` for
text that is only for screen readers. Every control needs a visible label or `sr-only`
label, and tables of checkboxes have a "select all".

## 6. Do's and Don'ts

**Do**
- Use a colour token (`var(--…)`) for every colour, and check both themes.
- Reuse `.card`, `.btn*`, `.badge*`, `.field`, `table.data`, `.num` before writing CSS.
- Show state with colour **and** words/symbols.
- Use `outflow` only for an expense that is being subtracted from income (pay window, cash
  flow); everywhere else format an expense with `|dollars`.
- Test a new page at desktop, phone (≈375px) and dark mode, on fake data, never the real files.
- Put every state-changing action in a POST form with the CSRF macro.
- Keep scripts in `static/*.js`; render with Jinja escaping.

**Don't**
- No `style="…"`, inline `<script>`, `|safe` on data, web fonts, CDN assets, or icon fonts (CSP).
- No hardcoded hex/`rgb()`/`rgba()` in CSS or templates: add a token. (Only the four
  `rgba(127,127,127,…)`/`60,160,90` fallbacks above violate this today.)
- No new font sizes, radii or breakpoints outside the lists above.
- No shadows, gradients or z-index. The only modal is the merchant picture `<dialog>`; every
  other confirmation (delete) is a separate page.
- No per-period allowance or other features the owner has ruled out; no card-number fields.
- Don't use a browser-default control, or a separate form page just to rename something.
- Don't put a descriptive paragraph under a page heading.
- Don't use a class that has no CSS (`btn-plain`, `actions-stack`, `icon-field`,
  `expense-row`, `select-all`, `extra` are such today: either style them or remove them
  so a class always means something).
- Don't let one table's long text widen its columns: give every column except
  Description a width.
- Don't add a different way to create a record on a new list page; use the add-row pattern.
- Don't nest a table inside a table cell to show detail; add rows to the same table.
- Don't restyle by editing a template; change `style.css` once and every page follows.

## 7. Audit follow-ups

Applied (CSS only): `--hover` and `--tint` tokens replace the raw `rgba` fallbacks; radius
tokens; breakpoints are 640 / 900 / 1100 only; font sizes are 0.8 / 0.9 / 1.0 / 1.1 / 1.6rem
(plus `.strong` 1.15rem); `.field` and `.bulk-field` share one input rule; `.btn-plain` is
documented as the default `.btn` look; pivot rows have a focus ring (they were already
keyboard-reachable). Left as is: `.cell-input` (intentionally compact), and the classes
`select-all`, `expense-row`, `icon-field`, `actions-stack` (hooks for JS/tests, no styling).

## 8. Charts and data visuals

Charts are **server-drawn inline SVG** (`web/charts.py` works out the shapes with no Flask in it,
`templates/chart_macros.html` draws them, `static/charts.js` only shows tooltips). No chart library:
the CSP bans inline scripts and other sites, and plain SVG themes through CSS variables and is
testable. A chart **adds** to a page and never replaces its table: the table (or a `sr-only` table
inside the chart) carries every number for screen readers and tests.

**Pick the form by the job.** Money in and out per period -> **income up, expenses down from a zero line, net as a line on top** (Cash flow; never grouped side-by-side bars, which are hard to read over time). Magnitude per period -> columns. One whole split into parts -> donut (a single segmented bar was tried and rejected by the owner)
(only with the legend table beside it). Change over months -> columns (not a line: a month with no
paycheck must read as a gap). A single headline number -> a plain figure, not a chart.

**Colour is one fixed set, by slot.** `--series-1..8` in `style.css` (light and dark steps of the
same hues); marks use `.s1`-`.s8` (fill) and `.b1`-`.b8` (swatch background). `--series-0` is the
neutral grey for "Other". Rules:
- Slots are assigned in order and never cycled. A ninth series folds into "Other".
- **Colour follows the thing, never its rank or the month shown.** A category's slot is its A to Z
  place among *all* categories (`category_slots`), so it keeps its colour on every chart and month.
- Cash flow: Income = slot 1 (blue), Expenses = slot 2 (orange), Net = the text colour as a 2px line with **no markers**. Red stays reserved for
  overdue/negative text (the sign rule in section 2), so expense *bars* are orange, not red.
- Text never wears the series colour. Labels, values and legends use `--text` / `--subtle`; a small
  swatch carries identity.

**Marks.** Columns are at most 24px wide, square at the baseline and 4px rounded at the data end,
2px gap between neighbours, always from a zero baseline (never truncated). Gridlines are 1px
`--border`, solid, with $ tick labels in `--subtle` (full under $10,000, `$12K` above, one style per
axis). A zero value draws nothing. Donut: ring 62% hole, 2px gaps, the total in the middle, the legend
table beside or under it (the legend repeats the numbers; the ring never prints labels on its parts).

**Labels and legends.** Two or more series -> a legend above the plot (swatch + name). One series ->
no legend (the heading names it). Never print a number on every mark: the tooltip and the table carry
them. X labels are thinned automatically so none touch.

**Interaction.** Each column or ring part is a focusable target (`data-tip`, first `|` part is the
heading) wider than the mark itself; hover or keyboard focus shows a tooltip. Charts need no click.

**Text size.** An SVG scales with its box, so charts are drawn at about the page's width (1080 units) and axis text is 11px, which lands near 11px on a desktop screen. Never let a chart scale much past that: text that is bigger than the page's own makes the page look small. On a phone the chart keeps a 760px minimum inside `.chart-scroll` (it scrolls sideways) and axis text is bumped to 15 units so it still lands near 11px.


**Where charts live (so far).** Cash flow (income vs expenses per pay check or month), Dashboard
(spending by category donut), Income > Paychecks (take-home by month). New charts follow this section;
anything new that breaks a rule here needs the rule changed here first.

**Cash flow chart (the Monarch-style one).** One calendar year at a time (year chips in the card
header), twelve months, income up and expenses down from a zero line, net as a line. Wide bars
(up to 56px, the one exception to the 24px cap), 4px rounded data ends. **No legend** (owner's
choice: up is income, down is expenses). Months already over are pale (40% opacity), this month
and later are solid, and the net line is solid up to this month and dashed after it (a projection).
The pay-check/month table below keeps its own controls.
