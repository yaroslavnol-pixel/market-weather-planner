# Design system — Phase 1, Part 2

Tokens: `src/styles.css`. Components: `src/components/ui/`. Only items listed here were created or restyled and verified by build, typecheck and tests.

## 1. Philosophy

Dark-first financial analytics terminal: precise, dense, readable. Flat surfaces separated by thin borders, small radii, a single restrained teal accent, color reserved for meaning. No gradients, glass, oversized decoration or gratuitous motion. The app is dark-only; `.dark` resolves to the same tokens.

## 2. Color tokens (oklch, `:root`)

| Group | Tokens → utilities |
|---|---|
| Backgrounds | `background`, `surface`, `surface-elevated`, `panel`, `card`, `popover`, `overlay` |
| Text | `foreground` (primary), `text-secondary`, `muted-foreground`, `text-disabled` |
| Interaction | `primary` (teal), `primary-hover`, `secondary`, `accent`, `hover`, `active`, `selected`/`selected-foreground`, `ring` |
| Borders | `border`, `border-subtle`, `border-strong`, `input` |
| Financial / status | `positive`, `negative`, `neutral`, `warning`, `info`, each status with `*-muted` background; `destructive` for destructive actions |
| Charts | `chart-1`…`chart-5` (for later phases) |

Use as `bg-surface`, `text-positive`, `border-border-strong`, etc. Never write raw hex/rgb or Tailwind palette colors in components.

## 3. Typography

System sans stack (Inter used only if installed locally; no web-font dependency), system mono.

| Utility | Use | Size / weight |
|---|---|---|
| `text-page-title` | page title | 24 / 600 |
| `text-section-title` | section | 18 / 600 |
| `text-subsection-title` | subsection | 15 / 600 |
| `text-card-title` | card title | 13 / 600 |
| `text-body` | body | 14 / 400 |
| `text-caption` | secondary text, helper, errors | 12 / 400 |
| `text-label` | form labels, badges | 12 / 500 |
| `text-meta` | uppercase metadata, table headers | 11 / 500, tracked |
| `text-value`, `text-value-lg` | financial values (tabular) | 16, 24 / 600 |
| `num` | tabular lining numerals anywhere | — |

Components: `Heading` (`level` page/section/subsection/card, optional `as`), `Text`, `Description`, `Meta` in `typography.tsx`.

## 4. Spacing and sizing

Tailwind 4 px scale. Conventions: dense content gap `gap-2`/`gap-3`; card padding `p-4`; section separation `gap-6`–`gap-8`. Control heights: `h-control-sm` 28 px (compact), `h-control` 36 px (standard), `h-control-lg` 44 px (large / touch).

## 5. Borders, radius, shadows

`--radius` 4 px; `rounded-xs` 2, `rounded-sm` 3, `rounded-md` 4, `rounded-lg` 6, `rounded-xl` 8. Borders 1 px: `border-subtle` dividers, `border` default, `border-strong` emphasis/hover. Shadows only on floating layers (`shadow-sm`…`shadow-lg`). Focus: 2 px `ring` outline, offset 2 px (global `:focus-visible`).

## 6. Component inventory

Restyled existing shadcn primitives (no duplicates created): **Button**, **Badge**, **Card**, **Input**, **Select** trigger, **Table**, **Dialog** (+ overlays of AlertDialog, Drawer, Sheet). Other primitives already present and themed through tokens: Tooltip, Separator, Tabs, Switch, Checkbox, Skeleton, DropdownMenu, Label, Form.

New: **Field** (`field.tsx`), **Heading/Text/Description/Meta** (`typography.tsx`), **Section** (`section.tsx`), `financialToneClass`/`financialToneSign` (`src/lib/financial-tone.ts`).

## 7. Variants and usage

- **Button** `variant`: `primary` (= `default`), `secondary`, `outline`, `ghost`, `destructive`, `link`. `size`: `sm`, `md` (= `default`), `lg`, `icon`, `icon-sm`. `loading` shows a spinner, sets `aria-busy` and disables. Icon-only buttons need `aria-label`.
- **Input / Select**: style `aria-invalid` with a negative border. Wrap in **Field** for label, unit, helper and error; Field wires `id`, `aria-invalid`, `aria-describedby`. With react-hook-form pass `fieldState.error?.message` as `error`. Numeric inputs: `<Input inputMode="decimal" className="num text-right" />`.
- **Card** `variant`: `default`, `elevated`, `subtle`. Panel = `Card variant="subtle"`.
- **Section**: `title`, `description`, `actions`.
- **Badge** `variant`: `neutral`, `success`, `warning`, `error`, `info` (+ `default`, `outline`). Use sparingly, always with text.
- **Table**: dense rows, subtle dividers, horizontal scroll wrapper, tabular numerals. Mark numeric cells `data-numeric="true"` on `TableHead`/`TableCell` for right alignment.

## 8. Accessibility

Visible focus on all controls; keyboard support from Radix primitives; labels via Field or `aria-label`; errors announced (`role="alert"`) and linked via `aria-describedby`; `prefers-reduced-motion` disables animation/transition globally. Text tokens target WCAG AA on `background`/`surface` (foreground ≈ 0.94 L, muted ≈ 0.68 L on ≈ 0.18 L).

## 9. Responsive

Tailwind default breakpoints (`sm` 640, `md` 768, `lg` 1024, `xl` 1280). Inputs are `w-full min-w-0`; dialogs fit `100% − 2rem` width and `100dvh − 2rem` height with scroll; tables scroll horizontally; header rows use `grid-cols-[minmax(0,1fr)_auto]`.

## 10. Financial conventions (for later phases)

- Positive: `text-positive` + explicit `+`. Negative: `text-negative` + `−` (U+2212). Neutral: `text-neutral`. Color is never the only signal.
- Direction comes from backend values; `financial-tone.ts` maps a given tone to classes and signs and computes nothing.
- Every amount shows its currency code (`USD` / `UAH`); never mix both in one value. Percentages carry `%` and are styled as values, never formatted like currency.
- Use `num` / `text-value*` so figures align.
