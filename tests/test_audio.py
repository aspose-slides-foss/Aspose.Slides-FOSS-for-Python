"""Tests for Presentation.audios, Audio, AudioCollection, ShapeCollection.add_audio_frame_embedded
and AudioFrame, including play_mode, and for the media effects of the animation timeline."""
import io
import re
import zipfile

import pytest

from aspose.slides_foss import (
    AudioFrame,
    AudioPlayModePreset,
    IAudio,
    IAudioFrame,
    LoadingStreamBehavior,
    PictureFrame,
    Presentation,
    ShapeType,
    Audio,
)
from aspose.slides_foss.animation import EffectTriggerType, EffectType, EffectSubtype
from aspose.slides_foss.export import SaveFormat

# Only the first bytes matter to the library: they say what kind of sound it is.
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64
WMA = bytes.fromhex("3026B2758E66CF11A6D900AA0062CE6C") + b"\x01" * 64
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"\x00" * 64
MP3_NO_TAG = b"\xff\xfb\x50\xc4" + b"\x00" * 64
M4A = b"\x00\x00\x00\x1cftypM4A \x00\x00\x02\x00" + b"\x00" * 64
OGG = b"OggS\x00\x02" + b"\x00" * 64
MP4_VIDEO = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00" + b"\x00" * 64


def _slide_xml(path, part="ppt/slides/slide1.xml"):
    return re.sub(r">\s+<", "><", zipfile.ZipFile(path).read(part).decode("utf-8"))


def _timing(path, part="ppt/slides/slide1.xml"):
    match = re.search(r"<p:timing>.*</p:timing>", _slide_xml(path, part))
    return match.group(0) if match else ""


def _save(pres, tmp_path, name="out.pptx"):
    out = tmp_path / name
    pres.save(str(out), SaveFormat.PPTX)
    return out


# ------------------------------------------------------------ the user story

def test_a_sound_that_starts_when_the_slide_opens(tmp_pptx):
    pres = Presentation()
    audio = pres.audios.add_audio(MP3)
    frame = pres.slides[0].shapes.add_audio_frame_embedded(50, 60, 40, 40, audio)
    frame.play_mode = AudioPlayModePreset.AUTO

    assert isinstance(frame, AudioFrame) and isinstance(frame, PictureFrame)
    assert frame.embedded_audio is audio and frame.embedded
    assert frame.play_mode == AudioPlayModePreset.AUTO
    effects = list(pres.slides[0].timeline.main_sequence)
    assert [(e.type, e.timing.trigger_type) for e in effects] == [
        (EffectType.MEDIA_PLAY, EffectTriggerType.AFTER_PREVIOUS)]

    reloaded = tmp_pptx(pres)
    shape = reloaded.slides[0].shapes[0]
    assert type(shape) is AudioFrame
    assert shape.play_mode == AudioPlayModePreset.AUTO
    assert shape.embedded_audio is reloaded.audios[0]
    assert bytes(shape.embedded_audio.binary_data) == MP3
    reloaded.dispose()


def test_auto_starts_with_the_slide_and_at_powerpoints_volume(tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    frame.play_mode = AudioPlayModePreset.AUTO
    timing = _timing(_save(pres, tmp_path))
    pres.dispose()
    # the click group starts when the main sequence begins, with no delay
    assert re.search(r'nodeType="clickPar"><p:stCondLst><p:cond delay="indefinite"/>'
                     r'<p:cond evt="onBegin" delay="0"><p:tn val="\d+"/></p:cond>', timing)
    assert re.search(r'nodeType="afterGroup"><p:stCondLst><p:cond delay="0"/>', timing)
    assert '<p:cmd type="call" cmd="playFrom(0.0)">' in timing
    node = re.search(r"<p:cMediaNode[^>]*>", timing).group(0)
    assert 'vol="80000"' in node and "mute" not in node


# ------------------------------------------------------------ Audio and AudioCollection

@pytest.mark.parametrize("data, content_type", [
    (WAV, "audio/wav"), (WMA, "audio/x-ms-wma"), (MP3, "audio/unknown"), (MP3_NO_TAG, "audio/unknown"),
    (M4A, "audio/unknown"), (OGG, "audio/unknown"), (b"not a sound", "audio/unknown"),
])
def test_content_type_comes_from_the_data(data, content_type):
    with Presentation() as pres:
        assert pres.audios.add_audio(data).content_type == content_type


def test_each_sound_is_stored_with_its_extension(tmp_path):
    pres = Presentation()
    shapes = pres.slides[0].shapes
    for data in (WAV, MP3, M4A, WMA, OGG, MP3_NO_TAG, MP4_VIDEO):
        shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(data))
    out = _save(pres, tmp_path)
    pres.dispose()
    names = sorted(n for n in zipfile.ZipFile(out).namelist() if n.startswith("ppt/media/media"))
    assert names == ["ppt/media/media1.wav", "ppt/media/media2.mp3", "ppt/media/media3.m4a",
                     "ppt/media/media4.wma", "ppt/media/media5.audio", "ppt/media/media6.mp3",
                     "ppt/media/media7.audio"]
    types = zipfile.ZipFile(out).read("[Content_Types].xml").decode()
    for ext, ctype in (("wav", "audio/wav"), ("wma", "audio/x-ms-wma"), ("mp3", "audio/unknown"),
                       ("audio", "audio/unknown")):
        assert '<Default Extension="%s" ContentType="%s"/>' % (ext, ctype) in types


