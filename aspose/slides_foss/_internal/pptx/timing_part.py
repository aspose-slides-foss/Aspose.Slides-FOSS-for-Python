"""
The animation timing tree (<p:timing>) of a slide, layout or master part.
"""
from __future__ import annotations
import copy
from typing import Optional

import lxml.etree as ET

from .constants import NS, Elements


def _empty_lists(timing: ET._Element) -> list:
    return [lst for tag in (Elements.P_CHILD_TN_LST, f'{NS.P}bldLst')
            for lst in timing.iter(tag) if len(lst) == 0]


def prune_empty_timing(root: ET._Element) -> None:
    """Remove from ``root`` what the timing tree may not hold empty.

    Reading a slide's main sequence creates one, and removing effects can
    leave sequences and groups with nothing in them. A time node list or a
    build list may not be empty, and PowerPoint will not open a file that has
    one, so each time node holding an empty list goes, then a timing tree
    left with nothing to play.
    """
    timing = root.find(Elements.P_TIMING)
    if timing is None:
        return
    while True:
        empty = _empty_lists(timing)
        if not empty:
            break
        for lst in empty:
            if lst.tag != Elements.P_CHILD_TN_LST:
                lst.getparent().remove(lst)
                continue
            # p:par|p:seq / p:cTn / p:childTnLst: drop the p:par or p:seq,
            # or, for the root time node, the whole timing tree
            ctn = lst.getparent()
            node = ctn.getparent()
            if ctn.get('nodeType') == 'tmRoot':
                root.remove(timing)
                return
            node.getparent().remove(node)


def trigger_spid(seq_ctn: Optional[ET._Element]) -> Optional[str]:
    """The id of the shape whose click starts the interactive sequence whose
    time node is ``seq_ctn``."""
    target = seq_ctn.find(f'{Elements.P_ST_COND_LST}/{Elements.P_COND}/{Elements.P_TGT_EL}/'
                          f'{Elements.P_SP_TGT}') if seq_ctn is not None else None
    return target.get('spid') if target is not None else None


def shape_ids(element: ET._Element) -> set:
    """The id of a shape element and of every shape inside it."""
    return {c_nv_pr.get('id') for c_nv_pr in element.iter(f'{NS.P}cNvPr', f'{NS.P}cNvGrpSpPr')
            if c_nv_pr.get('id') is not None}


def remove_animations_of(timeline, part: 'TimingPartMixin', spids: set) -> None:
    """Remove what animates the shapes ``spids`` of ``part`` from its timing
    tree: their effects, the interactive sequences their clicks start, and
    their media nodes. Effects and sequences go through ``timeline`` (the
    part's ``AnimationTimeLine``), so sequences already read stay in step."""
    timing = part.timing_element
    if timing is None or timeline is None or not spids:
        return

    def animates(effect) -> bool:
        return str(effect._get_target_shape_id()) in spids

    sequences = []
    if timeline._find_main_seq() is not None:
        sequences.append(timeline.main_sequence)
    interactive = timeline.interactive_sequences
    for sequence in list(interactive):
        if trigger_spid(sequence._seq_ctn) in spids:
            interactive.remove(sequence)
        else:
            sequences.append(sequence)
    for sequence in sequences:
        doomed = [effect for effect in sequence if animates(effect)]
        for effect in doomed:
            sequence.remove(effect)
        if doomed:
            sequence._consolidate_click_groups()
    root_children = timing.find(f'{Elements.P_TN_LST}/{Elements.P_PAR}/{Elements.P_C_TN}/{Elements.P_CHILD_TN_LST}')
    for media in list(root_children) if root_children is not None else []:
        target = media.find(f'{NS.P}cMediaNode/{Elements.P_TGT_EL}/{Elements.P_SP_TGT}')
        if media.tag in (f'{NS.P}audio', f'{NS.P}video') and target is not None and target.get('spid') in spids:
            root_children.remove(media)


