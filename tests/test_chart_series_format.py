"""Tests for ChartSeries.format: a series' fill, outline and effects."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import FillType, LineDashStyle, PatternStyle, Presentation
from aspose.slides_foss.charts import ChartType
from aspose.slides_foss.drawing import Color
from aspose.slides_foss.export import SaveFormat


def _save(pres):
    buf = io.BytesIO()
    pres.save(buf, SaveFormat.PPTX)
    return buf.getvalue()


def _series_xml(data, part="ppt/charts/chart1.xml"):
    xml = re.sub(r">\s+<", "><", zipfile.ZipFile(io.BytesIO(data)).read(part).decode("utf-8"))
    return re.findall(r"<c:ser>.*?</c:ser>", xml)


def _sp_pr(ser):
    """The series' own <c:spPr>: the one right after its name."""
    match = re.search(r"</c:tx>(<c:spPr>.*?</c:spPr>)?", ser)
    return match.group(1)


def _chart(pres, chart_type=ChartType.CLUSTERED_COLUMN):
    return pres.slides[0].shapes.add_chart(chart_type, 0, 0, 400, 300)


# ------------------------------------------------------------ the user story

def test_a_series_can_be_coloured_and_outlined():
    with Presentation() as pres:
        series = _chart(pres).chart_data.series
        fill = series[0].format.fill
        fill.fill_type = FillType.SOLID
        fill.solid_fill_color.color = Color.red
        line = series[1].format.line
        line.fill_format.fill_type = FillType.SOLID
        line.fill_format.solid_fill_color.color = Color.blue
        line.width = 3
        data = _save(pres)
    sers = _series_xml(data)
    assert _sp_pr(sers[0]) == '<c:spPr><a:solidFill><a:srgbClr val="FF0000"/></a:solidFill></c:spPr>'
    assert _sp_pr(sers[1]) == ('<c:spPr><a:ln w="38100"><a:solidFill><a:srgbClr val="0000FF"/>'
                               '</a:solidFill></a:ln></c:spPr>')
    assert _sp_pr(sers[2]) is None
    with Presentation(io.BytesIO(data)) as reopened:
        series = reopened.slides[0].shapes[0].chart_data.series
        assert series[0].format.fill.fill_type == FillType.SOLID
        assert series[0].format.fill.solid_fill_color.color == Color.red
        assert series[1].format.line.fill_format.solid_fill_color.color == Color.blue
        assert series[1].format.line.width == 3
        assert series[2].format.fill.fill_type == FillType.NOT_DEFINED


def test_an_untouched_series_has_no_format():
    with Presentation() as pres:
        series = _chart(pres).chart_data.series[0]
        assert series.format.fill.fill_type == FillType.NOT_DEFINED
        assert series.format.line.fill_format.fill_type == FillType.NOT_DEFINED
        data = _save(pres)
    assert all(_sp_pr(ser) is None for ser in _series_xml(data))


def test_format_is_the_chart_format_class():
    with Presentation() as pres:
        chart = _chart(pres)
        assert type(chart.chart_data.series[0].format) is type(chart.legend.format)


# ------------------------------------------------------------ fills and lines

def test_gradient_pattern_and_no_fill_round_trip():
    with Presentation() as pres:
        series = _chart(pres).chart_data.series
        series[0].format.fill.fill_type = FillType.GRADIENT
        series[0].format.fill.gradient_format.gradient_stops.add(0, Color.white)
        series[0].format.fill.gradient_format.gradient_stops.add(1, Color.green)
        series[1].format.fill.fill_type = FillType.PATTERN
        series[1].format.fill.pattern_format.pattern_style = PatternStyle.DIAGONAL_BRICK
        series[1].format.fill.pattern_format.fore_color.color = Color.navy
        series[2].format.fill.fill_type = FillType.NO_FILL
        series[2].format.line.dash_style = LineDashStyle.DASH
        data = _save(pres)
    with Presentation(io.BytesIO(data)) as reopened:
        series = reopened.slides[0].shapes[0].chart_data.series
        assert series[0].format.fill.fill_type == FillType.GRADIENT
        assert len(series[0].format.fill.gradient_format.gradient_stops) == 2
        assert series[1].format.fill.pattern_format.pattern_style == PatternStyle.DIAGONAL_BRICK
        assert series[2].format.fill.fill_type == FillType.NO_FILL
        assert series[2].format.line.dash_style == LineDashStyle.DASH


