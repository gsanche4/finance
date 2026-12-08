"""Geometry for the charts (no Flask in here).

Each function turns numbers into plain shapes (rectangles, arcs, labels) that a
template draws as inline SVG. Nothing here knows about colours: a shape carries
a `slot` (1 to 8) and the stylesheet decides which colour that is, so light and
dark mode stay in one place. See DESIGN.md "Charts".
"""

import math
from dataclasses import dataclass
from decimal import Decimal

# Marks (DESIGN.md "Charts"): thin, rounded at the data end, a 2px gap between neighbours.
MAX_BAR = 24
FLOW_BAR = 56            # the one chart with a single wide bar per month (Cash flow)
GAP = 2
CORNER = 4

OTHER_SLOT = 0          # the neutral grey that "everything else" folds into
MAX_SLOTS = 8


# ---- small helpers ---------------------------------------------------------------


def dollars_whole(value: Decimal | float) -> str:
    return f"${value:,.0f}"


def dollars_short(value: float) -> str:
    """$800 / $12K: full under 10,000, compact above, one style per axis."""
    if value < 10_000:
        return f"${value:,.0f}"
    thousands = value / 1000
    text = f"{thousands:.0f}" if thousands == int(thousands) else f"{thousands:.1f}"
    return f"${text}K"


def nice_ticks(top: float, wanted: int = 4) -> list[float]:
    """Round tick values from 0 up to or past `top` (0 / 500 / 1,000 ...)."""
    if top <= 0:
        return [0.0, 1.0]
    rough = top / wanted
    magnitude = 10 ** math.floor(math.log10(rough))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= rough)
    count = math.ceil(top / step)
    return [round(i * step, 6) for i in range(count + 1)]


def _rounded_bottom_bar(x: float, y: float, w: float, h: float) -> str:
    """A bar hanging from the baseline: square at the top, 4px round at the bottom."""
    r = min(CORNER, w / 2, h)
    return (
        f"M{x:.1f} {y:.1f}V{y + h - r:.1f}A{r:.1f} {r:.1f} 0 0 0 {x + r:.1f} {y + h:.1f}"
        f"H{x + w - r:.1f}A{r:.1f} {r:.1f} 0 0 0 {x + w:.1f} {y + h - r:.1f}V{y:.1f}Z"
    )


def _rounded_top_bar(x: float, y: float, w: float, h: float) -> str:
    """A bar standing on the baseline: square at the bottom, 4px round at the top."""
    r = min(CORNER, w / 2, h)
    return (
        f"M{x:.1f} {y + h:.1f}V{y + r:.1f}A{r:.1f} {r:.1f} 0 0 1 {x + r:.1f} {y:.1f}"
        f"H{x + w - r:.1f}A{r:.1f} {r:.1f} 0 0 1 {x + w:.1f} {y + r:.1f}V{y + h:.1f}Z"
    )


# ---- column chart ----------------------------------------------------------------


@dataclass(frozen=True)
class Series:
    name: str
    slot: int               # 1-8: which categorical colour


@dataclass(frozen=True)
class Column:
    """One position on the x axis (a month, a pay check) with a value per series."""

    label: str
    values: list[Decimal]
    tip: list[str]          # lines shown on hover


@dataclass(frozen=True)
class Bar:
    path: str
    slot: int
    pale: bool = False      # a month already over: drawn as a wash


@dataclass(frozen=True)
class Tick:
    y: float
    label: str


@dataclass(frozen=True)
class XLabel:
    x: float
    text: str


@dataclass(frozen=True)
class Hit:
    """The wide invisible target that carries a column's tooltip."""

    x: float
    y: float
    width: float
    height: float
    tip: str
    label: str


@dataclass(frozen=True)
class ColumnChart:
    width: int
    height: int
    plot_left: float
    plot_right: float
    baseline: float
    ticks: list[Tick]
    bars: list[Bar]
    x_labels: list[XLabel]
    hits: list[Hit]
    series: list[Series]
    columns: list[Column]