class TimingPartMixin:
    """Timing access for a part whose XML root is ``self._root``."""

    _root: ET._Element

    def serializable_root(self) -> ET._Element:
        """The XML root to write: the part's own, or, when its timing tree
        holds empty lists, a copy without them (the part's own tree is not
        changed, as sequences read from it keep pointing into it)."""
        timing = self.timing_element
        if timing is None or not _empty_lists(timing):
            return self._root
        root = copy.deepcopy(self._root)
        prune_empty_timing(root)
        return root

    @property
    def timing_element(self) -> Optional[ET._Element]:
        """Return the <p:timing> element, or None if the slide has no animations."""
        return self._root.find(Elements.P_TIMING)

    def ensure_timing_element(self) -> ET._Element:
        """Get or create the <p:timing> element with the root boilerplate.

        Creates: <p:timing>/<p:tnLst>/<p:par>/<p:cTn tmRoot>/<p:childTnLst>
        Does NOT create the main sequence — call ensure_main_sequence() for that.
        """
        timing = self.timing_element
        if timing is not None:
            return timing

        timing = ET.Element(Elements.P_TIMING)
        # p:timing precedes these in p:sld, p:sldLayout and p:sldMaster
        after = [i for i, child in enumerate(self._root)
                 if child.tag in (f'{NS.P}hf', f'{NS.P}txStyles', f'{NS.P}extLst')]
        self._root.insert(after[0] if after else len(self._root), timing)
        tn_lst = ET.SubElement(timing, Elements.P_TN_LST)
        root_par = ET.SubElement(tn_lst, Elements.P_PAR)
        root_ctn = ET.SubElement(root_par, Elements.P_C_TN,
                                 id='1', dur='indefinite', restart='never',
                                 nodeType='tmRoot')
        ET.SubElement(root_ctn, Elements.P_CHILD_TN_LST)
        return timing

    def ensure_main_sequence(self) -> ET._Element:
        """Get or create the <p:seq nodeType="mainSeq"> inside the timing element."""
        timing = self.ensure_timing_element()

        # Navigate to root childTnLst
        tn_lst = timing.find(Elements.P_TN_LST)
        root_par = tn_lst.find(Elements.P_PAR)
        root_ctn = root_par.find(Elements.P_C_TN)
        child_tn = root_ctn.find(Elements.P_CHILD_TN_LST)

        # Check if main sequence already exists
        for seq in child_tn.findall(Elements.P_SEQ):
            seq_ctn = seq.find(Elements.P_C_TN)
            if seq_ctn is not None and seq_ctn.get('nodeType') == 'mainSeq':
                return seq

        # Create main sequence — insert as first child so it's before interactive seqs
        main_seq = ET.Element(Elements.P_SEQ)
        main_seq.set('concurrent', '1')
        main_seq.set('nextAc', 'seek')
        child_tn.insert(0, main_seq)

        next_id = self.next_ctn_id()
        seq_ctn = ET.SubElement(main_seq, Elements.P_C_TN,
                                id=str(next_id), dur='indefinite', nodeType='mainSeq')
        ET.SubElement(seq_ctn, Elements.P_CHILD_TN_LST)

        # prev/next conditions for main sequence
        prev_cond = ET.SubElement(main_seq, Elements.P_PREV_COND_LST)
        pc = ET.SubElement(prev_cond, Elements.P_COND, evt='onPrev', delay='0')
        tgt = ET.SubElement(pc, Elements.P_TGT_EL)
        ET.SubElement(tgt, Elements.P_SLD_TGT)

        next_cond_el = ET.SubElement(main_seq, Elements.P_NEXT_COND_LST)
        nc = ET.SubElement(next_cond_el, Elements.P_COND, evt='onNext', delay='0')
        tgt2 = ET.SubElement(nc, Elements.P_TGT_EL)
        ET.SubElement(tgt2, Elements.P_SLD_TGT)

        return main_seq

    def next_ctn_id(self) -> int:
        """Return the next available cTn id for this slide's timing tree."""
        timing = self.timing_element
        if timing is None:
            return 1
        max_id = 0
        for ctn in timing.iter(Elements.P_C_TN):
            try:
                cid = int(ctn.get('id', '0'))
                if cid > max_id:
                    max_id = cid
            except ValueError:
                pass
        return max_id + 1
