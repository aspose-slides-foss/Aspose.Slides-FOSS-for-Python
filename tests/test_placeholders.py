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


# ------------------------------------------------------------ add_placeholder

def _ph_xml(path, name, part="ppt/slides/slide1.xml"):
    """The <p:nvPr> of the shape called ``name`` in a saved file, as text."""
    import re
    xml = zipfile.ZipFile(path).read(part).decode("utf-8")
    match = re.search(r'name="%s".*?(<p:nvPr\s*/>|<p:nvPr[^>]*>.*?</p:nvPr>)' % re.escape(name), xml, re.S)
    return re.sub(r">\s+<", "><", match.group(1))


def _picture(pres, slide, x=0, y=0, width=10, height=10):
    from conftest import create_test_png
    return slide.shapes.add_picture_frame(ShapeType.RECTANGLE, x, y, width, height,
                                          pres.images.add_image(create_test_png()))


def test_picture_takes_over_an_empty_picture_placeholder(tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, "Picture with Caption"))
    empty = next(s for s in slide.shapes if s.placeholder and s.placeholder.type == PlaceholderType.PICTURE)
    frame = _picture(pres, slide, empty.x, empty.y, empty.width, empty.height)
    assert frame.placeholder is None and frame.is_text_holder is False

    returned = frame.add_placeholder(empty.placeholder)

    assert returned == frame.placeholder
    assert returned != empty.placeholder
    assert _describe(frame) == _describe(empty)
    assert frame.is_text_holder is True
    assert (frame.x, frame.y, frame.width, frame.height) == (empty.x, empty.y, empty.width, empty.height)
    slide.shapes.remove(empty)
    pictures = [s for s in slide.shapes if s.placeholder and s.placeholder.type == PlaceholderType.PICTURE]
    assert pictures == [frame]

    reloaded = tmp_pptx(pres)
    shapes = reloaded.slides[1].shapes
    pictures = [s for s in shapes if s.placeholder and s.placeholder.type == PlaceholderType.PICTURE]
    assert len(pictures) == 1
    assert type(pictures[0]).__name__ == "PictureFrame"
    assert pictures[0].placeholder.index == 1
    reloaded.dispose()


@pytest.mark.parametrize("source_ph, written", [
    ('<p:ph type="title" idx="100"/>', '<p:ph type="title" idx="100"/>'),
    ('<p:ph type="pic" idx="115"/>', '<p:ph type="pic" idx="115"/>'),
    ('<p:ph type="obj" idx="108"/>', '<p:ph idx="108"/>'),
    ('<p:ph/>', '<p:ph/>'),
    ('<p:ph type="body" idx="4294967295"/>', '<p:ph type="body" idx="4294967295"/>'),
    ('<p:ph type="body" idx="-1"/>', '<p:ph type="body" idx="4294967295"/>'),
    ('<p:ph type="body" idx="4294967296"/>', '<p:ph type="body"/>'),
    ('<p:ph type="body" orient="vert" sz="quarter" idx="7"/>', '<p:ph type="body" orient="vert" sz="quarter" idx="7"/>'),
    ('<p:ph type="obj" orient="horz" sz="half" idx="8"/>', '<p:ph sz="half" idx="8"/>'),
    ('<p:ph type="pic" idx="4" hasCustomPrompt="0"/>', '<p:ph type="pic" idx="4"/>'),
    ('<p:ph type="pic" idx="5" hasCustomPrompt="true"/>', '<p:ph type="pic" idx="5" hasCustomPrompt="1"/>'),
    ('<p:ph type="body" idx="40" hasCustomPrompt="1"><p:extLst><p:ext uri="{X}"/></p:extLst></p:ph>',
     '<p:ph type="body" idx="40" hasCustomPrompt="1"/>'),
])
def test_add_placeholder_writes_what_the_source_reads_as(tmp_path, source_ph, written):
    pres = _open_with(tmp_path, [("source", source_ph), ("target", "")])
    shapes = {s.name: s for s in pres.slides[0].shapes}
    shapes["target"].add_placeholder(shapes["source"].placeholder)
    assert _describe(shapes["target"]) == _describe(shapes["source"])
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert _ph_xml(out, "target") == "<p:nvPr>%s</p:nvPr>" % written


