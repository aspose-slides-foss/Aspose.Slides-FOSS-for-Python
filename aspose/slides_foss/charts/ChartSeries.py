from __future__ import annotations
from typing import TYPE_CHECKING, Any

import lxml.etree as ET

from .._internal.pptx.constants import NS
from .ChartDataPointCollection import ChartDataPointCollection
from .ChartType import ChartType
from .TrendlineCollection import TrendlineCollection
from .IChartSeries import IChartSeries

if TYPE_CHECKING:
    from .ChartSeriesGroup import ChartSeriesGroup
    from .StringChartValue import StringChartValue
    from .ErrorBarsFormat import ErrorBarsFormat
    from .DataLabelCollection import DataLabelCollection
    from .Marker import Marker
    from .IChartDataPointCollection import IChartDataPointCollection
    from .IChartSeriesGroup import IChartSeriesGroup
    from .IDataLabelCollection import IDataLabelCollection
    from .IErrorBarsFormat import IErrorBarsFormat
    from .IFormat import IFormat
    from .IMarker import IMarker
    from .IStringChartValue import IStringChartValue
    from .ITrendlineCollection import ITrendlineCollection


class ChartSeries(IChartSeries):
    """Represents a chart series."""

    _type: ChartType
    _marker_elem: ET._Element | None
    _value_from_cell_cells: dict[int, Any] | None

    @property
    def name(self) -> IStringChartValue:
        return self._name

    @property
    def data_points(self) -> IChartDataPointCollection:
        return self._data_points

    @property
    def type(self) -> ChartType:
        return self._type

    @type.setter
    def type(self, value: ChartType):
        old = self._type
        self._type = value
        self._apply_type_defaults(old)

    @property
    def order(self) -> int:
        return self._order

    @order.setter
    def order(self, value: int):
        self._order = value

    @property
    def parent_series_group(self) -> IChartSeriesGroup:
        if self._chart_data is not None:
            if self._parent_series_group is None or self._chart_data._series_groups_dirty:
                # Trigger lazy rebuild of series groups which sets the back-link
                _ = self._chart_data.series_groups
        return self._parent_series_group

    @property
    def overlap(self) -> int:
        return self.parent_series_group.overlap

    @property
    def gap_width(self) -> int:
        return self.parent_series_group.gap_width

    @property
    def gap_depth(self) -> int:
        return self.parent_series_group.gap_depth

    @property
    def first_slice_angle(self) -> int:
        return self.parent_series_group.first_slice_angle

    @property
    def doughnut_hole_size(self) -> int:
        return self.parent_series_group.doughnut_hole_size

    @property
    def is_color_varied(self) -> bool:
        return self.parent_series_group.is_color_varied

    @property
    def has_series_lines(self) -> bool:
        return self.parent_series_group.has_series_lines

    @property
    def second_pie_size(self) -> int:
        return self.parent_series_group.second_pie_size

    @property
    def bubble_size_scale(self) -> int:
        return self.parent_series_group.bubble_size_scale

    @property
    def bubble_size_representation(self):
        return self.parent_series_group.bubble_size_representation

    @property
    def pie_split_position(self) -> float:
        return self.parent_series_group.pie_split_position

    @property
    def pie_split_by(self):
        return self.parent_series_group.pie_split_by

    @property
    def plot_on_second_axis(self) -> bool:
        grp = self.parent_series_group
        if grp is not None:
            return grp.plot_on_second_axis
        return False

    @plot_on_second_axis.setter
    def plot_on_second_axis(self, value: bool):
        if self.plot_on_second_axis == value:
            return
        if self._chart_data is None:
            return
        self._chart_data._move_series_to_axis(self, value)

    @property
    def trend_lines(self) -> ITrendlineCollection:
        return self._trend_lines

    @property
    def error_bars_x_format(self) -> IErrorBarsFormat | None:
        """ErrorBars with X direction. Available for scatter and bubble series."""
        return self._error_bars_x

    @property
    def error_bars_y_format(self) -> IErrorBarsFormat | None:
        """ErrorBars with Y direction. Available for area, bar, line, scatter, bubble series."""
        return self._error_bars_y

    @property
    def marker(self) -> 'IMarker':
        """Series marker (applies to all data points unless overridden). Read-only."""
        from .Marker import Marker
        chart_part = getattr(self._chart_data, '_chart_part', None) if self._chart_data else None
        m = Marker()
        m._init_internal(self, chart_part, point_index=None)
        return m

    @property
    def format(self) -> IFormat:
        """Returns the format of a series: its fill, outline, effects and 3-D
        format. Read-only ."""
        from .Format import Format
        chart_part = getattr(self._chart_data, '_chart_part', None) if self._chart_data else None
        fmt = Format()
        fmt._init_internal(None, chart_part, self._get_or_create_sp_pr)
        return fmt

    def _apply_type_defaults(self, old_type) -> None:
        """Write what the series' type says about each series, as the type
        changes from ``old_type``: no markers for a line, scatter or radar
        type without them, and no line for a scatter type with markers only.
        Called when the API creates or retypes a series; a loaded series
        keeps what its file gives it."""
        self._apply_marker_default(old_type)
        self._apply_line_default(old_type)

    def _apply_marker_default(self, old_type) -> None:
        """A series of a type without markers gets <c:symbol val="none"/>,
        and loses it when its type changes to one with markers."""
        from .._internal.pptx.chart_mappings import NO_MARKER_TYPES
        was = getattr(old_type, 'value', old_type) in NO_MARKER_TYPES
        now = getattr(self._type, 'value', self._type) in NO_MARKER_TYPES
        if was == now:
            return
        marker = self._marker_elem
        symbol = marker.find(f'{NS.C}symbol') if marker is not None else None
        if now:
            if marker is None:
                marker = self._marker_elem = ET.Element(f'{NS.C}marker')
            if symbol is None:
                symbol = ET.Element(f'{NS.C}symbol')
                marker.insert(0, symbol)
            symbol.set('val', 'none')
        elif marker is not None and symbol is not None and symbol.get('val') == 'none':
            marker.remove(symbol)

    def _apply_line_default(self, old_type) -> None:
        """A scatter chart with markers only draws no line between its points:
        a series that becomes one gets a line with no fill, and one that
        stops being one loses it."""
        markers_only = ChartType.SCATTER_WITH_MARKERS
        if (self._type == markers_only) == (old_type == markers_only):
            return
        fills = tuple(f'{NS.A}{tag}' for tag in ('noFill', 'solidFill', 'gradFill', 'pattFill'))
        if self._type == markers_only:
            sp_pr = self._get_or_create_sp_pr()
            ln = sp_pr.find(f'{NS.A}ln')
            if ln is None:
                # <a:ln> follows the transform, geometry and fill of <c:spPr>
                before = (f'{NS.A}xfrm', f'{NS.A}custGeom', f'{NS.A}prstGeom', f'{NS.A}blipFill',
                          f'{NS.A}grpFill') + fills
                at = max((i + 1 for i, child in enumerate(sp_pr) if child.tag in before), default=0)
                ln = ET.Element(f'{NS.A}ln')
                sp_pr.insert(at, ln)
            for fill in [child for child in ln if child.tag in fills]:
                ln.remove(fill)
            ln.insert(0, ET.Element(f'{NS.A}noFill'))
        elif self._sp_pr_elem is not None:
            ln = self._sp_pr_elem.find(f'{NS.A}ln')
            no_fill = ln.find(f'{NS.A}noFill') if ln is not None else None
            if no_fill is not None:
                ln.remove(no_fill)

    def _get_or_create_sp_pr(self):
        """The series' <c:spPr>, kept here across save rebuilds of <c:ser>."""
        if self._sp_pr_elem is None:
            self._sp_pr_elem = ET.Element(f'{NS.C}spPr')
        return self._sp_pr_elem

    @property
    def labels(self) -> IDataLabelCollection:
        """Returns the data labels of this series. Read-only."""
        if self._data_labels is None:
            from .DataLabelCollection import DataLabelCollection
            chart_part = None
            if self._chart_data is not None:
                chart_part = getattr(self._chart_data, '_chart_part', None)
            dlc = DataLabelCollection()
            dlc._init_internal(parent_series=self, chart_part=chart_part)
            self._data_labels = dlc
        return self._data_labels

    def _drop_points_from(self, count: int) -> None:
        """Forget the formats and labels of points from ``count`` on, which
        the series no longer has."""
        for index in [i for i in self._dpt_elems if i >= count]:
            del self._dpt_elems[index]
        if self._dlbls_elem is not None:
            for dlbl in self._dlbls_elem.findall(f'{NS.C}dLbl'):
                idx = dlbl.find(f'{NS.C}idx')
                try:
                    stale = idx is not None and int(idx.get('val', '0')) >= count
                except ValueError:
                    stale = False
                if stale:
                    self._dlbls_elem.remove(dlbl)
        if self._value_from_cell_cells:
            for index in [i for i in self._value_from_cell_cells if i >= count]:
                del self._value_from_cell_cells[index]

    def _init_internal(self, name: 'StringChartValue', chart_type: 'ChartType',
                       order: int = 0):
        self._name = name
        self._type = chart_type
        self._order = order
        self._parent_series_group = None
        self._chart_data = None  # set by ChartSeriesCollection
        self._data_points = ChartDataPointCollection()
        self._data_points._init_internal(parent_series=self)
        self._trend_lines = TrendlineCollection()
        self._trend_lines._init_internal(chart_part=None)
        self._error_bars_x = None
        self._error_bars_y = None
        self._init_error_bars_for_type(chart_type)
        # Series format <c:spPr>, preserved across save rebuilds.
        self._sp_pr_elem = None
        # A loaded line series' <c:smooth val>, kept across save rebuilds.
        self._smooth_val = None
        # Data labels state: <c:dLbls> element preserved across save rebuilds.
        self._dlbls_elem = None
        self._data_labels = None
        # Marker state preserved across save rebuilds:
        #   _marker_elem — series-level <c:marker>
        #   _dpt_elems   — per-point {index: <c:dPt>} (dPt may carry marker,
        #                  invertIfNegative, spPr, bubble3D, etc.)
        self._marker_elem = None
        self._dpt_elems: dict[int, object] = {}
        # Per-point "value from cell" mapping: {point_index: ChartDataCell}.
        # Emitted as a single <c15:datalabelsRange> at the <c:ser>/extLst level.
        self._value_from_cell_cells = None

    def _init_error_bars_for_type(self, chart_type):
        """Create error bar format objects based on chart type capabilities."""
        from .ErrorBarsFormat import ErrorBarsFormat
        ct = chart_type.value if hasattr(chart_type, 'value') else str(chart_type)
        has_x, has_y = _error_bar_support(ct)
        if has_x:
            self._error_bars_x = ErrorBarsFormat()
            self._error_bars_x._init_internal('x')
        if has_y:
            self._error_bars_y = ErrorBarsFormat()
            self._error_bars_y._init_internal('y')


# Chart types that support X error bars (scatter/bubble families)
_X_ERROR_BAR_TYPES = frozenset({
    'ScatterWithMarkers', 'ScatterWithSmoothLines', 'ScatterWithSmoothLinesAndMarkers',
    'ScatterWithStraightLines', 'ScatterWithStraightLinesAndMarkers',
    'Bubble', 'BubbleWith3DEffect',
})

# Chart types that support Y error bars (most category-based + scatter/bubble)
_NO_Y_ERROR_BAR_TYPES = frozenset({
    'Pie', 'ExplodedPie', 'Pie3D', 'ExplodedPie3D', 'PieOfPie', 'BarOfPie',
    'Doughnut', 'ExplodedDoughnut',
})


def _error_bar_support(chart_type_value: str) -> tuple[bool, bool]:
    """Return (has_x, has_y) for a given chart type value string."""
    has_x = chart_type_value in _X_ERROR_BAR_TYPES
    has_y = chart_type_value not in _NO_Y_ERROR_BAR_TYPES
    return has_x, has_y