def test_add_audio_from_bytes_streams_or_another_audio():
    with Presentation() as pres, Presentation() as other:
        pres.audios.add_audio(WAV)
        pres.audios.add_audio(bytearray(WMA))
        pres.audios.add_audio(io.BytesIO(MP3))
        pres.audios.add_audio(io.BytesIO(M4A), LoadingStreamBehavior.KEEP_LOCKED)
        pres.audios.add_audio(io.BytesIO(OGG), LoadingStreamBehavior.READ_STREAM_AND_RELEASE)
        foreign = other.audios.add_audio(MP3_NO_TAG)
        copied = pres.audios.add_audio(foreign)
        assert copied is not foreign and bytes(copied.binary_data) == MP3_NO_TAG
        assert len(pres.audios) == len(pres.audios.as_i_collection) == 6
        assert list(pres.audios.as_i_enumerable) == list(pres.audios)


def test_adding_the_same_data_again_returns_the_sound_already_there():
    with Presentation() as pres:
        audio = pres.audios.add_audio(WAV)
        assert pres.audios.add_audio(bytearray(WAV)) is audio
        assert pres.audios.add_audio(io.BytesIO(WAV)) is audio
        assert pres.audios.add_audio(audio) is audio
        assert len(pres.audios) == 1


@pytest.mark.parametrize("args", [
    (None,), (5,), (list(WAV),), ("sound.wav",), (WAV, LoadingStreamBehavior.KEEP_LOCKED),
    (io.BytesIO(WAV), None), (),
])
def test_add_audio_rejects_other_arguments(args):
    with Presentation() as pres:
        with pytest.raises(TypeError):
            pres.audios.add_audio(*args)
        assert len(pres.audios) == 0


def test_an_audio_has_no_public_constructor_and_copies_its_data():
    with Presentation() as pres:
        audio = pres.audios.add_audio(WAV)
        assert isinstance(audio, IAudio)
        assert audio.get_stream().read() == WAV
        audio.binary_data[0] = 0
        assert audio.binary_data[0] == WAV[0]
    with pytest.raises(TypeError):
        Audio()


def test_content_type_can_be_changed_before_or_after_the_sound_is_saved(tmp_pptx):
    pres = Presentation()
    early, late = pres.audios.add_audio(MP3), pres.audios.add_audio(MP3_NO_TAG)
    early.content_type = "audio/mpeg"
    shapes = pres.slides[0].shapes
    shapes.add_audio_frame_embedded(0, 0, 40, 40, early)
    shapes.add_audio_frame_embedded(50, 0, 40, 40, late)
    late.content_type = "audio/mp3"
    with pytest.raises(TypeError):
        late.content_type = 3
    reloaded = tmp_pptx(pres)
    assert sorted(a.content_type for a in reloaded.audios) == ["audio/mp3", "audio/mpeg"]
    reloaded.dispose()


def test_a_sound_no_frame_plays_is_not_saved(tmp_path):
    pres = Presentation()
    pres.audios.add_audio(WAV)
    out = _save(pres, tmp_path)
    pres.dispose()
    assert not [n for n in zipfile.ZipFile(out).namelist() if n.startswith("ppt/media/media")]


def test_audio_and_video_share_the_media_numbering(tmp_pptx):
    pres = Presentation()
    shapes = pres.slides[0].shapes
    shapes.add_video_frame(0, 0, 100, 80, pres.videos.add_video(MP4_VIDEO))
    shapes.add_audio_frame_embedded(0, 100, 40, 40, pres.audios.add_audio(WAV))
    reloaded = tmp_pptx(pres)
    assert [v.content_type for v in reloaded.videos] == ["video/mp4"]
    assert [a.content_type for a in reloaded.audios] == ["audio/wav"]
    assert [i.content_type for i in reloaded.images] == ["image/x-emf", "image/x-emf"]
    reloaded.dispose()


