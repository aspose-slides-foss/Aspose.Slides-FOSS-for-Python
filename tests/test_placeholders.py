"""Tests for Shape.placeholder, Placeholder, PlaceholderType and PlaceholderSize."""
import io
import zipfile

import pytest

from aspose.slides_foss import (
    IPlaceholder,
    Orientation,
    Placeholder,
    PlaceholderSize,
    PlaceholderType,
    Presentation,
    ShapeType,
)
from aspose.slides_foss.export import SaveFormat


def _layout(pres, name):
    return next(layout for layout in pres.layout_slides if layout.name == name)


def _describe(shape):
    ph = shape.placeholder
    if ph is None:
        return None
    return (ph.type, ph.index, ph.orientation, ph.size)


# ------------------------------------------------------------ the user story

def test_find_title_and_body_by_looping_over_shapes():
    with Presentation() as pres:
        slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
        slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 10, 10, 50, 50)
        title = next(s for s in slide.shapes
                     if s.placeholder is not None and s.placeholder.type == PlaceholderType.TITLE)
        body = next(s for s in slide.shapes
                    if s.placeholder is not None and s.placeholder.type == PlaceholderType.OBJECT)
        assert title.name == "Title 1"
        assert body.name == "Content Placeholder 2"
        assert slide.shapes[2].placeholder is None


@pytest.mark.parametrize("layout_name, expected", [
    ("Title Slide", [(PlaceholderType.CENTERED_TITLE, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL),
                     (PlaceholderType.SUBTITLE, 1, Orientation.HORIZONTAL, PlaceholderSize.FULL)]),
    ("Title and Content", [(PlaceholderType.TITLE, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL),
                           (PlaceholderType.OBJECT, 1, Orientation.HORIZONTAL, PlaceholderSize.FULL)]),
    ("Two Content", [(PlaceholderType.TITLE, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL),
                     (PlaceholderType.OBJECT, 1, Orientation.HORIZONTAL, PlaceholderSize.HALF),
                     (PlaceholderType.OBJECT, 2, Orientation.HORIZONTAL, PlaceholderSize.HALF)]),
    ("Vertical Title and Text", [(PlaceholderType.TITLE, 0, Orientation.VERTICAL, PlaceholderSize.FULL),
                                 (PlaceholderType.BODY, 1, Orientation.VERTICAL, PlaceholderSize.FULL)]),
    ("Picture with Caption", [(PlaceholderType.TITLE, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL),
                              (PlaceholderType.PICTURE, 1, Orientation.HORIZONTAL, PlaceholderSize.FULL),
                              (PlaceholderType.BODY, 2, Orientation.HORIZONTAL, PlaceholderSize.HALF)]),
    ("Blank", []),
])
def test_placeholders_of_slides_made_from_layouts(layout_name, expected, tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, layout_name))
    assert [_describe(s) for s in slide.shapes] == expected
    reloaded = tmp_pptx(pres)
    assert [_describe(s) for s in reloaded.slides[1].shapes] == expected
    reloaded.dispose()


def test_layout_master_and_notes_shapes_report_placeholders():
    with Presentation() as pres:
        layout = _layout(pres, "Title and Content")
        assert [_describe(s)[0] for s in layout.shapes] == [
            PlaceholderType.TITLE, PlaceholderType.OBJECT, PlaceholderType.DATE_AND_TIME,
            PlaceholderType.FOOTER, PlaceholderType.SLIDE_NUMBER]
        master_types = [s.placeholder.type for s in pres.masters[0].shapes]
        assert master_types == [PlaceholderType.TITLE, PlaceholderType.BODY, PlaceholderType.DATE_AND_TIME,
                                PlaceholderType.FOOTER, PlaceholderType.SLIDE_NUMBER]
        notes = pres.slides[0].notes_slide_manager.add_notes_slide()
        assert [s.placeholder.type for s in notes.shapes][:2] == [
            PlaceholderType.SLIDE_IMAGE, PlaceholderType.BODY]


