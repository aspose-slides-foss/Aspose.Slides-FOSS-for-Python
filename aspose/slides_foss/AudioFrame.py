from __future__ import annotations
from typing import TYPE_CHECKING, Optional

import lxml.etree as ET

from .PictureFrame import PictureFrame
from .IAudioFrame import IAudioFrame
from ._internal.pptx.constants import NS, Elements
from ._internal.pptx.timing_part import trigger_spid

if TYPE_CHECKING:
    from .Audio import Audio
    from .AudioPlayModePreset import AudioPlayModePreset
    from .IAudio import IAudio
    from .IPictureFrame import IPictureFrame


class AudioFrame(PictureFrame, IAudioFrame):
    """Represents an audio clip on a slide.

    How the sound starts is ``play_mode``: an effect in the slide's animation
    timeline, which ``slide.timeline`` shows alongside the slide's other effects.
    """

    def _nv_pr(self) -> Optional[ET._Element]:
        if self._xml_element is None:
            return None
        return self._xml_element.find(f'{NS.P}nvPicPr/{NS.P}nvPr')

    # ------------------------------------------------------------ the sound

    @property
    def embedded(self) -> bool:
        """Determines whether a sound is embedded to a presentation. Read-only ."""
        from ._internal.pptx.media_utils import media_part_name
        nv_pr = self._nv_pr()
        if nv_pr is None or self._slide_part is None:
            return False
        return media_part_name(self._slide_part, nv_pr, 'audio') is not None

    @property
    def embedded_audio(self) -> Optional[IAudio]:
        """Returns or sets embedded audio object. Read/write .

        None for a sound linked to a file outside the presentation.
        """
        from ._internal.pptx.media_utils import media_part_name
        nv_pr = self._nv_pr()
        if nv_pr is None or self._slide_part is None:
            return None
        part_name = media_part_name(self._slide_part, nv_pr, 'audio')
        if part_name is None:
            return None
        for audio in self.presentation.audios.as_i_collection:
            if audio._part_name == part_name:
                return audio
        return None

    @embedded_audio.setter
    def embedded_audio(self, value: IAudio) -> None:
        from ._internal.pptx.media_utils import link_media
        nv_pr = self._nv_pr()
        if nv_pr is None or self._slide_part is None:
            raise RuntimeError('Audio frame has no XML element')
        audio = _audio_of(self.presentation, value)
        link_media(self._slide_part, nv_pr, audio._collection._store(audio), 'audio')
        self._slide_part.save()

    # ------------------------------------------------------------ playing

    @property
    def play_mode(self) -> AudioPlayModePreset:
        """Returns or sets the audio play mode. Read/write .

        ``AUTO`` when the sound's play effect starts with or after the previous
        effect of the slide's main sequence, ``IN_CLICK_SEQUENCE`` when it waits
        for a click there, and ``ON_CLICK`` when clicking the sound triggers it.
        ``MIXED`` when nothing plays the sound, or its play effects disagree.
        """
        from .AudioPlayModePreset import AudioPlayModePreset
        modes = {mode for _, mode in self._play_effects()}
        return modes.pop() if len(modes) == 1 else AudioPlayModePreset.MIXED

    @play_mode.setter
    def play_mode(self, value: AudioPlayModePreset) -> None:
        from .AudioPlayModePreset import AudioPlayModePreset
        from .animation.EffectSubtype import EffectSubtype
        from .animation.EffectTriggerType import EffectTriggerType
        from .animation.EffectType import EffectType
        from ._internal.pptx.audio_utils import ALL_SLIDES, ensure_media_node
        if not isinstance(value, AudioPlayModePreset):
            raise TypeError('play_mode must be an AudioPlayModePreset, not %s' % type(value).__name__)
        slide_part, timeline = self._slide_part, self._timeline()
        if slide_part is None:
            raise RuntimeError('Audio frame has no slide')
        self._remove_play_effects()
        node = ensure_media_node(slide_part, self._spid())
        if value == AudioPlayModePreset.ALL_SLIDES:
            node.set('numSld', ALL_SLIDES)
        else:
            node.attrib.pop('numSld', None)
        play = (self, EffectType.MEDIA_PLAY, EffectSubtype.NONE)
        if value in (AudioPlayModePreset.AUTO, AudioPlayModePreset.ALL_SLIDES):
            timeline.main_sequence.add_effect(*play, EffectTriggerType.AFTER_PREVIOUS)
        elif value == AudioPlayModePreset.IN_CLICK_SEQUENCE:
            timeline.main_sequence.add_effect(*play, EffectTriggerType.ON_CLICK)
        elif value == AudioPlayModePreset.ON_CLICK:
            timeline.interactive_sequences.add(self).add_effect(*play, EffectTriggerType.ON_CLICK)
        slide_part.save()

    def _spid(self) -> str:
        return str(self.unique_id)

    def _timeline(self):
        timeline = self._parent_slide.timeline if self._parent_slide is not None else None
        if timeline is None:
            raise RuntimeError('Audio frame has no slide')
        return timeline

    def _play_effects(self) -> list[tuple[ET._Element, AudioPlayModePreset]]:
        """(effect time node, mode it means) of each effect that plays this sound."""
        from .AudioPlayModePreset import AudioPlayModePreset
        timing = self._slide_part.timing_element if self._slide_part is not None else None
        if timing is None:
            return []
        found = []
        for seq in timing.iter(Elements.P_SEQ):
            seq_ctn = seq.find(Elements.P_C_TN)
            seq_type = seq_ctn.get('nodeType') if seq_ctn is not None else None
            for ctn in seq.iter(Elements.P_C_TN):
                if ctn.get('presetClass') != 'mediacall' or ctn.get('presetID') != '1':
                    continue
                target = ctn.find(f'.//{Elements.P_TGT_EL}/{Elements.P_SP_TGT}')
                if target is None or target.get('spid') != self._spid():
                    continue
                if seq_type == 'interactiveSeq':
                    found.append((ctn, AudioPlayModePreset.ON_CLICK))
                elif ctn.get('nodeType') == 'clickEffect':
                    found.append((ctn, AudioPlayModePreset.IN_CLICK_SEQUENCE))
                else:
                    found.append((ctn, AudioPlayModePreset.AUTO))
        return found

    def _remove_play_effects(self) -> None:
        """Remove every effect that plays this sound, and any interactive
        sequence of this sound left empty by that."""
        from .animation.EffectType import EffectType
        if not self._play_effects():
            return
        timeline = self._timeline()
        spid = self._spid()

        def plays_me(effect) -> bool:
            return (effect.type == EffectType.MEDIA_PLAY
                    and str(effect._get_target_shape_id()) == spid)

        if timeline._find_main_seq() is not None:
            main = timeline.main_sequence
            for effect in [e for e in main if plays_me(e)]:
                main.remove(effect)
        sequences = timeline.interactive_sequences
        for sequence in list(sequences):
            for effect in [e for e in sequence if plays_me(e)]:
                sequence.remove(effect)
            if sequence.count == 0 and trigger_spid(sequence._seq_ctn) == spid:
                sequences.remove(sequence)

    @property
    def as_i_picture_frame(self) -> IPictureFrame:
        """Allows to get base IPictureFrame interface. Read-only ."""
        return self


def _audio_of(presentation, value: object) -> Audio:
    """``value`` as a sound of ``presentation``, or the error the API raises for it."""
    from .Audio import Audio
    if not isinstance(value, Audio):
        raise TypeError('audio must be an Audio from presentation.audios, not %s' % type(value).__name__)
    if value._collection is not presentation.audios:
        raise RuntimeError("Can't assign an Audio object of another presentation; "
                           'add it to this one with presentation.audios.add_audio(audio)')
    return value
