"""Tests for Presentation.videos, Video, VideoCollection, ShapeCollection.add_video_frame and VideoFrame."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import (
    IVideo,
    IVideoFrame,
    LoadingStreamBehavior,
    PictureFrame,
    Presentation,
    ShapeType,
    Video,
    VideoFrame,
)
from aspose.slides_foss.export import SaveFormat
from conftest import create_test_png

# Only the first bytes matter to the library: they say what kind of video it is.
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64
WMV = bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C") + b"\x00" * 64
AVI = b"RIFF\x40\x00\x00\x00AVI LIST" + b"\x00" * 64
OTHER = b"\x1aE\xdf\xa3 matroska" + b"\x00" * 64


def _parts(path):
    return zipfile.ZipFile(path).namelist()


def _read(path, part):
    return zipfile.ZipFile(path).read(part).decode("utf-8")


def _rels(path, part="ppt/slides/_rels/slide1.xml.rels"):
    """{rel id: (type suffix, target)}"""
    xml = _read(path, part)
    out = {}
    for rel in re.findall(r"<Relationship [^>]+>", xml):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', rel))
        out[attrs["Id"]] = (attrs["Type"].rsplit("/", 1)[-1], attrs["Target"])
    return out


# ------------------------------------------------------------ the user story

def test_embed_a_video_and_set_its_cover(tmp_pptx):
    pres = Presentation()
    video = pres.videos.add_video(MP4)
    frame = pres.slides[0].shapes.add_video_frame(50, 60, 320, 240, video)
    cover = pres.images.add_image(create_test_png())
    frame.picture_format.picture.image = cover

    assert isinstance(frame, VideoFrame) and isinstance(frame, PictureFrame)
    assert frame.embedded_video is video
    assert frame.picture_format.picture.image is cover
    assert (frame.x, frame.y, frame.width, frame.height) == (50, 60, 320, 240)

    reloaded = tmp_pptx(pres)
    shape = reloaded.slides[0].shapes[0]
    assert type(shape) is VideoFrame
    assert len(reloaded.videos) == 1
    assert shape.embedded_video is reloaded.videos[0]
    assert bytes(shape.embedded_video.binary_data) == MP4
    assert shape.embedded_video.content_type == "video/mp4"
    assert bytes(shape.picture_format.picture.image.binary_data) == create_test_png()
    reloaded.dispose()


# ------------------------------------------------------------ Video and VideoCollection

@pytest.mark.parametrize("data, content_type", [
    (MP4, "video/mp4"), (WMV, "video/x-ms-wmv"), (AVI, "video/avi"),
    (OTHER, "video/unknown"), (b"not a video", "video/unknown"),
])
def test_content_type_comes_from_the_data(data, content_type):
    with Presentation() as pres:
        assert pres.videos.add_video(data).content_type == content_type


def test_add_video_from_bytes_a_stream_or_another_video():
    with Presentation() as pres, Presentation() as other:
        from_bytes = pres.videos.add_video(MP4)
        from_bytearray = pres.videos.add_video(bytearray(WMV))
        from_stream = pres.videos.add_video(io.BytesIO(AVI), LoadingStreamBehavior.READ_STREAM_AND_RELEASE)
        foreign = other.videos.add_video(OTHER)
        copied = pres.videos.add_video(foreign)
        assert [v.content_type for v in pres.videos] == ["video/mp4", "video/x-ms-wmv", "video/avi", "video/unknown"]
        assert copied is not foreign and bytes(copied.binary_data) == OTHER
        assert pres.videos[1] is from_bytearray and from_stream in pres.videos
        assert len(pres.videos) == len(pres.videos.as_i_collection) == 4
        assert list(pres.videos.as_i_enumerable) == list(pres.videos)
        assert from_bytes.binary_data == list(MP4)


def test_adding_the_same_data_again_returns_the_video_already_there():
    with Presentation() as pres:
        video = pres.videos.add_video(MP4)
        assert pres.videos.add_video(bytearray(MP4)) is video
        assert pres.videos.add_video(io.BytesIO(MP4), LoadingStreamBehavior.KEEP_LOCKED) is video
        assert pres.videos.add_video(video) is video
        assert len(pres.videos) == 1


@pytest.mark.parametrize("args", [
    (None,), (5,), (list(MP4),), (io.BytesIO(MP4),), (MP4, LoadingStreamBehavior.KEEP_LOCKED),
    (io.BytesIO(MP4), None), ("clip.mp4",), (),
])
def test_add_video_rejects_other_arguments(args):
    with Presentation() as pres:
        with pytest.raises(TypeError):
            pres.videos.add_video(*args)
        assert len(pres.videos) == 0


def test_a_video_is_read_only_and_has_no_public_constructor():
    with Presentation() as pres:
        video = pres.videos.add_video(MP4)
        assert isinstance(video, IVideo)
        stream = video.get_stream()
        assert stream.read() == MP4 and video.get_stream() is not stream
        video.binary_data[0] = 99  # a copy
        assert video.binary_data[0] == MP4[0]
        with pytest.raises(AttributeError):
            video.content_type = "video/avi"
    with pytest.raises(TypeError):
        Video()


def test_a_video_no_frame_shows_is_not_saved(tmp_path):
    pres = Presentation()
    pres.videos.add_video(MP4)
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert not [p for p in _parts(out) if p.startswith("ppt/media/media")]
    with Presentation(str(out)) as reopened:
        assert len(reopened.videos) == 0


# ------------------------------------------------------------ add_video_frame

def test_add_video_frame_writes_the_video_parts_and_relationships(tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(MP4))
    assert frame.name == "New video"
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()

    assert "ppt/media/media1.mp4" in _parts(out)
    assert zipfile.ZipFile(out).read("ppt/media/media1.mp4") == MP4
    assert '<Default Extension="mp4" ContentType="video/mp4"/>' in _read(out, "[Content_Types].xml")
    rels = _rels(out)
    slide = re.sub(r">\s+<", "><", _read(out, "ppt/slides/slide1.xml"))
    pic = re.search(r"<p:pic>.*?</p:pic>", slide).group(0)
    video_id = re.search(r'<a:videoFile r:link="(rId\d+)"/>', pic).group(1)
    media_id = re.search(r'<p14:media [^>]*r:embed="(rId\d+)"/>', pic).group(1)
    cover_id = re.search(r'<a:blip r:embed="(rId\d+)"/>', pic).group(1)
    assert rels[video_id] == ("video", "../media/media1.mp4")
    assert rels[media_id] == ("media", "../media/media1.mp4")
    assert rels[cover_id][0] == "image"
    assert '<a:hlinkClick action="ppaction://media"/>' in pic
    # a:videoFile, then the extension list that holds p14:media
    assert re.search(r"<p:nvPr><a:videoFile [^>]*/><p:extLst><p:ext uri=\"\{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230\}\">", pic)
    assert "<p:timing" not in slide


def test_a_frame_shows_a_default_cover_until_one_is_set():
    with Presentation() as pres:
        frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(MP4))
        default = frame.picture_format.picture.image
        assert default.content_type == "image/x-emf"  # a vector picture, sharp at any frame size
        assert bytes(default.binary_data[40:44]) == b" EMF"
        second = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(WMV))
        assert second.picture_format.picture.image is default  # one shared picture


def test_frames_of_one_video_share_its_part(tmp_path):
    pres = Presentation()
    video = pres.videos.add_video(MP4)
    shapes = pres.slides[0].shapes
    shapes.add_video_frame(0, 0, 100, 80, video)
    shapes.add_video_frame(120, 0, 100, 80, video)
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert [p for p in _parts(out) if p.startswith("ppt/media/media")] == ["ppt/media/media1.mp4"]
    rels = _rels(out)
    assert sorted(t for t, _ in rels.values() if t in ("video", "media")) == ["media", "video"]


def test_each_video_gets_its_own_numbered_part(tmp_path):
    pres = Presentation()
    shapes = pres.slides[0].shapes
    for data in (MP4, WMV, AVI, OTHER):
        shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(data))
    out = tmp_path / "out.pptx"
    pres.save(str(out), SaveFormat.PPTX)
    pres.dispose()
    assert sorted(p for p in _parts(out) if p.startswith("ppt/media/media")) == [
        "ppt/media/media1.mp4", "ppt/media/media2.wmv", "ppt/media/media3.avi", "ppt/media/media4.video"]
    types = _read(out, "[Content_Types].xml")
    for ext, ctype in (("wmv", "video/x-ms-wmv"), ("avi", "video/avi"), ("video", "video/unknown")):
        assert '<Default Extension="%s" ContentType="%s"/>' % (ext, ctype) in types


@pytest.mark.parametrize("video", [None, "clip.mp4", MP4, 3])
def test_add_video_frame_needs_a_video(video):
    with Presentation() as pres:
        with pytest.raises(TypeError, match="must be a Video"):
            pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, video)
        assert len(pres.slides[0].shapes) == 0


def test_a_video_of_another_presentation_must_be_added_first():
    with Presentation() as pres, Presentation() as other:
        foreign = other.videos.add_video(MP4)
        with pytest.raises(RuntimeError, match="another presentation"):
            pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, foreign)
        frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(foreign))
        assert frame.embedded_video is pres.videos[0]


def test_add_video_frame_on_a_layout_and_in_a_group(tmp_pptx):
    pres = Presentation()
    layout_frame = pres.layout_slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(MP4))
    group = pres.slides[0].shapes.add_group_shape()
    group.shapes.add_video_frame(10, 10, 100, 80, pres.videos.add_video(WMV))
    assert layout_frame.embedded_video.content_type == "video/mp4"
    reloaded = tmp_pptx(pres)
    assert type(reloaded.layout_slides[0].shapes[-1]) is VideoFrame
    child = reloaded.slides[0].shapes[0].shapes[0]
    assert type(child) is VideoFrame and child.embedded_video.content_type == "video/x-ms-wmv"
    reloaded.dispose()


# ------------------------------------------------------------ VideoFrame.embedded_video

def test_embedded_video_can_be_replaced(tmp_pptx):
    pres = Presentation()
    mp4, wmv = pres.videos.add_video(MP4), pres.videos.add_video(WMV)
    frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, mp4)
    frame.embedded_video = wmv
    assert frame.embedded_video is wmv
    reloaded = tmp_pptx(pres)
    assert reloaded.slides[0].shapes[0].embedded_video.content_type == "video/x-ms-wmv"
    reloaded.dispose()


def test_embedded_video_rejects_none_and_foreign_videos():
    with Presentation() as pres, Presentation() as other:
        video = pres.videos.add_video(MP4)
        frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, video)
        with pytest.raises(TypeError):
            frame.embedded_video = None
        with pytest.raises(RuntimeError, match="another presentation"):
            frame.embedded_video = other.videos.add_video(WMV)
        assert frame.embedded_video is video


def test_as_i_picture_frame():
    with Presentation() as pres:
        frame = pres.slides[0].shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(MP4))
        assert isinstance(frame, IVideoFrame)
        assert frame.as_i_picture_frame is frame


# ------------------------------------------------------------ reading decks

_PIC = (
    '<p:pic><p:nvPicPr><p:cNvPr id="{id}" name="{name}"><a:hlinkClick r:id="" action="ppaction://media"/></p:cNvPr>'
    '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr>{nvpr}</p:nvPr></p:nvPicPr>'
    '<p:blipFill><a:blip r:embed="rIdCover"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
    '<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="914400" cy="685800"/></a:xfrm>'
    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
_P14 = ('<p:extLst><p:ext uri="{{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}}">'
        '<p14:media xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" r:embed="{media}"/></p:ext></p:extLst>')
_REL = '<Relationship Id="{id}" Type="{type}" Target="{target}"{mode}/>'
_T = {"video": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/video",
      "media": "http://schemas.microsoft.com/office/2007/relationships/media",
      "image": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"}


def _deck_with_videos(tmp_path):
    """A deck as PowerPoint writes it: an embedded video, a linked one and a picture."""
    with Presentation() as pres:
        buf = io.BytesIO()
        pres.save(buf, SaveFormat.PPTX)
    zin = zipfile.ZipFile(buf)
    shapes = (_PIC.format(id=10, name="embedded", nvpr='<a:videoFile r:link="rIdV"/>' + _P14.format(media="rIdM"))
              + _PIC.format(id=11, name="linked", nvpr='<a:videoFile r:link="rIdL"/>')
              + _PIC.format(id=12, name="picture", nvpr=""))
    rels = "".join([
        _REL.format(id="rIdV", type=_T["video"], target="../media/media1.mp4", mode=""),
        _REL.format(id="rIdM", type=_T["media"], target="../media/media1.mp4", mode=""),
        _REL.format(id="rIdL", type=_T["video"], target="file:///C:/videos/clip.mp4", mode=' TargetMode="External"'),
        _REL.format(id="rIdCover", type=_T["image"], target="../media/image1.png", mode=""),
    ])
    path = tmp_path / "videos.pptx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = zin.read(item)
            if item == "ppt/slides/slide1.xml":
                data = data.decode("utf-8").replace("</p:spTree>", shapes + "</p:spTree>", 1).encode("utf-8")
            elif item == "ppt/slides/_rels/slide1.xml.rels":
                data = data.decode("utf-8").replace("</Relationships>", rels + "</Relationships>").encode("utf-8")
            elif item == "[Content_Types].xml":
                types = data.decode("utf-8")
                added = '<Default Extension="mp4" ContentType="video/mp4"/>'
                if 'Extension="png"' not in types:
                    added += '<Default Extension="png" ContentType="image/png"/>'
                data = types.replace("<Default ", added + "<Default ", 1).encode("utf-8")
            zout.writestr(item, data)
        zout.writestr("ppt/media/media1.mp4", MP4)
        zout.writestr("ppt/media/image1.png", create_test_png())
    return path


def test_a_loaded_video_is_a_video_frame(tmp_path):
    with Presentation(str(_deck_with_videos(tmp_path))) as pres:
        shapes = {s.name: s for s in pres.slides[0].shapes}
        assert type(shapes["embedded"]) is VideoFrame
        assert type(shapes["linked"]) is VideoFrame
        assert type(shapes["picture"]) is PictureFrame
        assert len(pres.videos) == 1 and pres.videos[0].content_type == "video/mp4"
        assert shapes["embedded"].embedded_video is pres.videos[0]
        assert shapes["linked"].embedded_video is None  # a linked video is not embedded
        assert shapes["embedded"].picture_format.picture.image.content_type == "image/png"


def test_images_leave_out_the_videos(tmp_path):
    with Presentation(str(_deck_with_videos(tmp_path))) as pres:
        assert [i.content_type for i in pres.images] == ["image/png"]


def test_a_loaded_video_frame_survives_a_round_trip(tmp_path, tmp_pptx):
    pres = Presentation(str(_deck_with_videos(tmp_path)))
    reloaded = tmp_pptx(pres)
    shapes = {s.name: s for s in reloaded.slides[0].shapes}
    assert bytes(shapes["embedded"].embedded_video.binary_data) == MP4
    reloaded.dispose()