def test_shapes_that_are_not_placeholders_return_none():
    from conftest import create_test_png
    with Presentation() as pres:
        shapes = pres.slides[0].shapes
        added = [
            shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10),
            shapes.add_connector(ShapeType.STRAIGHT_CONNECTOR1, 0, 0, 10, 10),
            shapes.add_group_shape(),
            shapes.add_table(0, 0, [50], [20]),
            shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 10, 10,
                                     pres.images.add_image(create_test_png())),
        ]
        assert [s.placeholder for s in added] == [None] * len(added)


# ------------------------------------------------------ placeholders in XML

_SP = ('<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="{name}"/><p:cNvSpPr/><p:nvPr>{ph}</p:nvPr></p:nvSpPr>'
       '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm>'
       '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp>')

_OTHER_KINDS = (
    '<p:pic><p:nvPicPr><p:cNvPr id="300" name="pic_ph"/><p:cNvPicPr/><p:nvPr><p:ph type="pic" idx="20"/></p:nvPr></p:nvPicPr>'
    '<p:blipFill/><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm></p:spPr></p:pic>'
    '<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="301" name="connector_ph"/><p:cNvCxnSpPr/><p:nvPr><p:ph type="body" idx="22"/></p:nvPr></p:nvCxnSpPr>'
    '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="0"/></a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom></p:spPr></p:cxnSp>'
    '<p:grpSp><p:nvGrpSpPr><p:cNvPr id="302" name="group_ph"/><p:cNvGrpSpPr/><p:nvPr><p:ph type="obj" idx="23"/></p:nvPr></p:nvGrpSpPr>'
    '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/><a:chOff x="0" y="0"/><a:chExt cx="914400" cy="457200"/></a:xfrm></p:grpSpPr>'
    + _SP.format(id=303, name="child_ph", ph='<p:ph type="body" idx="24"/>') + '</p:grpSp>'
)


def _open_with(tmp_path, phs, extra=""):
    """A presentation whose first slide holds one rectangle per ``(name, ph)``."""
    with Presentation() as pres:
        buf = io.BytesIO()
        pres.save(buf, SaveFormat.PPTX)
    zin = zipfile.ZipFile(buf)
    shapes = "".join(_SP.format(id=100 + i, name=name, ph=ph) for i, (name, ph) in enumerate(phs))
    path = tmp_path / "placeholders.pptx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = zin.read(item)
            if item == "ppt/slides/slide1.xml":
                data = data.decode("utf-8").replace("</p:spTree>", shapes + extra + "</p:spTree>", 1).encode("utf-8")
            zout.writestr(item, data)
    return Presentation(str(path))


@pytest.mark.parametrize("xml_type, expected", [
    ("title", PlaceholderType.TITLE), ("body", PlaceholderType.BODY),
    ("ctrTitle", PlaceholderType.CENTERED_TITLE), ("subTitle", PlaceholderType.SUBTITLE),
    ("dt", PlaceholderType.DATE_AND_TIME), ("sldNum", PlaceholderType.SLIDE_NUMBER),
    ("ftr", PlaceholderType.FOOTER), ("hdr", PlaceholderType.HEADER),
    ("obj", PlaceholderType.OBJECT), ("chart", PlaceholderType.CHART),
    ("tbl", PlaceholderType.TABLE), ("clipArt", PlaceholderType.CLIP_ART),
    ("dgm", PlaceholderType.DIAGRAM), ("media", PlaceholderType.MEDIA),
    ("sldImg", PlaceholderType.SLIDE_IMAGE), ("pic", PlaceholderType.PICTURE),
])
def test_every_placeholder_type(tmp_path, xml_type, expected):
    pres = _open_with(tmp_path, [("p", f'<p:ph type="{xml_type}" idx="5"/>')])
    ph = next(s for s in pres.slides[0].shapes if s.name == "p").placeholder
    assert (ph.type, ph.index) == (expected, 5)
    pres.dispose()