def test_add_placeholder_changes_an_existing_placeholder_in_place(tmp_path):
    pres = _open_with(tmp_path, [
        ("source", '<p:ph type="pic" idx="3"/>'),
        ("target", '<p:ph type="body" orient="vert" sz="quarter" idx="9" hasCustomPrompt="1">'
                   '<p:extLst><p:ext uri="{T}"/></p:extLst></p:ph>'),
    ])
    shapes = {s.name: s for s in pres.slides[0].shapes}
    before = shapes["target"].placeholder
    returned = shapes["target"].add_placeholder(shapes["source"].placeholder)
    assert returned == before
    assert (before.type, before.index, before.orientation, before.size) == (
        PlaceholderType.PICTURE, 3, Orientation.HORIZONTAL, PlaceholderSize.FULL)
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert _ph_xml(out, "target") == '<p:nvPr><p:ph type="pic" idx="3"><p:extLst><p:ext uri="{T}"/></p:extLst></p:ph></p:nvPr>'


def test_add_placeholder_goes_first_in_nvpr_and_keeps_the_rest(tmp_path):
    ext = '<p:extLst><p:ext uri="{X}"/></p:extLst>'
    pres = _open_with(tmp_path, [("source", '<p:ph type="body" idx="2"/>'), ("target", ext)])
    shapes = {s.name: s for s in pres.slides[0].shapes}
    shapes["target"].add_placeholder(shapes["source"].placeholder)
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert _ph_xml(out, "target") == '<p:nvPr><p:ph type="body" idx="2"/>%s</p:nvPr>' % ext


def test_add_placeholder_leaves_the_source_alone(tmp_path):
    pres = _open_with(tmp_path, [("source", '<p:ph type="body" orient="vert" idx="2"/>'), ("target", "")])
    shapes = {s.name: s for s in pres.slides[0].shapes}
    source = shapes["source"].placeholder
    shapes["target"].add_placeholder(source)
    shapes["source"].add_placeholder(source)  # copying a placeholder onto itself changes nothing
    assert (source.type, source.index, source.orientation) == (PlaceholderType.BODY, 2, Orientation.VERTICAL)
    assert shapes["target"].placeholder != source
    pres.dispose()


def test_add_placeholder_on_every_shape_kind(tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
    source = slide.shapes[1].placeholder
    shapes = slide.shapes
    kinds = [
        shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10),
        _picture(pres, slide),
        shapes.add_table(0, 0, [50], [20]),
        shapes.add_connector(ShapeType.STRAIGHT_CONNECTOR1, 0, 0, 10, 10),
        shapes.add_group_shape(),
    ]
    for shape in kinds:
        shape.add_placeholder(source)
        assert _describe(shape) == (PlaceholderType.OBJECT, 1, Orientation.HORIZONTAL, PlaceholderSize.FULL)
    reloaded = tmp_pptx(pres)
    described = [_describe(s) for s in reloaded.slides[1].shapes][2:]
    assert described == [(PlaceholderType.OBJECT, 1, Orientation.HORIZONTAL, PlaceholderSize.FULL)] * len(kinds)
    reloaded.dispose()


def test_add_placeholder_from_a_layout_a_master_or_another_presentation(tmp_pptx):
    pres = Presentation()
    slide = pres.slides[0]
    from_layout = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
    from_layout.add_placeholder(_layout(pres, "Title Slide").shapes[0].placeholder)
    from_master = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
    from_master.add_placeholder(pres.masters[0].shapes[1].placeholder)
    from_other = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
    with Presentation() as other:
        other_slide = other.slides.add_empty_slide(_layout(other, "Title and Content"))
        from_other.add_placeholder(other_slide.shapes[0].placeholder)
    assert from_layout.placeholder.type == PlaceholderType.CENTERED_TITLE
    assert (from_master.placeholder.type, from_master.placeholder.index) == (PlaceholderType.BODY, 1)
    assert from_other.placeholder.type == PlaceholderType.TITLE
    reloaded = tmp_pptx(pres)
    assert [_describe(s)[0] for s in reloaded.slides[0].shapes] == [
        PlaceholderType.CENTERED_TITLE, PlaceholderType.BODY, PlaceholderType.TITLE]
    reloaded.dispose()


def test_add_placeholder_on_a_layout_shape(tmp_pptx):
    pres = Presentation()
    layout = _layout(pres, "Blank")
    shape = layout.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
    shape.add_placeholder(_layout(pres, "Picture with Caption").shapes[1].placeholder)
    reloaded = tmp_pptx(pres)
    added = _layout(reloaded, "Blank").shapes[-1]
    assert (added.placeholder.type, added.placeholder.index) == (PlaceholderType.PICTURE, 1)
    reloaded.dispose()