# ------------------------------------------------------------ add_audio_frame_embedded

def test_add_audio_frame_writes_the_parts_relationships_and_media_node(tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(10, 20, 40, 40, pres.audios.add_audio(WAV))
    assert frame.name == "New Audio"
    assert frame.play_mode == AudioPlayModePreset.MIXED
    out = _save(pres, tmp_path)
    pres.dispose()
    xml = _slide_xml(out)
    pic = re.search(r"<p:pic>.*?</p:pic>", xml).group(0)
    assert '<a:picLocks noRot="1" noChangeAspect="1"/>' in pic
    assert re.search(r'<p:nvPr><a:audioFile r:link="rId\d+"/><p:extLst><p:ext uri="\{DAA4B4D4-6D71-'
                     r'4841-9C94-3DE7FCFB9230\}"><p14:media [^>]*r:embed="rId\d+"/>', pic)
    assert "hlinkClick" not in pic
    rels = zipfile.ZipFile(out).read("ppt/slides/_rels/slide1.xml.rels").decode()
    assert re.search(r'relationships/audio" Target="../media/media1.wav"', rels)
    assert re.search(r'2007/relationships/media" Target="../media/media1.wav"', rels)
    timing = _timing(out)
    assert re.fullmatch(r'<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" '
                        r'nodeType="tmRoot"><p:childTnLst><p:audio><p:cMediaNode vol="80000">.*'
                        r'<p:spTgt spid="%s"/></p:tgtEl></p:cMediaNode></p:audio></p:childTnLst>'
                        r'</p:cTn></p:par></p:tnLst></p:timing>' % frame.unique_id, timing)


def test_the_default_icon_is_a_vector_picture_shared_by_all_frames():
    with Presentation() as pres:
        shapes = pres.slides[0].shapes
        first = shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        second = shapes.add_audio_frame_embedded(50, 0, 40, 40, pres.audios.add_audio(MP3))
        icon = first.picture_format.picture.image
        assert icon.content_type == "image/x-emf" and bytes(icon.binary_data[40:44]) == b" EMF"
        assert second.picture_format.picture.image is icon


def test_add_audio_frame_from_a_stream_adds_the_sound():
    with Presentation() as pres:
        frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, io.BytesIO(WMA))
        assert len(pres.audios) == 1 and frame.embedded_audio is pres.audios[0]
        named = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, audio_stream=io.BytesIO(WAV))
        assert named.embedded_audio.content_type == "audio/wav"
        again = pres.slides[0].shapes.add_audio_frame_embedded(x=0, y=0, width=40, height=40,
                                                               audio=pres.audios[0])
        assert again.embedded_audio is pres.audios[0]


@pytest.mark.parametrize("source", [None, WAV, "sound.wav", 3])
def test_add_audio_frame_needs_a_sound_or_a_stream(source):
    with Presentation() as pres:
        with pytest.raises(TypeError):
            pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, source)
        assert len(pres.slides[0].shapes) == 0


def test_a_sound_of_another_presentation_must_be_added_first():
    with Presentation() as pres, Presentation() as other:
        foreign = other.audios.add_audio(WAV)
        with pytest.raises(RuntimeError, match="another presentation"):
            pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, foreign)
        frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(foreign))
        assert frame.embedded_audio is pres.audios[0]


def test_embedded_audio_can_be_replaced_but_not_by_none_or_a_foreign_sound(tmp_pptx):
    pres = Presentation()
    other = Presentation()
    wav, mp3 = pres.audios.add_audio(WAV), pres.audios.add_audio(MP3)
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, wav)
    with pytest.raises(TypeError):
        frame.embedded_audio = None
    with pytest.raises(RuntimeError, match="another presentation"):
        frame.embedded_audio = other.audios.add_audio(WMA)
    frame.embedded_audio = mp3
    other.dispose()
    reloaded = tmp_pptx(pres)
    assert bytes(reloaded.slides[0].shapes[0].embedded_audio.binary_data) == MP3
    reloaded.dispose()


def test_as_i_picture_frame():
    with Presentation() as pres:
        frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        assert isinstance(frame, IAudioFrame) and frame.as_i_picture_frame is frame


# ------------------------------------------------------------ play_mode