@pytest.mark.parametrize("ph, expected", [
    ('<p:ph/>', (PlaceholderType.OBJECT, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL)),
    ('<p:ph type="body" orient="vert" sz="quarter" idx="7"/>',
     (PlaceholderType.BODY, 7, Orientation.VERTICAL, PlaceholderSize.QUARTER)),
    ('<p:ph orient="horz" sz="half" idx="8"/>',
     (PlaceholderType.OBJECT, 8, Orientation.HORIZONTAL, PlaceholderSize.HALF)),
    ('<p:ph type="body" idx="4294967295"/>',
     (PlaceholderType.BODY, 4294967295, Orientation.HORIZONTAL, PlaceholderSize.FULL)),
    # idx is an unsignedInt: out-of-range integers wrap into it
    ('<p:ph type="body" idx="-1"/>', (PlaceholderType.BODY, 4294967295, Orientation.HORIZONTAL, PlaceholderSize.FULL)),
    ('<p:ph type="body" idx="4294967296"/>', (PlaceholderType.BODY, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL)),
    # values the schema does not allow read as the defaults
    ('<p:ph type="foo" orient="diag" sz="huge" idx="abc"/>',
     (PlaceholderType.OBJECT, 0, Orientation.HORIZONTAL, PlaceholderSize.FULL)),
])
def test_attribute_defaults_and_odd_values(tmp_path, ph, expected):
    pres = _open_with(tmp_path, [("p", ph)])
    shape = next(s for s in pres.slides[0].shapes if s.name == "p")
    assert _describe(shape) == expected
    pres.dispose()


def test_every_shape_kind_can_be_a_placeholder(tmp_path):
    pres = _open_with(tmp_path, [], extra=_OTHER_KINDS)
    shapes = {s.name: s for s in pres.slides[0].shapes}
    assert type(shapes["pic_ph"]).__name__ == "PictureFrame"
    assert _describe(shapes["pic_ph"])[:2] == (PlaceholderType.PICTURE, 20)
    assert type(shapes["connector_ph"]).__name__ == "Connector"
    assert _describe(shapes["connector_ph"])[:2] == (PlaceholderType.BODY, 22)
    assert type(shapes["group_ph"]).__name__ == "GroupShape"
    assert _describe(shapes["group_ph"])[:2] == (PlaceholderType.OBJECT, 23)
    assert _describe(shapes["group_ph"].shapes[0])[:2] == (PlaceholderType.BODY, 24)
    pres.dispose()


def test_type_is_read_from_the_shape_not_inherited_from_the_layout():
    with Presentation() as pres:
        slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
        # the layout's content placeholder carries no type either; the master's
        # matching placeholder is "body", which is not inherited
        assert slide.shapes[1].placeholder.type == PlaceholderType.OBJECT


# --------------------------------------------------------- object behaviour

def test_placeholder_object_behaviour():
    with Presentation() as pres:
        slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
        other = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
        a, b = slide.shapes[0].placeholder, slide.shapes[0].placeholder
        assert isinstance(a, Placeholder) and isinstance(a, IPlaceholder)
        assert a is not b and a == b and hash(a) == hash(b)
        # same values on another slide is another placeholder
        assert a != other.shapes[0].placeholder
        with pytest.raises(TypeError):
            Placeholder()
        with pytest.raises(AttributeError):
            a.index = 3
        with pytest.raises(AttributeError):
            a.type = PlaceholderType.BODY


def test_enumerations():
    assert [m.name for m in PlaceholderType] == [
        "TITLE", "BODY", "CENTERED_TITLE", "SUBTITLE", "DATE_AND_TIME", "SLIDE_NUMBER", "FOOTER",
        "HEADER", "OBJECT", "CHART", "TABLE", "CLIP_ART", "DIAGRAM", "MEDIA", "SLIDE_IMAGE", "PICTURE"]
    assert [m.name for m in PlaceholderSize] == ["FULL", "HALF", "QUARTER"]