def test_a_grouped_shape_cannot_be_a_placeholder(tmp_path):
    pres = _open_with(tmp_path, [], extra=_OTHER_KINDS)
    slide = pres.slides[0]
    group = next(s for s in slide.shapes if s.name == "group_ph")
    source = group.placeholder
    child = group.shapes[0]
    with pytest.raises(RuntimeError, match="Grouped shape cannot be a placeholder"):
        child.add_placeholder(source)
    assert child.placeholder.type == PlaceholderType.BODY  # unchanged
    new_child = group.shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
    with pytest.raises(RuntimeError, match="Grouped shape cannot be a placeholder"):
        new_child.add_placeholder(source)
    assert new_child.placeholder is None
    pres.dispose()


@pytest.mark.parametrize("argument", [None, "title", PlaceholderType.TITLE])
def test_add_placeholder_needs_a_placeholder(argument):
    with Presentation() as pres:
        shape = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 10, 10)
        with pytest.raises(TypeError, match="must be a placeholder"):
            shape.add_placeholder(argument)
        assert shape.placeholder is None


# ------------------------------------------------------------ remove_placeholder

def test_remove_placeholder_makes_the_shape_an_ordinary_shape(tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
    title = slide.shapes[0]
    title.text_frame.text = "Hello"
    before = title.placeholder
    title.remove_placeholder()
    assert title.placeholder is None
    assert title.is_text_holder is False
    assert title.text_frame.text == "Hello"
    # A Placeholder read earlier keeps what it read.
    assert (before.type, before.index) == (PlaceholderType.TITLE, 0)
    reloaded = tmp_pptx(pres)
    shape = reloaded.slides[1].shapes[0]
    assert (shape.name, shape.placeholder, shape.text_frame.text) == ("Title 1", None, "Hello")
    reloaded.dispose()


def test_remove_placeholder_does_not_copy_the_inherited_position():
    with Presentation() as pres:
        slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
        title = slide.shapes[0]
        assert title.width > 0
        title.remove_placeholder()
        assert (title.x, title.y, title.width, title.height) == (0, 0, 0, 0)


def test_remove_placeholder_keeps_the_rest_of_nvpr(tmp_path):
    ext = '<p:extLst><p:ext uri="{X}"/></p:extLst>'
    pres = _open_with(tmp_path, [("with_ext", '<p:ph type="body" idx="2"/>' + ext)])
    shape = next(s for s in pres.slides[0].shapes if s.name == "with_ext")
    shape.remove_placeholder()
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert _ph_xml(out, "with_ext") == "<p:nvPr>%s</p:nvPr>" % ext


def test_remove_placeholder_on_a_shape_that_is_not_one_does_nothing(tmp_path):
    pres = _open_with(tmp_path, [("plain", "")])
    shape = next(s for s in pres.slides[0].shapes if s.name == "plain")
    shape.remove_placeholder()
    shape.remove_placeholder()
    assert shape.placeholder is None
    pres.dispose()


def test_remove_placeholder_on_every_shape_kind_and_a_group_child(tmp_path, tmp_pptx):
    pres = _open_with(tmp_path, [], extra=_OTHER_KINDS)
    shapes = {s.name: s for s in pres.slides[0].shapes}
    child = shapes["group_ph"].shapes[0]
    for shape in (shapes["pic_ph"], shapes["connector_ph"], shapes["group_ph"], child):
        shape.remove_placeholder()
        assert shape.placeholder is None
    reloaded = tmp_pptx(pres)
    assert [s.placeholder for s in reloaded.slides[0].shapes] == [None, None, None]
    assert reloaded.slides[0].shapes[2].shapes[0].placeholder is None
    reloaded.dispose()


def test_remove_placeholder_on_layout_and_master_shapes(tmp_pptx):
    pres = Presentation()
    _layout(pres, "Title Slide").shapes[0].remove_placeholder()
    pres.masters[0].shapes[0].remove_placeholder()
    reloaded = tmp_pptx(pres)
    assert _layout(reloaded, "Title Slide").shapes[0].placeholder is None
    assert reloaded.masters[0].shapes[0].placeholder is None
    reloaded.dispose()


def test_add_after_remove_placeholder(tmp_pptx):
    pres = Presentation()
    slide = pres.slides.add_empty_slide(_layout(pres, "Title and Content"))
    body = slide.shapes[1]
    source = slide.shapes[0].placeholder
    body.remove_placeholder()
    body.add_placeholder(source)
    assert body.placeholder.type == PlaceholderType.TITLE
    reloaded = tmp_pptx(pres)
    assert reloaded.slides[1].shapes[1].placeholder.type == PlaceholderType.TITLE
    reloaded.dispose()