@pytest.mark.parametrize("mode, read_back", [
    (AudioPlayModePreset.AUTO, AudioPlayModePreset.AUTO),
    (AudioPlayModePreset.IN_CLICK_SEQUENCE, AudioPlayModePreset.IN_CLICK_SEQUENCE),
    (AudioPlayModePreset.ON_CLICK, AudioPlayModePreset.ON_CLICK),
    (AudioPlayModePreset.ALL_SLIDES, AudioPlayModePreset.AUTO),
    (AudioPlayModePreset.MIXED, AudioPlayModePreset.MIXED),
])
def test_play_mode_round_trips(mode, read_back, tmp_pptx):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    frame.play_mode = mode
    assert frame.play_mode == read_back
    reloaded = tmp_pptx(pres)
    assert reloaded.slides[0].shapes[0].play_mode == read_back
    reloaded.dispose()


def test_each_mode_writes_its_trigger(tmp_path):
    expected = {
        AudioPlayModePreset.AUTO: ("mainSeq", "afterEffect"),
        AudioPlayModePreset.IN_CLICK_SEQUENCE: ("mainSeq", "clickEffect"),
        AudioPlayModePreset.ON_CLICK: ("interactiveSeq", "clickEffect"),
        AudioPlayModePreset.ALL_SLIDES: ("mainSeq", "afterEffect"),
    }
    for mode, (sequence, node_type) in expected.items():
        pres = Presentation()
        frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        frame.play_mode = mode
        timing = _timing(_save(pres, tmp_path, mode.name + ".pptx"))
        pres.dispose()
        assert 'nodeType="%s"' % sequence in timing
        assert re.search(r'presetID="1" presetClass="mediacall"[^>]*nodeType="%s"' % node_type, timing)
        assert ('numSld="999"' in timing) == (mode == AudioPlayModePreset.ALL_SLIDES)
        if mode == AudioPlayModePreset.ON_CLICK:
            assert re.search(r'nodeType="interactiveSeq"><p:stCondLst><p:cond evt="onClick" delay="0">'
                             r'<p:tgtEl><p:spTgt spid="%s"/>' % frame.unique_id, timing)
        # sequences come before the media node
        assert timing.index("<p:seq") < timing.index("<p:audio>")