def column_chart(
    columns: list[Column],
    series: list[Series],
    width: int = 1080,
    height: int = 260,
) -> ColumnChart:
    """Columns grouped side by side, one bar per series, all from one zero baseline."""
    left, right, top, bottom = 60, 8, 12, 30
    plot_w = width - left - right
    plot_h = height - top - bottom
    baseline = top + plot_h

    biggest = max((float(v) for c in columns for v in c.values), default=0.0)
    ticks_values = nice_ticks(biggest)
    axis_top = ticks_values[-1]
    scale = plot_h / axis_top if axis_top else 0.0

    n = max(len(columns), 1)
    slot_w = plot_w / n
    count = len(series)
    bar_w = min(MAX_BAR, (slot_w * 0.72 - GAP * (count - 1)) / count)
    bar_w = max(bar_w, 2.0)
    group_w = bar_w * count + GAP * (count - 1)

    bars, hits = [], []
    for i, column in enumerate(columns):
        slot_x = left + i * slot_w
        start = slot_x + (slot_w - group_w) / 2
        for j, value in enumerate(column.values):
            h = float(value) * scale
            if h <= 0:
                continue                     # a zero draws nothing
            x = start + j * (bar_w + GAP)
            bars.append(Bar(_rounded_top_bar(x, baseline - h, bar_w, h), series[j].slot))
        hits.append(Hit(slot_x, top, slot_w, plot_h, "|".join(column.tip), column.label))

    # Show every k-th x label so neighbours never touch.
    longest = max((len(c.label) for c in columns), default=1)
    every = max(1, math.ceil((longest * 6.6 + 8) / slot_w))
    x_labels = [
        XLabel(left + i * slot_w + slot_w / 2, c.label)
        for i, c in enumerate(columns) if i % every == 0
    ]
    ticks = [
        Tick(baseline - value * scale, dollars_short(value)) for value in ticks_values
    ]
    return ColumnChart(
        width=width, height=height, plot_left=left, plot_right=width - right,
        baseline=baseline, ticks=ticks, bars=bars, x_labels=x_labels, hits=hits,
        series=series, columns=columns,
    )


# ---- cash flow: income up, expenses down, net line -----------------------------------


@dataclass(frozen=True)
class FlowColumn:
    """One period: money in, money out, and what to say on hover."""

    label: str
    income: Decimal
    expenses: Decimal
    tip: list[str]
    phase: str = "future"           # "past", "now" or "future" (against today)

    @property
    def net(self) -> Decimal:
        return self.income - self.expenses


@dataclass(frozen=True)
class FlowChart:
    width: int
    height: int
    plot_left: float
    plot_right: float
    zero_y: float
    label_y: float
    ticks: list[Tick]
    bars: list[Bar]
    net_path: str               # the part up to and including this period
    net_projected_path: str     # the rest, drawn dashed
    x_labels: list[XLabel]
    hits: list[Hit]
    columns: list[FlowColumn]


def _signed_dollars_short(value: float) -> str:
    return f"\u2212{dollars_short(-value)}" if value < 0 else dollars_short(value)


