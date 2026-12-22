"""Tests for Presentation.slide_size and SlideSize."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import (
    ISlideSize,
    Presentation,
    ShapeType,
    SlideOrientation,
    SlideSize,
    SlideSizeScaleType,
    SlideSizeType,
)
from aspose.slides_foss.export import SaveFormat

DO_NOT_SCALE = SlideSizeScaleType.DO_NOT_SCALE
ENSURE_FIT = SlideSizeScaleType.ENSURE_FIT
MAXIMIZE = SlideSizeScaleType.MAXIMIZE


def _saved_parts(pres):
    buf = io.BytesIO()
    pres.save(buf, SaveFormat.PPTX)
    return zipfile.ZipFile(buf)


def _sld_sz(pres):
    xml = _saved_parts(pres).read("ppt/presentation.xml").decode("utf-8")
    return re.search(r"<p:sldSz\b[^>]*/>", xml).group(0)


def _presentation_format(pres):
    xml = _saved_parts(pres).read("docProps/app.xml").decode("utf-8-sig")
    m = re.search(r"<PresentationFormat>(.*?)</PresentationFormat>", xml)
    return m.group(1) if m else None


def _size(pres):
    s = pres.slide_size.size
    return (round(s.width, 4), round(s.height, 4))


def _new_43():
    pres = Presentation()
    pres.slide_size.set_size(SlideSizeType.ON_SCREEN, DO_NOT_SCALE)
    return pres


# --------------------------------------------------------------------- basics

def test_slide_size_type_and_exports():
    with Presentation() as pres:
        ss = pres.slide_size
        assert isinstance(ss, SlideSize)
        assert isinstance(ss, ISlideSize)


def test_default_presentation_is_widescreen():
    with Presentation() as pres:
        assert _size(pres) == (960.0, 540.0)
        assert pres.slide_size.type == SlideSizeType.WIDESCREEN
        assert pres.slide_size.orientation == SlideOrientation.LANDSCAPE


PRESETS = [
    (SlideSizeType.ON_SCREEN, (720.0, 540.0), 'screen4x3', 'On-screen Show (4:3)'),
    (SlideSizeType.LETTER_PAPER, (720.0, 540.0), 'letter', 'Letter Paper (8.5x11 in)'),
    (SlideSizeType.A4_PAPER, (780.0, 540.0), 'A4', 'A4 Paper (210x297 mm)'),
    (SlideSizeType.SLIDE_35MM, (810.0, 540.0), '35mm', '35mm Slides'),
    (SlideSizeType.OVERHEAD, (720.0, 540.0), 'overhead', 'Overhead'),
    (SlideSizeType.BANNER, (576.0, 72.0), 'banner', 'Banner'),
    (SlideSizeType.LEDGER, (959.0, 719.25), 'ledger', 'Ledger Paper (11x17 in)'),
    (SlideSizeType.A3_PAPER, (1008.0, 756.0), 'A3', 'A3 Paper (297x420 mm)'),
    (SlideSizeType.B4_ISO_PAPER, (852.5, 639.375), 'B4ISO', 'B4 (ISO) Paper (250x353 mm)'),
    (SlideSizeType.B5_ISO_PAPER, (564.5, 423.375), 'B5ISO', 'B5 (ISO) Paper (176x250 mm)'),
    (SlideSizeType.B4_JIS_PAPER, (864.0, 648.0), 'B4JIS', 'B4 (JIS) Paper (257x364 mm)'),
    (SlideSizeType.B5_JIS_PAPER, (576.0, 432.0), 'B5JIS', 'B5 (JIS) Paper (182x257 mm)'),
    (SlideSizeType.HAGAKI_CARD, (360.0, 234.0), 'hagakiCard', 'HagakiCard (4x6 in)'),
    (SlideSizeType.ON_SCREEN_16X9, (720.0, 405.0), 'screen16x9', 'On-screen Show (16:9)'),
    (SlideSizeType.ON_SCREEN_16X10, (720.0, 450.0), 'screen16x10', 'On-screen Show (16:10)'),
    (SlideSizeType.WIDESCREEN, (960.0, 540.0), None, 'Widescreen'),
]


@pytest.mark.parametrize("slide_type,size,attr,label", PRESETS)
def test_preset_sizes(slide_type, size, attr, label):
    with Presentation() as pres:
        pres.slide_size.set_size(slide_type, DO_NOT_SCALE)
        assert _size(pres) == size
        assert pres.slide_size.type == slide_type
        sld_sz = _sld_sz(pres)
        if attr is None:
            assert 'type=' not in sld_sz
        else:
            assert f'type="{attr}"' in sld_sz
        assert _presentation_format(pres) == label


@pytest.mark.parametrize("slide_type,size,attr,label", PRESETS)
def test_preset_type_survives_round_trip(tmp_pptx, slide_type, size, attr, label):
    pres = Presentation()
    pres.slide_size.set_size(slide_type, DO_NOT_SCALE)
    pres2 = tmp_pptx(pres)
    assert pres2.slide_size.type == slide_type
    assert _size(pres2) == size
    pres2.dispose()


def test_custom_preset_keeps_current_size():
    with _new_43() as pres:
        pres.slide_size.set_size(SlideSizeType.CUSTOM, DO_NOT_SCALE)
        assert _size(pres) == (720.0, 540.0)
        assert pres.slide_size.type == SlideSizeType.CUSTOM
        assert 'type=' not in _sld_sz(pres)


def test_custom_size_in_points(tmp_pptx):
    pres = Presentation()
    pres.slide_size.set_size(500, 300, DO_NOT_SCALE)
    assert _size(pres) == (500.0, 300.0)
    assert pres.slide_size.type == SlideSizeType.CUSTOM
    assert _sld_sz(pres) == '<p:sldSz cx="6350000" cy="3810000"/>'
    pres2 = tmp_pptx(pres)
    assert _size(pres2) == (500.0, 300.0)
    assert pres2.slide_size.type == SlideSizeType.CUSTOM
    pres2.dispose()


def test_fractional_custom_size_rounds_to_emu():
    with Presentation() as pres:
        pres.slide_size.set_size(100.123456, 303.33, DO_NOT_SCALE)
        assert 'cx="1271568"' in _sld_sz(pres)
        assert 'cy="3852291"' in _sld_sz(pres)


def test_keyword_arguments():
    with Presentation() as pres:
        pres.slide_size.set_size(width=500, height=400, scale_type=DO_NOT_SCALE)
        assert _size(pres) == (500.0, 400.0)
        pres.slide_size.set_size(type=SlideSizeType.A4_PAPER, scale_type=DO_NOT_SCALE)
        assert pres.slide_size.type == SlideSizeType.A4_PAPER


# ---------------------------------------------------------------- validation

@pytest.mark.parametrize("width,height", [(0, 0), (-5, 10), (100, 0), (0.99, 100)])
def test_non_positive_sizes_are_rejected(width, height):
    with Presentation() as pres:
        with pytest.raises(ValueError):
            pres.slide_size.set_size(width, height, DO_NOT_SCALE)
        assert _size(pres) == (960.0, 540.0)


@pytest.mark.parametrize("width,height", [(1, 1), (1.5, 100), (4033, 500)])
def test_small_and_large_sizes_are_accepted(width, height):
    with Presentation() as pres:
        pres.slide_size.set_size(width, height, DO_NOT_SCALE)
        assert _size(pres) == (float(width), float(height))


def test_bad_arguments_raise_type_error():
    with Presentation() as pres:
        ss = pres.slide_size
        with pytest.raises(TypeError):
            ss.set_size(SlideSizeType.ON_SCREEN)
        with pytest.raises(TypeError):
            ss.set_size(720, 540)
        with pytest.raises(TypeError):
            ss.set_size("x", DO_NOT_SCALE)
        with pytest.raises(TypeError):
            ss.set_size(720, 540, "DoNotScale")
        with pytest.raises(TypeError):
            ss.orientation = "Portrait"


def test_read_only_properties():
    with Presentation() as pres:
        with pytest.raises(AttributeError):
            pres.slide_size.size = None
        with pytest.raises(AttributeError):
            pres.slide_size.type = SlideSizeType.ON_SCREEN
        with pytest.raises(AttributeError):
            pres.slide_size.orientaton = SlideOrientation.PORTRAIT


# --------------------------------------------------------------- orientation

def test_orientation_follows_dimensions():
    with Presentation() as pres:
        pres.slide_size.set_size(540, 720, DO_NOT_SCALE)
        assert pres.slide_size.orientation == SlideOrientation.PORTRAIT
        pres.slide_size.set_size(500, 500, DO_NOT_SCALE)
        assert pres.slide_size.orientation == SlideOrientation.LANDSCAPE


def test_orientation_setter_swaps_and_keeps_type():
    with _new_43() as pres:
        pres.slide_size.orientation = SlideOrientation.PORTRAIT
        assert _size(pres) == (540.0, 720.0)
        assert pres.slide_size.type == SlideSizeType.ON_SCREEN
        assert _sld_sz(pres) == '<p:sldSz cx="6858000" cy="9144000" type="screen4x3"/>'
        pres.slide_size.orientation = SlideOrientation.PORTRAIT
        assert _size(pres) == (540.0, 720.0)
        pres.slide_size.orientation = SlideOrientation.LANDSCAPE
        assert _size(pres) == (720.0, 540.0)


def test_portrait_presets_round_trip(tmp_pptx):
    pres = _new_43()
    pres.slide_size.orientation = SlideOrientation.PORTRAIT
    pres2 = tmp_pptx(pres)
    assert pres2.slide_size.type == SlideSizeType.ON_SCREEN
    assert pres2.slide_size.orientation == SlideOrientation.PORTRAIT
    pres2.dispose()


def test_preset_keeps_portrait_orientation():
    with _new_43() as pres:
        pres.slide_size.orientation = SlideOrientation.PORTRAIT
        pres.slide_size.set_size(SlideSizeType.ON_SCREEN_16X9, DO_NOT_SCALE)
        assert _size(pres) == (405.0, 720.0)


def test_orientation_change_scales_content_to_fit():
    with _new_43() as pres:
        shape = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 100, 100, 200, 100)
        pres.slide_size.orientation = SlideOrientation.PORTRAIT
        assert (shape.x, shape.y, shape.width, shape.height) == (75.0, 232.5, 150.0, 75.0)


# ------------------------------------------------------------------- scaling

def _rect_with_text(pres, size=24):
    shape = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 100, 100, 200, 100)
    shape.text_frame.text = "Hello"
    shape.text_frame.paragraphs[0].portions[0].portion_format.font_height = size
    return shape


def _frame(shape):
    return (round(shape.x, 3), round(shape.y, 3), round(shape.width, 3), round(shape.height, 3))


def test_do_not_scale_leaves_content():
    with _new_43() as pres:
        shape = _rect_with_text(pres)
        pres.slide_size.set_size(360, 270, DO_NOT_SCALE)
        assert _frame(shape) == (100.0, 100.0, 200.0, 100.0)
        assert shape.text_frame.paragraphs[0].portions[0].portion_format.font_height == 24


def test_ensure_fit_shrinks_and_centres():
    with _new_43() as pres:
        shape = _rect_with_text(pres)
        pres.slide_size.set_size(600, 300, ENSURE_FIT)
        # s = min(600/720, 300/540) = 5/9; content centred horizontally
        assert _frame(shape) == (155.556, 55.556, 111.111, 55.556)
        assert shape.text_frame.paragraphs[0].portions[0].portion_format.font_height == pytest.approx(13.33)


def test_ensure_fit_never_grows():
    with _new_43() as pres:
        shape = _rect_with_text(pres)
        pres.slide_size.set_size(1440, 1080, ENSURE_FIT)
        assert _frame(shape) == (460.0, 370.0, 200.0, 100.0)
        assert shape.text_frame.paragraphs[0].portions[0].portion_format.font_height == 24


@pytest.mark.parametrize("width,height,frame", [
    (960, 540, (133.333, 43.333, 266.667, 133.333)),    # grows one way: s = 4/3
    (800, 500, (111.111, 61.111, 222.222, 111.111)),    # grows one way: s = 10/9
    (700, 600, (61.111, 111.111, 222.222, 111.111)),    # grows the other way: s = 10/9
    (1000, 600, (211.111, 111.111, 222.222, 111.111)),  # grows both ways: s = min = 10/9
    (600, 300, (40.0, -20.0, 200.0, 100.0)),            # shrinks: never scaled down
])
def test_maximize_factor(width, height, frame):
    with _new_43() as pres:
        shape = _rect_with_text(pres)
        pres.slide_size.set_size(width, height, MAXIMIZE)
        assert _frame(shape) == frame


def test_preset_with_scaling():
    with _new_43() as pres:
        shape = _rect_with_text(pres)
        pres.slide_size.set_size(SlideSizeType.ON_SCREEN_16X9, ENSURE_FIT)
        assert pres.slide_size.type == SlideSizeType.ON_SCREEN_16X9
        assert _frame(shape) == (165.0, 75.0, 150.0, 75.0)
        assert shape.text_frame.paragraphs[0].portions[0].portion_format.font_height == 18


def test_master_and_layout_stretch_per_axis():
    with _new_43() as pres:
        master_shape = pres.masters[0].shapes[0]
        layout_shape = pres.layout_slides[0].shapes[0]
        before = [_frame(master_shape), _frame(layout_shape)]
        pres.slide_size.set_size(960, 405, ENSURE_FIT)
        sx, sy = 960 / 720, 405 / 540
        for shape, (x, y, w, h) in zip((master_shape, layout_shape), before):
            assert _frame(shape) == pytest.approx((x * sx, y * sy, w * sx, h * sy), abs=0.01)


def test_table_is_scaled():
    with _new_43() as pres:
        table = pres.slides[0].shapes.add_table(50, 200, [100, 100], [30, 30])
        table.rows[0][0].text_frame.text = "cell"
        pres.slide_size.set_size(360, 270, ENSURE_FIT)
        xml = _saved_parts(pres).read("ppt/slides/slide1.xml").decode("utf-8")
        assert xml.count('<a:gridCol w="635000"/>') == 2
        assert xml.count('h="190500"') == 2
        assert 'marL="45720" marR="45720" marT="22860" marB="22860"' in xml
        # the cell text had no size: it gets the scaled default size
        assert '<a:rPr sz="900"/>' in xml


def test_group_children_are_scaled():
    with _new_43() as pres:
        group = pres.slides[0].shapes.add_group_shape()
        child = group.shapes.add_auto_shape(ShapeType.RECTANGLE, 200, 100, 100, 50)
        pres.slide_size.set_size(360, 270, ENSURE_FIT)
        assert _frame(child) == (100.0, 50.0, 50.0, 25.0)


def test_unsized_shape_text_keeps_inherited_size():
    with _new_43() as pres:
        shape = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 100, 100, 200, 100)
        shape.text_frame.text = "no size"
        pres.slide_size.set_size(360, 270, ENSURE_FIT)
        xml = _saved_parts(pres).read("ppt/slides/slide1.xml").decode("utf-8")
        assert '<a:rPr sz="1800"/>' in xml


def test_text_metrics_are_scaled():
    with _new_43() as pres:
        shape = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 100, 100, 200, 100)
        shape.text_frame.text = "metrics"
        fmt = shape.text_frame.paragraphs[0].paragraph_format
        fmt.margin_left = 20
        fmt.indent = -10
        fmt.space_after = -50          # points
        shape.text_frame.text_frame_format.margin_left = 15
        pres.slide_size.set_size(360, 270, ENSURE_FIT)
        assert fmt.margin_left == 10
        assert fmt.indent == -5
        assert fmt.space_after == -25
        assert shape.text_frame.text_frame_format.margin_left == 7.5


def test_scaling_round_trips(tmp_pptx):
    pres = _new_43()
    _rect_with_text(pres)
    pres.slide_size.set_size(SlideSizeType.ON_SCREEN_16X9, ENSURE_FIT)
    pres2 = tmp_pptx(pres)
    shape = pres2.slides[0].shapes[0]
    assert _frame(shape) == (165.0, 75.0, 150.0, 75.0)
    assert pres2.slide_size.type == SlideSizeType.ON_SCREEN_16X9
    pres2.dispose()


# ----------------------------------------------------------- reading a file

def _with_sld_sz(sld_sz, presentation_format="Widescreen"):
    buf = io.BytesIO()
    with Presentation() as pres:
        pres.save(buf, SaveFormat.PPTX)
    src = zipfile.ZipFile(buf)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "ppt/presentation.xml":
                data = re.sub(rb"<p:sldSz\b[^>]*/>", sld_sz.encode(), data)
            elif item.filename == "docProps/app.xml":
                text = data.decode("utf-8-sig")
                text = re.sub(r"<PresentationFormat>.*?</PresentationFormat>",
                              f"<PresentationFormat>{presentation_format}</PresentationFormat>",
                              text)
                data = text.encode("utf-8")
            dst.writestr(item, data)
    out.seek(0)
    return out


@pytest.mark.parametrize("sld_sz,presentation_format,expected", [
    ('<p:sldSz cx="9144000" cy="6858000" type="screen4x3"/>', "Widescreen", SlideSizeType.ON_SCREEN),
    ('<p:sldSz cx="6858000" cy="9144000" type="screen4x3"/>', "Widescreen", SlideSizeType.ON_SCREEN),
    # a type that does not match the stored size is not believed
    ('<p:sldSz cx="9144000" cy="5143500" type="screen4x3"/>', "Widescreen", SlideSizeType.CUSTOM),
    ('<p:sldSz cx="9144000" cy="6858000" type="custom"/>', "Widescreen", SlideSizeType.CUSTOM),
    # widescreen has no type value: recognised by size and PresentationFormat
    ('<p:sldSz cx="12192000" cy="6858000"/>', "Widescreen", SlideSizeType.WIDESCREEN),
    ('<p:sldSz cx="6858000" cy="12192000"/>', "widescreen", SlideSizeType.WIDESCREEN),
    ('<p:sldSz cx="12192000" cy="6858000"/>', "Custom", SlideSizeType.CUSTOM),
    ('<p:sldSz cx="9144000" cy="6858000"/>', "Widescreen", SlideSizeType.CUSTOM),
])
def test_type_read_from_file(sld_sz, presentation_format, expected):
    with Presentation(_with_sld_sz(sld_sz, presentation_format)) as pres:
        assert pres.slide_size.type == expected
