"""ChartData.set_range() and ChartData.write_workbook_stream()."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import FillType, Presentation
from aspose.slides_foss.charts import ChartType, MarkerStyleType
from aspose.slides_foss.drawing import Color
from aspose.slides_foss.export import SaveFormat

TABLE = [[None, 'North', 'South', 'West'],
         ['Q1', 12, 8, 5],
         ['Q2', 15, 9, 7],
         ['Q3', 11, 14, 6]]


def _chart(pres, chart_type=ChartType.CLUSTERED_COLUMN):
    return pres.slides[0].shapes.add_chart(chart_type, 0, 0, 500, 400)


def _grid(chart, rows):
    workbook = chart.chart_data.chart_data_workbook
    workbook.clear(0)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if value is not None:
                workbook.get_cell(0, r, c, value)


def _names(chart):
    return [s.name.as_literal_string for s in chart.chart_data.series]


def _values(series):
    return [p.value.data for p in series.data_points]


def _save(pres):
    buf = io.BytesIO()
    pres.save(buf, SaveFormat.PPTX)
    return buf.getvalue()


def _chart_xml(data, part='ppt/charts/chart1.xml'):
    return re.sub(r'>\s+<', '><', zipfile.ZipFile(io.BytesIO(data)).read(part).decode('utf-8'))


def _series_xml(data):
    return re.findall(r'<c:ser>.*?</c:ser>', _chart_xml(data))


def _workbook_bytes(rows):
    """An .xlsx holding rows on Sheet1, from a chart's embedded workbook."""
    with Presentation() as pres:
        _grid(_chart(pres), rows)
        data = _save(pres)
    package = zipfile.ZipFile(io.BytesIO(data))
    name = next(n for n in package.namelist() if n.startswith('ppt/embeddings/') and n.endswith('.xlsx'))
    return package.read(name)


# ------------------------------------------------------------ set_range

def test_set_range_rebuilds_series_and_categories_from_the_cells():
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, TABLE)
        chart.chart_data.set_range('Sheet1!$A$1:$C$4')
        data = chart.chart_data
        assert [c.value for c in data.categories] == ['Q1', 'Q2', 'Q3']
        assert _names(chart) == ['North', 'South']
        assert [_values(s) for s in data.series] == [[12, 15, 11], [8, 9, 14]]
        assert data.get_range() == 'Sheet1!$A$1:$C$4'
        # the chart now reads the cells
        data.chart_data_workbook.get_cell(0, 'B2', 99)
        assert data.series[0].data_points[0].value.data == 99


def test_values_read_from_cells_write_to_them():
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, TABLE)
        chart.chart_data.set_range('Sheet1!A1:D4')
        chart.chart_data.series[2].data_points[1].value.data = 42
        assert chart.chart_data.chart_data_workbook.get_cell(0, 'D3').value == 42


@pytest.mark.parametrize('rows, formula, categories, names, values', [
    ([[None, 'A', 'B'], [1, 2, 3], [4, 5, 6]], 'Sheet1!A1:C3', [], ['', 'A', 'B'], [[1, 4], [2, 5], [3, 6]]),
    ([[None, 1, 2], ['x', 3, 4], ['y', 5, 6]], 'Sheet1!A1:C3', [None, 'x', 'y'], ['', ''], [[1, 3, 5], [2, 4, 6]]),
    ([[1, 2], [3, 4]], 'Sheet1!A1:B2', [], ['', ''], [[1, 3], [2, 4]]),
    ([[None, 'A'], [None, 1], [None, 2]], 'Sheet1!B1:B3', [], ['A'], [[1, 2]]),
    ([[None, None, None], [None, None, 'A'], [None, 'x', 1], [None, 'y', 2]], 'Sheet1!B2:C4',
     ['x', 'y'], ['A'], [[1, 2]]),
    ([[None, 'A'], ['x', 1]], "'Sheet1'!A1:B2", ['x'], ['A'], [[1]]),
    ([[5]], 'Sheet1!A1', [], [''], [[5]]),
], ids=['names only', 'categories only', 'numbers only', 'one column', 'offset', 'quoted sheet', 'one cell'])
def test_the_first_row_names_series_and_the_first_column_holds_categories(rows, formula, categories,
                                                                          names, values):
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, rows)
        chart.chart_data.set_range(formula)
        assert [c.value for c in chart.chart_data.categories] == categories
        assert _names(chart) == names
        assert [_values(s) for s in chart.chart_data.series] == values


