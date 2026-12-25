from __future__ import annotations
import re
from typing import TYPE_CHECKING, Any

from .ChartDataWorkbook import ChartDataWorkbook
from .ChartSeriesCollection import ChartSeriesCollection
from .ChartCategoryCollection import ChartCategoryCollection
from .ChartSeriesGroupCollection import ChartSeriesGroupCollection
from .ChartDataSourceType import ChartDataSourceType
from .IChartData import IChartData

if TYPE_CHECKING:
    from .._internal.pptx.chart_part import ChartPart
    from .IChartCategoryCollection import IChartCategoryCollection
    from .IChartDataWorkbook import IChartDataWorkbook
    from .IChartSeriesCollection import IChartSeriesCollection
    from .IChartSeriesGroupCollection import IChartSeriesGroupCollection


# Sheet!A1:B2, the sheet name quoted ('My sheet'!A1) or not, each cell with
# or without $ signs; one cell (Sheet!A1) is a range too.
_RANGE_RE = re.compile(
    r"^(?:'((?:[^']|'')+)'|([^'!]+))!"
    r"\$?([A-Za-z]{1,3})\$?([0-9]+)(?::\$?([A-Za-z]{1,3})\$?([0-9]+))?$")


def _column_index(letters: str) -> int:
    index = 0
    for ch in letters.upper():
        index = index * 26 + (ord(ch) - ord('A') + 1)
    return index - 1


def _column_letters(index: int) -> str:
    letters = ''
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(ord('A') + rest) + letters
    return letters


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_text(value) -> bool:
    return isinstance(value, str) and value != ''


def _is_header(cells: list) -> bool:
    """Whether a row (or column) of the range names the others: it holds
    text, and no number past its first cell, the corner the two share."""
    return any(_is_text(v) for v in cells) and not any(_is_number(v) for v in cells[1:])


def _deep_copy_elem(elem):
    """Deep copy an lxml element (without parent)."""
    import copy
    return copy.deepcopy(elem)


