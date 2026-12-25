"""Chart types that share a chart-type element, and differ in what each series says.

Line / LineWithMarkers, Pie / ExplodedPie, ScatterWithMarkers /
ScatterWithStraightLinesAndMarkers and their siblings are written as the same
chart-type element: a series without markers carries <c:symbol val="none"/>,
an exploded one an explosion, a markers-only scatter series a line with no
fill. Each must be written so it looks right, and read back as itself.
"""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import FillType, Presentation
from aspose.slides_foss.charts import ChartType, MarkerStyleType
from aspose.slides_foss.export import SaveFormat

VARIANTS = [
    ChartType.LINE, ChartType.LINE_WITH_MARKERS,
    ChartType.STACKED_LINE, ChartType.STACKED_LINE_WITH_MARKERS,
    ChartType.PERCENTS_STACKED_LINE, ChartType.PERCENTS_STACKED_LINE_WITH_MARKERS,
    ChartType.PIE, ChartType.EXPLODED_PIE, ChartType.PIE_3D, ChartType.EXPLODED_PIE_3D,
    ChartType.DOUGHNUT, ChartType.EXPLODED_DOUGHNUT,
    ChartType.SCATTER_WITH_MARKERS, ChartType.SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS,
    ChartType.SCATTER_WITH_STRAIGHT_LINES, ChartType.SCATTER_WITH_SMOOTH_LINES,
    ChartType.SCATTER_WITH_SMOOTH_LINES_AND_MARKERS,
    ChartType.RADAR, ChartType.RADAR_WITH_MARKERS, ChartType.FILLED_RADAR,
]


def _save(pres):
    buf = io.BytesIO()
    pres.save(buf, SaveFormat.PPTX)
    return buf.getvalue()


def _chart_xml(data):
    xml = zipfile.ZipFile(io.BytesIO(data)).read("ppt/charts/chart1.xml").decode("utf-8")
    return re.sub(r">\s+<", "><", xml)


def _reopen_types(data):
    with Presentation(io.BytesIO(data)) as pres:
        chart = pres.slides[0].shapes[0]
        return chart.type, [series.type for series in chart.chart_data.series]


@pytest.mark.parametrize("chart_type", VARIANTS, ids=lambda t: t.name)
def test_each_type_reads_back_as_itself(chart_type):
    with Presentation() as pres:
        pres.slides[0].shapes.add_chart(chart_type, 0, 0, 400, 300)
        data = _save(pres)
    chart_t, series_types = _reopen_types(data)
    assert chart_t == chart_type
    assert set(series_types) == {chart_type}


@pytest.mark.parametrize("chart_type, hides", [
    (ChartType.LINE, True), (ChartType.LINE_WITH_MARKERS, False),
    (ChartType.STACKED_LINE, True), (ChartType.SCATTER_WITH_STRAIGHT_LINES, True),
    (ChartType.SCATTER_WITH_SMOOTH_LINES, True), (ChartType.SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS, False),
    (ChartType.RADAR, True), (ChartType.RADAR_WITH_MARKERS, False),
], ids=lambda v: getattr(v, "name", str(v)))
def test_a_type_without_markers_hides_them_on_every_series(chart_type, hides):
    with Presentation() as pres:
        chart = pres.slides[0].shapes.add_chart(chart_type, 0, 0, 400, 300)
        symbols = {series.marker.symbol for series in chart.chart_data.series}
        data = _save(pres)
    sers = re.findall(r"<c:ser>.*?</c:ser>", _chart_xml(data))
    assert all(('<c:symbol val="none"/>' in ser) == hides for ser in sers)
    assert symbols == ({MarkerStyleType.NONE} if hides else {MarkerStyleType.NOT_DEFINED})


def test_line_series_are_straight_unless_their_file_smooths_them():
    with Presentation() as pres:
        pres.slides[0].shapes.add_chart(ChartType.LINE, 0, 0, 400, 300)
        data = _save(pres)
    xml = _chart_xml(data)
    assert xml.count('<c:smooth val="0"/>') == 3
    smoothed = xml.replace('<c:smooth val="0"/>', '<c:smooth val="1"/>').encode("utf-8")
    package = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(package, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, smoothed if item.filename == "ppt/charts/chart1.xml" else src.read(item))
    with Presentation(io.BytesIO(package.getvalue())) as pres:
        pres.slides[0].shapes[0].chart_data.series[0].data_points[0].value.data = 7
        data = _save(pres)
    assert _chart_xml(data).count('<c:smooth val="1"/>') == 3