def test_existing_series_keep_their_type_and_format_and_new_ones_take_the_last_type():
    with Presentation() as pres:
        chart = _chart(pres)
        series = chart.chart_data.series
        first = series[0]
        first.format.fill.fill_type = FillType.SOLID
        first.format.fill.solid_fill_color.color = Color.red
        series[2].type = ChartType.LINE
        _grid(chart, [[None, 'a', 'b', 'c', 'd', 'e'], ['r1', 1, 2, 3, 4, 5]])
        chart.chart_data.set_range('Sheet1!A1:F2')
        assert chart.chart_data.series[0] is first
        assert first.format.fill.fill_type == FillType.SOLID
        assert [s.type for s in series] == [ChartType.CLUSTERED_COLUMN, ChartType.CLUSTERED_COLUMN,
                                            ChartType.LINE, ChartType.LINE, ChartType.LINE]
        assert [s.marker.symbol for s in list(series)[3:]] == [MarkerStyleType.NONE] * 2
        chart.chart_data.set_range('Sheet1!A1:B2')
        assert len(series) == 1 and series[0] is first


def test_points_the_series_no_longer_has_lose_their_formats():
    with Presentation() as pres:
        chart = _chart(pres)
        chart.chart_data.series[0].data_points[3].marker.symbol = MarkerStyleType.CIRCLE
        chart.chart_data.series[0].data_points[0].marker.symbol = MarkerStyleType.SQUARE
        _grid(chart, TABLE)
        chart.chart_data.set_range('Sheet1!A1:B3')
        chart.chart_data.set_range('Sheet1!A1:B4')
        points = chart.chart_data.series[0].data_points
        assert points[0].marker.symbol == MarkerStyleType.SQUARE
        assert points[2].marker.symbol == MarkerStyleType.NOT_DEFINED


def test_scatter_series_share_the_first_column_as_x_values():
    with Presentation() as pres:
        chart = _chart(pres, ChartType.SCATTER_WITH_MARKERS)
        _grid(chart, [['X', 'Up', 'Down'], [1, 2, 9], [2, 4, 7]])
        chart.chart_data.set_range('Sheet1!A1:C3')
        assert _names(chart) == ['Up', 'Down']
        assert [[(p.x_value.data, p.y_value.data) for p in s.data_points] for s in chart.chart_data.series] == \
            [[(1, 2), (2, 4)], [(1, 9), (2, 7)]]
        assert len(chart.chart_data.categories) == 0


def test_bubble_series_take_their_sizes_from_the_next_column():
    with Presentation() as pres:
        chart = _chart(pres, ChartType.BUBBLE)
        _grid(chart, [['X', 'A', 'size A', 'B', 'size B'], [1, 2, 3, 4, 5], [6, 7, 8, 9, 10]])
        chart.chart_data.set_range('Sheet1!A1:E3')
        assert [[(p.x_value.data, p.y_value.data, p.bubble_size.data) for p in s.data_points]
                for s in chart.chart_data.series] == [[(1, 2, 3), (6, 7, 8)], [(1, 4, 5), (6, 9, 10)]]


def test_the_saved_chart_refers_to_the_range_and_caches_its_cells():
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, [[None, 'A', 'B'], ['x', 1, None], [None, 'n/a', 4], ['z', 5, 6]])
        chart.chart_data.set_range('Sheet1!A1:C4')
        data = _save(pres)
    first, second = _series_xml(data)
    assert '<c:f>Sheet1!$B$1</c:f>' in first
    assert '<c:f>Sheet1!$A$2:$A$4</c:f>' in first
    # an empty category is a gap, text among the numbers counts as 0
    assert '<c:ptCount val="3"/><c:pt idx="0"><c:v>x</c:v></c:pt><c:pt idx="2"><c:v>z</c:v></c:pt>' in first
    assert '<c:pt idx="1"><c:v>0</c:v></c:pt>' in first
    # an empty value is a gap
    assert '<c:f>Sheet1!$C$2:$C$4</c:f>' in second and '<c:pt idx="0">' not in second.split('<c:val>')[1]
    with Presentation(io.BytesIO(data)) as back:
        reloaded = back.slides[0].shapes[0].chart_data
        assert [c.value for c in reloaded.categories] == ['x', None, 'z']
        assert _values(reloaded.series[0]) == [1, 0, 5]