class ChartData(IChartData):
    """Represents data used for chart plotting."""

    _chart: Any  # the Chart this data belongs to, set by the chart

    @property
    def chart_data_workbook(self) -> IChartDataWorkbook:
        return self._workbook

    @property
    def series(self) -> IChartSeriesCollection:
        return self._series

    @property
    def categories(self) -> IChartCategoryCollection:
        return self._categories

    @property
    def series_groups(self) -> IChartSeriesGroupCollection:
        if self._series_groups_dirty:
            self._rebuild_series_groups()
        return self._series_groups

    @property
    def data_source_type(self) -> ChartDataSourceType:
        return ChartDataSourceType.INTERNAL_WORKBOOK

    def get_range(self) -> str:
        """The workbook range the chart's data comes from, such as
        ``Sheet1!$A$1:$D$5``: the cells of its categories, series names and
        values. Empty if no series or category is read from the workbook."""
        cells = []
        for category in self._categories:
            if category.as_cell is not None:
                cells.append(category.as_cell)
        for series in self._series:
            cells.extend(series.name._cells)
            for point in series.data_points:
                for value in (point.value, point.x_value, point.y_value, point.bubble_size):
                    cell = getattr(value, '_cell', None)
                    if cell is not None:
                        cells.append(cell)
        if not cells:
            return ''
        sheet = cells[0].chart_data_worksheet.name
        cells = [c for c in cells if c._worksheet_index == cells[0]._worksheet_index]
        top, left = min(c.row for c in cells), min(c.column for c in cells)
        bottom, right = max(c.row for c in cells), max(c.column for c in cells)
        return '%s!$%s$%d:$%s$%d' % (sheet, _column_letters(left), top + 1,
                                      _column_letters(right), bottom + 1)

    def set_range(self, formula: str) -> None:
        """Rebuild the chart's series and categories from a range of its
        workbook, such as ``Sheet1!$A$1:$C$5``.

        Each column of the range is a series. Its first row names the series
        when it holds text and no numbers; its first column holds the
        categories when it holds text and no numbers below the first row.
        In a scatter or bubble chart the first column holds every series' X
        values instead, and a bubble series takes its sizes from the column
        after its Y values. The chart's existing series take the new columns
        in order, keeping their type and format; a series added for an extra
        column takes the type of the last one, and series left without a
        column are removed.
        """
        if not isinstance(formula, str):
            raise TypeError('formula must be a str, not %s' % type(formula).__name__)
        match = _RANGE_RE.match(formula)
        if match is None:
            raise ValueError('Formula has incorrect format: %r; expected a range such as '
                             "Sheet1!$A$1:$C$5" % formula)
        quoted, plain, c1, r1, c2, r2 = match.groups()
        sheet = quoted.replace("''", "'") if quoted is not None else plain
        top, left = int(r1) - 1, _column_index(c1)
        bottom, right = (int(r2) - 1, _column_index(c2)) if c2 is not None else (top, left)
        if top < 0 or bottom < 0:
            raise ValueError('Formula has incorrect format: %r; rows start at 1' % formula)
        names = self._chart_part.get_xlsx().get_sheet_names()
        if sheet not in names:
            raise RuntimeError('Numeric data not found: the workbook has no worksheet %r' % sheet)
        if bottom < top or right < left:
            raise RuntimeError('Numeric data not found: range %r ends before it starts' % formula)
        sheet_index = names.index(sheet)
        workbook = self._workbook

        def cell(row, column):
            return workbook._make_cell(sheet_index, row, column)

        grid = [[workbook._read_cell(sheet_index, r, c) for c in range(left, right + 1)]
                for r in range(top, bottom + 1)]
        if len(self._series):
            series_type = self._series[len(self._series) - 1].type
        else:
            series_type = self._chart.type
        from .._internal.pptx.chart_mappings import get_chart_type_info
        info = get_chart_type_info(series_type.value)
        family = info[3] if info else 'bar'
        is_xy = family in ('scatter', 'bubble')

        has_names = _is_header(grid[0])
        first_column = [row[0] for row in grid]
        has_categories = not is_xy and _is_header(first_column)
        first_row = top + 1 if has_names else top
        rows = range(first_row, bottom + 1)
        if is_xy:
            x_column = left
            y_columns = list(range(left + 1, right + 1)) or [left]
            if family == 'bubble':
                y_columns = y_columns[::2]
        else:
            x_column = None
            y_columns = list(range(left + 1 if has_categories else left, right + 1))
        if not any(_is_number(grid[r - top][c - left]) for r in rows for c in y_columns):
            raise RuntimeError('Numeric data not found in %r' % formula)

        from .StringChartValue import StringChartValue
        from .DataSourceType import DataSourceType

        self._categories.clear()
        if has_categories:
            for r in rows:
                self._categories.add(cell(r, left))

        while len(self._series) > len(y_columns):
            self._series.remove_at(len(self._series) - 1)
        for i, column in enumerate(y_columns):
            name = StringChartValue()
            if has_names:
                name._init_internal(DataSourceType.WORKSHEET, cells=[cell(top, column)])
            else:
                name._init_internal(DataSourceType.STRING_LITERALS)
            if i < len(self._series):
                series = self._series[i]
                series._name = name
            else:
                series = self._series._add_series(name, series_type)
            points = series.data_points
            points.clear()
            for r in rows:
                if family == 'bubble':
                    points.add_data_point_for_bubble_series(
                        cell(r, x_column), cell(r, column), cell(r, column + 1))
                elif is_xy:
                    points.add_data_point_for_scatter_series(cell(r, x_column), cell(r, column))
                else:
                    points.add_data_point_for_bar_series(cell(r, column))
            series._drop_points_from(len(rows))
        self._invalidate_series_groups()

    def write_workbook_stream(self, ms: Any) -> None:
        """Replace the chart's embedded workbook with the one a stream holds,
        such as an ``io.BytesIO`` or a file opened in binary mode, read from
        its start. Series and categories read from the workbook see its cells
        at once; set_range binds the chart to a range of it. None changes
        nothing."""
        if ms is None:
            return
        if not hasattr(ms, 'read'):
            raise TypeError("can't read a workbook from %s; pass a binary stream such as io.BytesIO"
                            % type(ms).__name__)
        if hasattr(ms, 'seek'):
            ms.seek(0)
        data = ms.read()
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError('the stream must be opened in binary mode')
        from .._internal.xlsx.xlsx_package import XlsxPackage
        try:
            xlsx = XlsxPackage.from_bytes(bytes(data))
            if not xlsx.get_sheet_names():
                raise ValueError('no worksheets')
        except Exception as error:
            raise ValueError('The stream does not hold an Excel workbook') from error
        self._chart_part._xlsx = xlsx
        self._chart_part.mark_xlsx_dirty()

    def _invalidate_series_groups(self):
        """Mark series groups as needing rebuild."""
        self._series_groups_dirty = True

    def _rebuild_series_groups(self):
        """Build or refresh ChartSeriesGroup objects from plot area XML.

        Each chart-type element (e.g. <c:barChart>) in the plot area becomes
        one group.  Existing group objects are reused (preserving identity)
        and only their series lists are refreshed.
        """
        from .._internal.pptx.constants import NS
        from .._internal.pptx.chart_mappings import (
            get_combinable_group, detect_chart_type_from_xml,
        )
        from .._internal.pptx.chart_part import PRIMARY_AX_IDS
        from .ChartSeriesGroup import ChartSeriesGroup
        from .CombinableSeriesTypesGroup import CombinableSeriesTypesGroup

        C = NS.C
        plot_area = self._chart_part.get_plot_area()
        if plot_area is None:
            self._series_groups = ChartSeriesGroupCollection()
            self._series_groups._init_internal([])
            self._series_groups_dirty = False
            return

        # Index existing groups by their XML element for reuse
        existing = {id(g._ct_elem): g for g in self._series_groups}

        # Collect chart-type elements (skip layout, axes, spPr, dTable)
        skip_local = {'layout', 'catAx', 'valAx', 'dateAx', 'serAx', 'spPr', 'dTable'}
        ct_elements = []
        for child in plot_area:
            local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            if local not in skip_local:
                ct_elements.append(child)

        # order → series lookup
        order_to_series = {}
        for s in self._series:
            order_to_series[s.order] = s

        # Collect all orders that have <c:ser> elements in ANY chart-type element,
        # so we don't accidentally grab them in the "newly added" pass.
        xml_assigned_orders = set()
        for ct_elem in ct_elements:
            for ser_elem in ct_elem.findall(f'{C}ser'):
                order_elem = ser_elem.find(f'{C}order')
                if order_elem is not None:
                    xml_assigned_orders.add(int(order_elem.get('val', '-1')))

        assigned_series = set()
        groups = []

        for ct_elem in ct_elements:
            local_tag = ct_elem.tag.split('}')[-1] if '}' in ct_elem.tag else ct_elem.tag

            attrs = {}
            for sub in ct_elem:
                sub_local = sub.tag.split('}')[-1] if '}' in sub.tag else sub.tag
                val = sub.get('val')
                if val is not None and sub_local not in ('ser', 'axId'):
                    attrs[sub_local] = val

            ct_val = detect_chart_type_from_xml(local_tag, attrs)
            comb_name = get_combinable_group(ct_val) if ct_val else None
            try:
                comb_type = CombinableSeriesTypesGroup[comb_name] if comb_name else CombinableSeriesTypesGroup.BAR_CHART_VERT_CLUSTERED
            except KeyError:
                comb_type = CombinableSeriesTypesGroup.BAR_CHART_VERT_CLUSTERED

            # Detect if this group plots on secondary axis
            ax_id_elems = ct_elem.findall(f'{C}axId')
            ax_ids = {e.get('val') for e in ax_id_elems if e.get('val')}
            on_second_axis = bool(ax_ids) and not ax_ids.issubset(PRIMARY_AX_IDS)

            # Collect series for this group
            ser_elems = ct_elem.findall(f'{C}ser')
            group_series = []
            for ser_elem in ser_elems:
                order_elem = ser_elem.find(f'{C}order')
                if order_elem is not None:
                    order = int(order_elem.get('val', '0'))
                    s = order_to_series.get(order)
                    if s is not None:
                        group_series.append(s)
                        assigned_series.add(id(s))

            # Pick up truly new series (no XML element anywhere) matching
            # this group's combinable type.
            for s in self._series:
                if id(s) in assigned_series:
                    continue
                if s.order in xml_assigned_orders:
                    continue  # has XML in another group — don't steal it
                s_comb_name = get_combinable_group(s.type.value if hasattr(s.type, 'value') else str(s.type))
                try:
                    s_comb = CombinableSeriesTypesGroup[s_comb_name] if s_comb_name else None
                except KeyError:
                    s_comb = None
                if s_comb == comb_type:
                    group_series.append(s)
                    assigned_series.add(id(s))

            # Reuse existing group object or create new one
            prev = existing.get(id(ct_elem))
            if prev is not None:
                prev._plot_on_second_axis = on_second_axis
                prev._update_series(group_series)
                groups.append(prev)
            else:
                group = ChartSeriesGroup()
                group._init_internal(
                    ct_elem=ct_elem,
                    chart_part=self._chart_part,
                    combinable_type=comb_type,
                    series_list=group_series,
                    plot_on_second_axis=on_second_axis,
                )
                groups.append(group)

        # Unassigned series fall back to the first group
        if groups:
            for s in self._series:
                if id(s) not in assigned_series:
                    groups[0]._series_readonly._series.append(s)
                    s._parent_series_group = groups[0]

        self._series_groups = ChartSeriesGroupCollection()
        self._series_groups._init_internal(groups)
        self._series_groups_dirty = False

    def _move_series_to_axis(self, series, to_second_axis: bool):
        """Move a series to the primary or secondary axis.

        This modifies the chart XML: moves the <c:ser> element from one
        chart-type element to another (creating the secondary chart-type
        element and secondary axes if needed).
        """
        from .._internal.pptx.constants import NS
        from .._internal.pptx.chart_part import (
            _CAT_AX_ID, _VAL_AX_ID, _VAL_AX_ID_2, _CAT_AX_ID_2,
            _build_cat_ax, _build_val_ax,
        )
        from .._internal.pptx.chart_mappings import get_chart_type_info, AXES_CAT_VAL, AXES_VAL_VAL
        import lxml.etree as ET

        C = NS.C
        plot_area = self._chart_part.get_plot_area()
        if plot_area is None:
            return

        # Find the source chart-type element containing this series
        source_ct = None
        source_ser = None
        for ct_elem in self._chart_part.get_all_chart_type_elements():
            for ser_elem in ct_elem.findall(f'{C}ser'):
                order_elem = ser_elem.find(f'{C}order')
                if order_elem is not None and int(order_elem.get('val', '-1')) == series.order:
                    source_ct = ct_elem
                    source_ser = ser_elem
                    break
            if source_ct is not None:
                break

        if source_ct is None:
            return

        # Determine target axis IDs
        ct_val = series.type.value if hasattr(series.type, 'value') else str(series.type)
        info = get_chart_type_info(ct_val)
        if info is None:
            return
        xml_tag, attrs, axis_config, _ = info

        if axis_config == AXES_CAT_VAL:
            if to_second_axis:
                target_ax_ids = [_CAT_AX_ID_2, _VAL_AX_ID_2]
            else:
                target_ax_ids = [_CAT_AX_ID, _VAL_AX_ID]
        elif axis_config == AXES_VAL_VAL:
            if to_second_axis:
                target_ax_ids = [_VAL_AX_ID_2, _CAT_AX_ID_2]
            else:
                target_ax_ids = [_VAL_AX_ID, _VAL_AX_ID_2]
        else:
            # No axes (pie, etc.) — can't move to secondary
            return

        # Check if source already uses target IDs
        source_ax_ids = [e.get('val') for e in source_ct.findall(f'{C}axId')]
        if set(source_ax_ids) == set(target_ax_ids):
            return

        # Find or create a target chart-type element with matching tag and target axis IDs
        target_ct = None
        local_tag = source_ct.tag.split('}')[-1] if '}' in source_ct.tag else source_ct.tag
        for ct_elem in self._chart_part.get_all_chart_type_elements():
            ct_local = ct_elem.tag.split('}')[-1] if '}' in ct_elem.tag else ct_elem.tag
            if ct_local == local_tag:
                ct_ax_ids = {e.get('val') for e in ct_elem.findall(f'{C}axId')}
                if ct_ax_ids == set(target_ax_ids):
                    target_ct = ct_elem
                    break

        if target_ct is None:
            # Create a new chart-type element for the target axis
            target_ct = ET.Element(source_ct.tag)
            # Copy non-ser, non-axId children from source (grouping, barDir, varyColors, etc.)
            for child in source_ct:
                child_local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                if child_local not in ('ser', 'axId'):
                    target_ct.append(_deep_copy_elem(child))
            # Add axis ID references
            for ax_id in target_ax_ids:
                ax_id_elem = ET.SubElement(target_ct, f'{C}axId')
                ax_id_elem.set('val', ax_id)
            # Insert after source_ct in plot area
            idx = list(plot_area).index(source_ct) + 1
            plot_area.insert(idx, target_ct)

            # Ensure secondary axis elements exist
            if to_second_axis:
                self._ensure_secondary_axes(plot_area, axis_config)

        # Move the <c:ser> element
        source_ct.remove(source_ser)
        # Insert before axId elements in target
        ax_ids = target_ct.findall(f'{C}axId')
        if ax_ids:
            idx = list(target_ct).index(ax_ids[0])
            target_ct.insert(idx, source_ser)
        else:
            target_ct.append(source_ser)

        # If source_ct has no more <c:ser> children, remove it
        if not source_ct.findall(f'{C}ser'):
            plot_area.remove(source_ct)

        # Invalidate series groups so they rebuild with correct axis detection
        self._invalidate_series_groups()

    def _ensure_secondary_axes(self, plot_area, axis_config):
        """Create secondary axis elements in the plot area if not present."""
        from .._internal.pptx.constants import NS
        from .._internal.pptx.chart_part import (
            _CAT_AX_ID, _VAL_AX_ID, _CAT_AX_ID_2, _VAL_AX_ID_2,
            _build_cat_ax, _build_val_ax,
        )
        from .._internal.pptx.chart_mappings import AXES_CAT_VAL, AXES_VAL_VAL

        C = NS.C

        # Check which axis IDs already exist
        existing_ids = set()
        for child in plot_area:
            local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            if local in ('catAx', 'valAx', 'dateAx', 'serAx'):
                ax_id_elem = child.find(f'{C}axId')
                if ax_id_elem is not None:
                    existing_ids.add(ax_id_elem.get('val'))

        if axis_config == AXES_CAT_VAL:
            if _CAT_AX_ID_2 not in existing_ids:
                _build_cat_ax(plot_area, _CAT_AX_ID_2, _VAL_AX_ID_2)
                self._configure_secondary_axis(plot_area, _CAT_AX_ID_2, 't')
            if _VAL_AX_ID_2 not in existing_ids:
                _build_val_ax(plot_area, _VAL_AX_ID_2, _CAT_AX_ID_2, 'r')
        elif axis_config == AXES_VAL_VAL:
            if _CAT_AX_ID_2 not in existing_ids:
                _build_val_ax(plot_area, _CAT_AX_ID_2, _VAL_AX_ID_2, 't')
                self._configure_secondary_axis(plot_area, _CAT_AX_ID_2, 't')
            if _VAL_AX_ID_2 not in existing_ids:
                _build_val_ax(plot_area, _VAL_AX_ID_2, _CAT_AX_ID_2, 'r')

    @staticmethod
    def _configure_secondary_axis(plot_area, axis_id, pos, hidden=False):
        """Configure a secondary axis element by its ID."""
        from .._internal.pptx.constants import NS
        C = NS.C
        for child in plot_area:
            local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            if local in ('catAx', 'valAx', 'dateAx'):
                ax_id_elem = child.find(f'{C}axId')
                if ax_id_elem is not None and ax_id_elem.get('val') == axis_id:
                    # Update position
                    ax_pos = child.find(f'{C}axPos')
                    if ax_pos is not None:
                        ax_pos.set('val', pos)
                    # Set delete flag to hide secondary cat axis
                    if hidden:
                        delete = child.find(f'{C}delete')
                        if delete is not None:
                            delete.set('val', '1')
                    break

    def _init_internal(self, chart_part: 'ChartPart'):
        self._chart_part = chart_part
        self._workbook = ChartDataWorkbook()
        self._workbook._init_internal(chart_part)
        self._series = ChartSeriesCollection()
        self._series._init_internal(self)
        self._categories = ChartCategoryCollection()
        self._categories._init_internal()
        self._series_groups = ChartSeriesGroupCollection()
        self._series_groups._init_internal([])
        self._series_groups_dirty = True