# ------------------------------------------------------------ is_text_holder
#
# A text holder is a placeholder shape: the text it contains does not matter,
# and no shape that is not a placeholder is one.

_SP_PR = ('<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="457200"/></a:xfrm>'
          '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>')
_TEXT = '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="en-US"/><a:t>hello</a:t></a:r></a:p></p:txBody>'
_EMPTY = '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="en-US"/></a:p></p:txBody>'


def _text_shape(i, name, ph, body, txbox=""):
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr{txbox}/><p:nvPr>{ph}</p:nvPr>'
            f'</p:nvSpPr>{_SP_PR}{body}</p:sp>')


@pytest.mark.parametrize("name, ph, body, txbox, expected", [
    ("ph_with_text", '<p:ph type="body" idx="1"/>', _TEXT, "", True),
    ("ph_empty_text_frame", '<p:ph type="body" idx="2"/>', _EMPTY, "", True),
    ("ph_no_text_frame", '<p:ph type="body" idx="3"/>', "", "", True),
    ("ph_picture_type", '<p:ph type="pic" idx="4"/>', "", "", True),
    ("plain_with_text", "", _TEXT, "", False),
    ("plain_empty_text_frame", "", _EMPTY, "", False),
    ("plain_no_text_frame", "", "", "", False),
    ("text_box_with_text", "", _TEXT, ' txBox="1"', False),
])
def test_is_text_holder_means_placeholder_not_text(tmp_path, name, ph, body, txbox, expected):
    pres = _open_with(tmp_path, [], extra=_text_shape(400, name, ph, body, txbox))
    shape = next(s for s in pres.slides[0].shapes if s.name == name)
    assert shape.is_text_holder is expected
    assert shape.is_text_holder == (shape.placeholder is not None)
    pres.dispose()


def test_is_text_holder_for_every_shape_kind(tmp_path):
    pres = _open_with(tmp_path, [], extra=_OTHER_KINDS)
    holders = {s.name: s.is_text_holder for s in pres.slides[0].shapes}
    assert holders["pic_ph"] is True
    assert holders["connector_ph"] is True
    assert holders["group_ph"] is True
    assert pres.slides[0].shapes[-1].shapes[0].is_text_holder is True  # child of the group
    pres.dispose()
    with Presentation() as pres:
        from conftest import create_test_png
        shapes = pres.slides[0].shapes
        added = [
            shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10),
            shapes.add_connector(ShapeType.STRAIGHT_CONNECTOR1, 0, 0, 10, 10),
            shapes.add_group_shape(),
            shapes.add_table(0, 0, [50], [20]),
            shapes.add_picture_frame(ShapeType.RECTANGLE, 0, 0, 10, 10,
                                     pres.images.add_image(create_test_png())),
        ]
        assert [s.is_text_holder for s in added] == [False] * len(added)


def test_is_text_holder_does_not_follow_text_changes(tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
    title, body = slide.shapes[0], slide.shapes[1]
    rect = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 50, 50)
    assert (title.is_text_holder, body.is_text_holder, rect.is_text_holder) == (True, True, False)
    title.text_frame.text = "Filled"
    body.text_frame.text = ""
    rect.text_frame.text = "Some text"
    assert (title.is_text_holder, body.is_text_holder, rect.is_text_holder) == (True, True, False)
    reloaded = tmp_pptx(pres)
    shapes = reloaded.slides[1].shapes
    assert [s.is_text_holder for s in shapes] == [True, True, False]
    reloaded.dispose()


def test_is_text_holder_on_layouts_and_masters():
    with Presentation() as pres:
        for layout in pres.layout_slides:
            for shape in layout.shapes:
                assert shape.is_text_holder == (shape.placeholder is not None)
        assert all(s.is_text_holder for s in pres.masters[0].shapes)