def test_a_series_with_no_name_is_written_without_one():
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, [[1, 2], [3, 4]])
        chart.chart_data.set_range('Sheet1!A1:B2')
        data = _save(pres)
    assert all('<c:tx>' not in ser for ser in _series_xml(data))
    with Presentation(io.BytesIO(data)) as back:
        assert _names(back.slides[0].shapes[0]) == ['', '']
        again = _save(back)
    assert all('<c:tx>' not in ser for ser in _series_xml(again))


def test_a_sheet_name_with_a_space_is_quoted_in_the_chart():
    source = zipfile.ZipFile(io.BytesIO(_workbook_bytes(TABLE)))
    renamed = io.BytesIO()
    with zipfile.ZipFile(renamed, 'w') as target:
        for item in source.infolist():
            content = source.read(item)
            if item.filename == 'xl/workbook.xml':
                content = content.replace(b'name="Sheet1"', b'name="My data"')
            target.writestr(item, content)
    with Presentation() as pres:
        chart = _chart(pres)
        chart.chart_data.write_workbook_stream(renamed)
        chart.chart_data.set_range("'My data'!A1:B4")
        assert chart.chart_data.get_range() == 'My data!$A$1:$B$4'
        data = _save(pres)
    xml = _chart_xml(data)
    assert "<c:f>'My data'!$B$1</c:f>" in xml and "<c:f>'My data'!$A$2:$A$4</c:f>" in xml


def test_the_range_survives_reading_the_slide_again_and_saving():
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, TABLE)
        chart.chart_data.set_range('Sheet1!A1:B4')
        again = pres.slides[0].shapes[0]
        assert _names(again) == ['North']
        data = _save(pres)
    with Presentation(io.BytesIO(data)) as back:
        reloaded = back.slides[0].shapes[0].chart_data
        assert [s.name.as_literal_string for s in reloaded.series] == ['North']
        assert _values(reloaded.series[0]) == [12, 15, 11]


@pytest.mark.parametrize('formula, error', [
    ('A1:B2', ValueError),
    ('garbage', ValueError),
    ('Sheet1!A0:B2', ValueError),
    ('Sheet9!A1:B2', RuntimeError),
    ('Sheet1!B3:A1', RuntimeError),
    ('Sheet1!A1:B1', RuntimeError),
    (42, TypeError),
])
def test_bad_ranges_are_refused_and_change_nothing(formula, error):
    with Presentation() as pres:
        chart = _chart(pres)
        _grid(chart, [['a', 'b'], ['c', 'd']])
        before = _names(chart)
        with pytest.raises(error):
            chart.chart_data.set_range(formula)
        assert _names(chart) == before


# ------------------------------------------------------------ write_workbook_stream

def test_write_workbook_stream_replaces_the_workbook_for_set_range():
    workbook = _workbook_bytes([[None, 'Apples', 'Pears'], ['Mon', 10, 20], ['Tue', 30, 40]])
    with Presentation() as pres:
        chart = _chart(pres)
        stream = io.BytesIO(workbook)
        stream.seek(5)                       # read from its start whatever its position
        chart.chart_data.write_workbook_stream(stream)
        assert chart.chart_data.chart_data_workbook.get_cell(0, 'B1').value == 'Apples'
        chart.chart_data.set_range('Sheet1!A1:C3')
        assert _names(chart) == ['Apples', 'Pears']
        data = _save(pres)
    with Presentation(io.BytesIO(data)) as back:
        reloaded = back.slides[0].shapes[0].chart_data
        assert reloaded.chart_data_workbook.get_cell(0, 'C3').value == 40
        assert [c.value for c in reloaded.categories] == ['Mon', 'Tue']


def test_write_workbook_stream_reads_a_file(tmp_path):
    path = tmp_path / 'data.xlsx'
    path.write_bytes(_workbook_bytes([[None, 'A'], ['x', 7]]))
    with Presentation() as pres:
        chart = _chart(pres)
        with open(path, 'rb') as handle:
            chart.chart_data.write_workbook_stream(handle)
        chart.chart_data.set_range('Sheet1!A1:B2')
        assert _values(chart.chart_data.series[0]) == [7]


def test_write_workbook_stream_takes_a_stream_holding_a_workbook():
    with Presentation() as pres:
        chart = _chart(pres)
        with pytest.raises(TypeError):
            chart.chart_data.write_workbook_stream(_workbook_bytes([['a']]))
        with pytest.raises(ValueError):
            chart.chart_data.write_workbook_stream(io.BytesIO(b'not a workbook'))
        chart.chart_data.write_workbook_stream(None)
        assert chart.chart_data.chart_data_workbook.get_cell(0, 'B1').value == 'Series 1'