def flow_chart(columns: list[FlowColumn], width: int = 1080, height: int = 300) -> FlowChart:
    """Income stands up from a zero line, expenses hang down from it, net is a line.

    One column per period, so a period reads at a glance and the net line shows
    the trend over time. Everything shares one axis.
    """
    left, right, top, bottom = 68, 8, 12, 30
    plot_h = height - top - bottom
    most_in = max((float(c.income) for c in columns), default=0.0)
    most_out = max((float(c.expenses) for c in columns), default=0.0)

    base = nice_ticks(max(most_in, most_out), wanted=4)
    step = base[1] - base[0] if len(base) > 1 else 1.0
    up = math.ceil(most_in / step) if most_in > 0 else 0
    down = math.ceil(most_out / step) if most_out > 0 else 0
    if up + down == 0:
        up = 1
    scale = plot_h / ((up + down) * step)
    zero_y = top + up * step * scale

    def y_of(value: float) -> float:
        return zero_y - value * scale

    n = max(len(columns), 1)
    slot_w = (width - left - right) / n
    bar_w = max(min(FLOW_BAR, slot_w * 0.7), 2.0)     # wide, like Monarch's: one bar a month

    bars, hits, points = [], [], []
    for i, c in enumerate(columns):
        slot_x = left + i * slot_w
        cx = slot_x + slot_w / 2
        x = cx - bar_w / 2
        if c.income > 0:
            h = float(c.income) * scale
            bars.append(Bar(_rounded_top_bar(x, zero_y - h, bar_w, h), 1, c.phase == "past"))
        if c.expenses > 0:
            h = float(c.expenses) * scale
            bars.append(Bar(_rounded_bottom_bar(x, zero_y, bar_w, h), 2, c.phase == "past"))
        points.append((cx, y_of(float(c.net))))
        hits.append(Hit(slot_x, top, slot_w, plot_h, "|".join(c.tip), c.label))
    # Solid up to the current period, dashed after it (that part has not happened yet).
    last_real = max((i for i, c in enumerate(columns) if c.phase != "future"), default=-1)

    def line(pts):
        return "".join(f"{'M' if i == 0 else 'L'}{x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts))

    net_path = line(points[: last_real + 1]) if last_real >= 0 else ""
    net_projected = line(points[max(last_real, 0):]) if last_real < len(points) - 1 else ""

    longest = max((len(c.label) for c in columns), default=1)
    every = max(1, math.ceil((longest * 6.2 + 8) / slot_w))
    x_labels = [
        XLabel(left + i * slot_w + slot_w / 2, c.label)
        for i, c in enumerate(columns) if i % every == 0
    ]
    ticks = [
        Tick(y_of(k * step), _signed_dollars_short(k * step))
        for k in range(-down, up + 1)
    ]
    return FlowChart(
        width=width, height=height, plot_left=left, plot_right=width - right,
        zero_y=zero_y, label_y=height - bottom + 18, ticks=ticks, bars=bars,
        net_path=net_path, net_projected_path=net_projected, x_labels=x_labels, hits=hits, columns=columns,
    )


# ---- donut -----------------------------------------------------------------------


@dataclass(frozen=True)
class Slice:
    label: str
    value: Decimal
    slot: int               # 1-8, or OTHER_SLOT
    share: Decimal          # percent, one decimal


@dataclass(frozen=True)
class Arc:
    path: str
    slot: int
    tip: str
    label: str


@dataclass(frozen=True)
class Donut:
    size: int
    center: float
    arcs: list[Arc]


def _point(cx: float, cy: float, r: float, angle: float) -> tuple[float, float]:
    """Angle 0 is 12 o'clock, going clockwise."""
    return cx + r * math.sin(angle), cy - r * math.cos(angle)


def donut(slices: list[Slice], size: int = 200, hole: float = 0.62) -> Donut:
    """A ring with a 2px surface-coloured gap between its parts."""
    center = size / 2
    outer = size / 2 - 2
    inner = outer * hole
    total = sum((float(s.value) for s in slices), 0.0)
    arcs: list[Arc] = []
    if total <= 0:
        return Donut(size, center, arcs)

    angle = 0.0
    live = [s for s in slices if s.value > 0]
    for s in live:
        sweep = float(s.value) / total * 2 * math.pi
        tip = f"{s.label}|{dollars_whole(s.value)} · {s.share}%"
        if len(live) == 1:               # a whole ring cannot be one arc
            r_mid = (outer + inner) / 2
            path = (
                f"M{center} {center - outer}A{outer} {outer} 0 1 1 {center} {center + outer}"
                f"A{outer} {outer} 0 1 1 {center} {center - outer}Z"
                f"M{center} {center - inner}A{inner} {inner} 0 1 0 {center} {center + inner}"
                f"A{inner} {inner} 0 1 0 {center} {center - inner}Z"
            )
            arcs.append(Arc(path, s.slot, tip, s.label))
            break
        # 1px trimmed off each side of the part, measured at the middle of the ring.
        pad = (GAP / 2) / ((outer + inner) / 2)
        a0, a1 = angle + pad, angle + sweep - pad
        angle += sweep
        if a1 <= a0:
            continue
        large = 1 if a1 - a0 > math.pi else 0
        x0, y0 = _point(center, center, outer, a0)
        x1, y1 = _point(center, center, outer, a1)
        x2, y2 = _point(center, center, inner, a1)
        x3, y3 = _point(center, center, inner, a0)
        path = (
            f"M{x0:.2f} {y0:.2f}A{outer:.2f} {outer:.2f} 0 {large} 1 {x1:.2f} {y1:.2f}"
            f"L{x2:.2f} {y2:.2f}A{inner:.2f} {inner:.2f} 0 {large} 0 {x3:.2f} {y3:.2f}Z"
        )
        arcs.append(Arc(path, s.slot, tip, s.label))
    return Donut(size, center, arcs)


def category_slots(all_categories: list[str]) -> dict[str, int]:
    """A colour slot for each category, by A to Z position among *every* category.

    A category keeps its colour whatever month is shown or how big it is. Only the
    first eight A to Z get a colour; any others are drawn as "Other".
    """
    names = sorted({c.casefold() for c in all_categories})
    return {name: i + 1 for i, name in enumerate(names[:MAX_SLOTS])}


def category_slices(
    totals: list[tuple[str, Decimal, Decimal]], slots: dict[str, int]
) -> list[Slice]:
    """(name, total, share) rows -> slices; categories with no colour fold into Other."""
    slices: list[Slice] = []
    other_value, other_share = Decimal("0"), Decimal("0")
    for name, value, share in totals:
        slot = slots.get(name.casefold())
        if slot is None:
            other_value += value
            other_share += share
        else:
            slices.append(Slice(name, value, slot, share))
    if other_value > 0:
        slices.append(Slice("Other", other_value, OTHER_SLOT, other_share))
    return slices