@pytest.mark.parametrize("chart_type", [
    ChartType.CLUSTERED_COLUMN, ChartType.CLUSTERED_BAR, ChartType.LINE_WITH_MARKERS,
    ChartType.PIE, ChartType.EXPLODED_PIE, ChartType.DOUGHNUT, ChartType.AREA,
    ChartType.SCATTER_WITH_STRAIGHT_LINES, ChartType.BUBBLE, ChartType.RADAR,
    ChartType.CLUSTERED_COLUMN_3D,
])
def test_the_format_comes_right_after_the_series_name(chart_type):
    with Presentation() as pres:
        fill = _chart(pres, chart_type).chart_data.series[0].format.fill
        fill.fill_type = FillType.SOLID
        fill.solid_fill_color.color = Color.orange
        data = _save(pres)
    ser = _series_xml(data)[0]
    assert re.search(r'</c:tx><c:spPr><a:solidFill><a:srgbClr val="FFA500"/></a:solidFill></c:spPr>', ser)


# ------------------------------------------------------------ keeping it

def test_a_loaded_series_keeps_its_format_when_the_data_changes():
    with Presentation() as pres:
        fill = _chart(pres).chart_data.series[1].format.fill
        fill.fill_type = FillType.SOLID
        fill.solid_fill_color.color = Color.purple
        data = _save(pres)
    with Presentation(io.BytesIO(data)) as reopened:
        reopened.slides[0].shapes[0].chart_data.series[0].data_points[0].value.data = 42
        data = _save(reopened)
    sers = _series_xml(data)
    assert '<c:v>42</c:v>' in sers[0]
    assert _sp_pr(sers[1]) == '<c:spPr><a:solidFill><a:srgbClr val="800080"/></a:solidFill></c:spPr>'


def test_the_format_stays_with_its_series_when_another_is_removed():
    with Presentation() as pres:
        series = _chart(pres).chart_data.series
        fill = series[1].format.fill
        fill.fill_type = FillType.SOLID
        fill.solid_fill_color.color = Color.teal
        series.remove_at(0)
        data = _save(pres)
    sers = _series_xml(data)
    assert len(sers) == 2
    assert _sp_pr(sers[0]) == '<c:spPr><a:solidFill><a:srgbClr val="008080"/></a:solidFill></c:spPr>'
    assert _sp_pr(sers[1]) is None


def test_a_series_added_later_can_be_formatted():
    with Presentation() as pres:
        chart = _chart(pres)
        workbook = chart.chart_data.chart_data_workbook
        added = chart.chart_data.series.add(workbook.get_cell(0, 0, 4, "Series 4"), ChartType.CLUSTERED_COLUMN)
        added.format.fill.fill_type = FillType.SOLID
        added.format.fill.solid_fill_color.color = Color.gold
        data = _save(pres)
    assert _sp_pr(_series_xml(data)[-1]) == '<c:spPr><a:solidFill><a:srgbClr val="FFD700"/></a:solidFill></c:spPr>'


# ------------------------------------------------------------ scatter with markers only

def test_a_new_scatter_chart_with_markers_draws_no_line():
    with Presentation() as pres:
        series = _chart(pres, ChartType.SCATTER_WITH_MARKERS).chart_data.series[0]
        assert series.format.line.fill_format.fill_type == FillType.NO_FILL
        data = _save(pres)
    assert _sp_pr(_series_xml(data)[0]) == '<c:spPr><a:ln w="28575"><a:noFill/></a:ln></c:spPr>'


def test_retyping_a_series_to_and_from_markers_only_switches_the_line():
    with Presentation() as pres:
        series = _chart(pres, ChartType.SCATTER_WITH_STRAIGHT_LINES).chart_data.series[0]
        series.type = ChartType.SCATTER_WITH_MARKERS
        assert series.format.line.fill_format.fill_type == FillType.NO_FILL
        series.type = ChartType.SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS
        assert series.format.line.fill_format.fill_type == FillType.NOT_DEFINED


def test_a_markers_only_series_can_be_given_a_line():
    with Presentation() as pres:
        series = _chart(pres, ChartType.SCATTER_WITH_MARKERS).chart_data.series[0]
        series.format.line.fill_format.fill_type = FillType.SOLID
        series.format.line.fill_format.solid_fill_color.color = Color.red
        data = _save(pres)
    sp_pr = _sp_pr(_series_xml(data)[0])
    assert '<a:noFill/>' not in sp_pr and 'val="FF0000"' in sp_pr


def test_a_loaded_series_keeps_the_line_its_file_gives_it():
    with Presentation() as pres:
        series = _chart(pres, ChartType.SCATTER_WITH_MARKERS).chart_data.series[0]
        series.format.line.fill_format.fill_type = FillType.SOLID
        data = _save(pres)
    with Presentation(io.BytesIO(data)) as reopened:
        series = reopened.slides[0].shapes[0].chart_data.series[0]
        assert series.format.line.fill_format.fill_type == FillType.SOLID