def test_a_doughnut_has_a_hole_and_an_exploded_one_is_pulled_apart():
    for chart_type, explosion in ((ChartType.DOUGHNUT, False), (ChartType.EXPLODED_DOUGHNUT, True)):
        with Presentation() as pres:
            pres.slides[0].shapes.add_chart(chart_type, 0, 0, 400, 300)
            xml = _chart_xml(_save(pres))
        assert re.search(r'</c:ser>.*<c:firstSliceAng val="0"/><c:holeSize val="50"/></c:doughnutChart>', xml)
        assert ('<c:explosion val="25"/>' in xml) == explosion


def test_radar_styles_are_schema_values():
    for chart_type, style in ((ChartType.RADAR, "standard"), (ChartType.RADAR_WITH_MARKERS, "standard"),
                              (ChartType.FILLED_RADAR, "filled")):
        with Presentation() as pres:
            pres.slides[0].shapes.add_chart(chart_type, 0, 0, 400, 300)
            xml = _chart_xml(_save(pres))
        assert '<c:radarStyle val="%s"/>' % style in xml


# ------------------------------------------------------------ retyping series

def test_retyping_one_series_makes_a_chart_of_mixed_types():
    with Presentation() as pres:
        chart = pres.slides[0].shapes.add_chart(ChartType.LINE, 0, 0, 400, 300)
        chart.chart_data.series[0].type = ChartType.LINE_WITH_MARKERS
        data = _save(pres)
    chart_t, series_types = _reopen_types(data)
    assert chart_t == ChartType.SERIES_OF_MIXED_TYPES
    assert series_types == [ChartType.LINE_WITH_MARKERS, ChartType.LINE, ChartType.LINE]


def test_a_retyped_scatter_series_reads_back_with_its_new_type():
    with Presentation() as pres:
        chart = pres.slides[0].shapes.add_chart(ChartType.SCATTER_WITH_STRAIGHT_LINES, 0, 0, 400, 300)
        for series in chart.chart_data.series:
            series.type = ChartType.SCATTER_WITH_MARKERS
        data = _save(pres)
    assert _reopen_types(data) == (ChartType.SCATTER_WITH_MARKERS, [ChartType.SCATTER_WITH_MARKERS])


def test_retyping_switches_the_markers_on_and_off():
    with Presentation() as pres:
        series = pres.slides[0].shapes.add_chart(ChartType.LINE, 0, 0, 400, 300).chart_data.series[0]
        assert series.marker.symbol == MarkerStyleType.NONE
        series.type = ChartType.LINE_WITH_MARKERS
        assert series.marker.symbol == MarkerStyleType.NOT_DEFINED
        series.type = ChartType.STACKED_LINE
        assert series.marker.symbol == MarkerStyleType.NONE


def test_a_series_given_markers_reads_as_the_type_with_markers():
    with Presentation() as pres:
        series = pres.slides[0].shapes.add_chart(ChartType.LINE, 0, 0, 400, 300).chart_data.series[0]
        series.marker.symbol = MarkerStyleType.CIRCLE
        data = _save(pres)
    assert _reopen_types(data)[1][0] == ChartType.LINE_WITH_MARKERS


def test_a_markers_only_series_given_a_line_reads_as_straight_lines_and_markers():
    with Presentation() as pres:
        series = pres.slides[0].shapes.add_chart(ChartType.SCATTER_WITH_MARKERS, 0, 0, 400, 300).chart_data.series[0]
        series.format.line.fill_format.fill_type = FillType.SOLID
        data = _save(pres)
    assert _reopen_types(data)[1][0] == ChartType.SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS


def test_a_line_chart_hiding_markers_for_all_series_reads_as_line():
    with Presentation() as pres:
        pres.slides[0].shapes.add_chart(ChartType.LINE_WITH_MARKERS, 0, 0, 400, 300)
        data = _save(pres)
    # <c:marker> of a line chart comes right before its <c:axId> elements
    xml = re.sub(r'(<c:lineChart>.*?)(<c:axId )', r'\1<c:marker val="0"/>\2', _chart_xml(data), count=1)
    assert '<c:marker val="0"/><c:axId ' in xml
    package = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(package, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, xml.encode("utf-8") if item.filename == "ppt/charts/chart1.xml" else src.read(item))
    assert _reopen_types(package.getvalue())[0] == ChartType.LINE
