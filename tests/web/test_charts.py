import re
import unittest
from decimal import Decimal

from budget_planner.web.charts import (
    OTHER_SLOT,
    Column,
    FlowColumn,
    Series,
    category_slices,
    category_slots,
    column_chart,
    dollars_short,
    donut,
    flow_chart,
    nice_ticks,
    Slice,
)

D = Decimal


def _column(label, *values):
    return Column(label, [D(v) for v in values], [label])


class TestNiceTicks(unittest.TestCase):
    def test_ticks_are_round_numbers_from_zero_to_past_the_top(self):
        self.assertEqual(nice_ticks(1200), [0, 500, 1000, 1500])

    def test_a_small_top_still_gives_ticks(self):
        self.assertEqual(nice_ticks(0), [0.0, 1.0])
        self.assertEqual(nice_ticks(7)[0], 0)
        self.assertGreaterEqual(nice_ticks(7)[-1], 7)

    def test_dollar_labels_are_full_under_ten_thousand_and_compact_above(self):
        self.assertEqual(dollars_short(800), "$800")
        self.assertEqual(dollars_short(9500), "$9,500")
        self.assertEqual(dollars_short(12000), "$12K")
        self.assertEqual(dollars_short(12500), "$12.5K")


class TestColumnChart(unittest.TestCase):
    SERIES = [Series("Income", 1), Series("Expenses", 2)]

    def test_each_nonzero_value_is_one_bar_in_its_series_colour(self):
        chart = column_chart([_column("A", 100, 50), _column("B", 0, 25)], self.SERIES)

        self.assertEqual([b.slot for b in chart.bars], [1, 2, 2])      # B's zero draws nothing

    def test_every_column_gets_a_hover_target_with_its_text(self):
        chart = column_chart([_column("A", 1, 2), _column("B", 3, 4)], self.SERIES)

        self.assertEqual([h.tip for h in chart.hits], ["A", "B"])

    def test_bars_stand_on_one_baseline_and_the_tallest_fits_the_top_tick(self):
        chart = column_chart([_column("A", 100, 40)], self.SERIES)
        bottoms = {float(re.match(r"M[\d.]+ ([\d.]+)", b.path).group(1)) for b in chart.bars}

        self.assertEqual(bottoms, {round(chart.baseline, 1)})
        self.assertLessEqual(chart.ticks[-1].y, chart.ticks[0].y)

    def test_a_bar_is_never_thicker_than_24_pixels(self):
        chart = column_chart([_column("A", 5, 5)], self.SERIES)
        widths = [float(m) for b in chart.bars for m in [re.search(r"H([\d.]+)A", b.path).group(1)]]
        left = [float(re.match(r"M([\d.]+)", b.path).group(1)) for b in chart.bars]

        for l, h in zip(left, widths):
            self.assertLessEqual(h - l + 4, 24.01)      # H stops 4px (the corner) short of the right edge

    def test_crowded_labels_are_thinned_so_they_never_touch(self):
        columns = [_column(f"11/{day:02d}", 1, 1) for day in range(1, 27)]

        chart = column_chart(columns, self.SERIES, width=720)

        self.assertLess(len(chart.x_labels), 26)
        self.assertEqual(chart.x_labels[0].text, "11/01")

    def test_no_data_draws_no_bars(self):
        chart = column_chart([_column("A", 0, 0)], self.SERIES)

        self.assertEqual(chart.bars, [])


class TestDonut(unittest.TestCase):
    def _slice(self, label, value, slot):
        return Slice(label, D(value), slot, D("0"))

    def test_each_part_is_one_arc_with_its_colour_and_text(self):
        ring = donut([self._slice("A", 60, 1), self._slice("B", 40, 2)])

        self.assertEqual([a.slot for a in ring.arcs], [1, 2])
        self.assertTrue(ring.arcs[0].tip.startswith("A|$60"))

    def test_one_part_alone_is_a_whole_ring(self):
        ring = donut([self._slice("A", 100, 1)])

        self.assertEqual(len(ring.arcs), 1)

    def test_nothing_to_draw_gives_no_arcs(self):
        self.assertEqual(donut([self._slice("A", 0, 1)]).arcs, [])


class TestCategoryColours(unittest.TestCase):
    def test_a_category_keeps_its_colour_by_its_a_to_z_place_among_all_of_them(self):
        slots = category_slots(["Utility", "loan", "Health", "utility"])

        self.assertEqual(slots, {"health": 1, "loan": 2, "utility": 3})

    def test_only_eight_get_a_colour_and_the_rest_fold_into_other(self):
        names = [f"cat{i}" for i in range(10)]
        slots = category_slots(names)
        rows = [(n, D("10"), D("10")) for n in names]

        slices = category_slices(rows, slots)

        self.assertEqual(len(slots), 8)
        self.assertEqual(slices[-1].label, "Other")
        self.assertEqual(slices[-1].slot, OTHER_SLOT)
        self.assertEqual(slices[-1].value, D("20"))


def _flow(label, income, expenses):
    return FlowColumn(label, D(income), D(expenses), [label])


class TestFlowChart(unittest.TestCase):
    def test_income_stands_above_the_zero_line_and_expenses_hang_below_it(self):
        chart = flow_chart([_flow("A", 1000, 400)])
        up, down = chart.bars

        self.assertEqual(up.slot, 1)
        self.assertEqual(down.slot, 2)
        self.assertTrue(up.path.startswith(f"M{up.path[1:].split()[0]} {chart.zero_y:.1f}"))   # grows from zero
        self.assertTrue(down.path.endswith("Z"))

    def test_the_net_line_is_solid_up_to_now_and_dashed_after_it(self):
        past, now, later = _flow("A", 1000, 400), _flow("B", 500, 600), _flow("C", 800, 100)
        chart = flow_chart([
            FlowColumn(past.label, past.income, past.expenses, past.tip, "past"),
            FlowColumn(now.label, now.income, now.expenses, now.tip, "now"),
            FlowColumn(later.label, later.income, later.expenses, later.tip, "future"),
        ])

        self.assertEqual(chart.net_path.count("L"), 1)              # two points: past and now
        self.assertTrue(chart.net_projected_path.startswith("M"))   # starts where the solid part ends
        self.assertEqual(chart.net_projected_path.count("L"), 1)

    def test_a_year_that_is_all_future_has_only_a_dashed_line(self):
        chart = flow_chart([_flow("A", 1000, 400), _flow("B", 500, 600)])

        self.assertEqual(chart.net_path, "")
        self.assertEqual(chart.net_projected_path.count("L"), 1)

    def test_months_already_over_are_pale(self):
        chart = flow_chart([
            FlowColumn("A", D(10), D(5), ["A"], "past"), FlowColumn("B", D(10), D(5), ["B"], "now"),
        ])

        self.assertEqual([b.pale for b in chart.bars], [True, True, False, False])

    def test_the_axis_has_a_zero_tick_and_negative_ticks_use_a_real_minus(self):
        chart = flow_chart([_flow("A", 1000, 400)])
        labels = [t.label for t in chart.ticks]

        self.assertIn("$0", labels)
        self.assertTrue(any(label.startswith("\u2212$") for label in labels))

    def test_an_expense_only_column_has_no_income_bar(self):
        chart = flow_chart([_flow("Overdue", 0, 66)])

        self.assertEqual([b.slot for b in chart.bars], [2])