def test_changing_the_mode_replaces_the_play_effect(tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    timeline = pres.slides[0].timeline
    frame.play_mode = AudioPlayModePreset.ALL_SLIDES
    frame.play_mode = AudioPlayModePreset.ON_CLICK
    assert timeline.main_sequence.count == 0 and timeline.interactive_sequences.count == 1
    frame.play_mode = AudioPlayModePreset.AUTO
    frame.play_mode = AudioPlayModePreset.AUTO
    assert timeline.main_sequence.count == 1 and timeline.interactive_sequences.count == 0
    frame.play_mode = AudioPlayModePreset.MIXED
    assert timeline.main_sequence.count == 0 and frame.play_mode == AudioPlayModePreset.MIXED
    timing = _timing(_save(pres, tmp_path))
    pres.dispose()
    assert "playFrom" not in timing and "numSld" not in timing and timing.count("<p:cMediaNode") == 1


def test_play_effects_that_disagree_read_mixed():
    with Presentation() as pres:
        slide = pres.slides[0]
        frame = slide.shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        sequence = slide.timeline.main_sequence
        sequence.add_effect(frame, EffectType.MEDIA_PLAY, EffectSubtype.NONE, EffectTriggerType.AFTER_PREVIOUS)
        assert frame.play_mode == AudioPlayModePreset.AUTO
        sequence.add_effect(frame, EffectType.MEDIA_PLAY, EffectSubtype.NONE, EffectTriggerType.ON_CLICK)
        assert frame.play_mode == AudioPlayModePreset.MIXED
        # pausing or stopping it is not playing it
        frame.play_mode = AudioPlayModePreset.IN_CLICK_SEQUENCE
        sequence.add_effect(frame, EffectType.MEDIA_PAUSE, EffectSubtype.NONE, EffectTriggerType.ON_CLICK)
        assert frame.play_mode == AudioPlayModePreset.IN_CLICK_SEQUENCE


def test_on_click_sound_on_a_slide_whose_main_sequence_was_read(tmp_path):
    with Presentation() as pres:
        slide = pres.slides[0]
        frame = slide.shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        frame.play_mode = AudioPlayModePreset.ON_CLICK
        assert slide.timeline.main_sequence.count == 0
        timing = _timing(_save(pres, tmp_path))
    assert "<p:childTnLst/>" not in timing and 'nodeType="mainSeq"' not in timing
    assert 'nodeType="interactiveSeq"' in timing


@pytest.mark.parametrize("mode", [AudioPlayModePreset.AUTO, AudioPlayModePreset.ON_CLICK])
def test_removing_a_frame_removes_its_play_effect_and_media_node(mode, tmp_path):
    with Presentation() as pres:
        shapes = pres.slides[0].shapes
        frame = shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        frame.play_mode = mode
        shapes.remove(frame)
        timeline = pres.slides[0].timeline
        assert timeline.main_sequence.count == 0 and timeline.interactive_sequences.count == 0
        assert _timing(_save(pres, tmp_path)) == ""


def test_auto_plays_after_the_effects_already_on_the_slide():
    with Presentation() as pres:
        slide = pres.slides[0]
        box = slide.shapes.add_auto_shape(ShapeType.RECTANGLE, 100, 100, 50, 50)
        slide.timeline.main_sequence.add_effect(box, EffectType.FADE, EffectSubtype.NONE,
                                                EffectTriggerType.ON_CLICK)
        frame = slide.shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        frame.play_mode = AudioPlayModePreset.AUTO
        effects = list(slide.timeline.main_sequence)
        assert [(e.type, e.target_shape.name) for e in effects] == [
            (EffectType.FADE, box.name), (EffectType.MEDIA_PLAY, "New Audio")]


def test_play_mode_rejects_other_values():
    with Presentation() as pres:
        frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
        with pytest.raises(TypeError):
            frame.play_mode = "Auto"
        assert frame.play_mode == AudioPlayModePreset.MIXED


def test_play_mode_on_a_layout_and_in_a_group(tmp_pptx):
    pres = Presentation()
    layout = pres.layout_slides[0]
    on_layout = layout.shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    on_layout.play_mode = AudioPlayModePreset.AUTO
    group = pres.slides[0].shapes.add_group_shape()
    child = group.shapes.add_audio_frame_embedded(10, 10, 40, 40, pres.audios.add_audio(MP3))
    child.play_mode = AudioPlayModePreset.ON_CLICK
    reloaded = tmp_pptx(pres)
    assert reloaded.layout_slides[0].shapes[-1].play_mode == AudioPlayModePreset.AUTO
    loaded_child = reloaded.slides[0].shapes[0].shapes[0]
    assert type(loaded_child) is AudioFrame and loaded_child.play_mode == AudioPlayModePreset.ON_CLICK
    reloaded.dispose()


# ------------------------------------------------------------ media effects of the timeline

@pytest.mark.parametrize("effect_type, command, duration", [
    (EffectType.MEDIA_PLAY, "playFrom(0.0)", "0"),
    (EffectType.MEDIA_PAUSE, "togglePause", "1"),
    (EffectType.MEDIA_STOP, "stop", "1"),
])
def test_media_effects_send_their_command(effect_type, command, duration, tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    pres.slides[0].timeline.main_sequence.add_effect(frame, effect_type, EffectSubtype.NONE,
                                                     EffectTriggerType.ON_CLICK)
    timing = _timing(_save(pres, tmp_path))
    pres.dispose()
    assert re.search(r'<p:cmd type="call" cmd="%s"><p:cBhvr><p:cTn id="\d+" dur="%s" fill="hold"/>'
                     r'<p:tgtEl><p:spTgt spid="%s"/></p:tgtEl></p:cBhvr></p:cmd>'
                     % (re.escape(command), duration, frame.unique_id), timing)


def test_the_first_after_previous_effect_starts_without_delay(tmp_path):
    pres = Presentation()
    box = pres.slides[0].shapes.add_auto_shape(ShapeType.RECTANGLE, 0, 0, 50, 50)
    pres.slides[0].timeline.main_sequence.add_effect(box, EffectType.FADE, EffectSubtype.NONE,
                                                     EffectTriggerType.AFTER_PREVIOUS)
    timing = _timing(_save(pres, tmp_path))
    pres.dispose()
    assert re.findall(r'nodeType="afterGroup"><p:stCondLst><p:cond delay="(\d+)"', timing) == ["0"]


# ------------------------------------------------------------ reading decks

def test_a_loaded_sound_is_an_audio_frame_not_a_picture(tmp_path):
    pres = Presentation()
    frame = pres.slides[0].shapes.add_audio_frame_embedded(0, 0, 40, 40, pres.audios.add_audio(WAV))
    frame.play_mode = AudioPlayModePreset.IN_CLICK_SEQUENCE
    out = _save(pres, tmp_path)
    pres.dispose()
    with Presentation(str(out)) as loaded:
        shape = loaded.slides[0].shapes[0]
        assert type(shape) is AudioFrame
        assert [a.content_type for a in loaded.audios] == ["audio/wav"]
        assert [i.content_type for i in loaded.images] == ["image/x-emf"]
        assert shape.play_mode == AudioPlayModePreset.IN_CLICK_SEQUENCE
