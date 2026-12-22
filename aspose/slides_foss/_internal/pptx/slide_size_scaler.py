"""
Rescaling slide content after a slide size change.

When the slide size changes with a scale type other than "do not scale",
three kinds of parts are rewritten:

* **Slides** get one uniform factor ``s`` for both axes.  Content is scaled
  about the slide origin and then centred on the new slide, so it keeps its
  proportions.  For "ensure fit" ``s`` is ``min(sx, sy, 1)``: shrink so that
  everything fits, never grow.  For "maximize" content never shrinks: ``s`` is
  ``min(sx, sy)`` when the slide grows in both directions, ``max(sx, sy)``
  when it grows in one, and 1 otherwise.
* **Layouts and masters** are stretched along each axis on its own (``sx``,
  ``sy``), so placeholders keep covering the same fraction of the slide.
* In all three, text metrics (font sizes, indents, tab stops, point spacing,
  table metrics) are multiplied by ``s``; on slides the text insets of shapes
  are too.

Slides also get the effective font size written into runs that do not state
one.  Table text gets it before scaling, so it is scaled with everything
else; text in other shapes gets it afterwards, so it keeps the size it
inherits.  Placeholders are left to inherit from their layout.
Shrink-on-overflow text loses its font scale and line spacing reduction,
which were computed for the old metrics.

Arithmetic: factors are single precision.  Positions, sizes, font sizes,
indents and tab stops are scaled as single-precision point values; row
heights, text insets and cell margins as double-precision integers.  Results
are rounded to the nearest integer, halves to even.
"""

from __future__ import annotations
import struct
from typing import Callable, Iterable, Optional

import lxml.etree as ET

from .constants import NS

_A = NS.A
_P = NS.P

_EMU_PER_POINT = 12700
_CENTIPOINTS_PER_POINT = 100

# Font sizes are stored in hundredths of a point; ST_TextFontSize is 100..400000.
_MIN_FONT_SIZE = 100
_MAX_FONT_SIZE = 400000

# Table cell margins when tcPr leaves them out (EMUs).
_DEFAULT_CELL_MARGIN_LR = 91440
_DEFAULT_CELL_MARGIN_TB = 45720

# Font size used when nothing in the inheritance chain states one.
_FALLBACK_FONT_SIZE = 1800

# Attribute order of CT_TextCharacterProperties, used to keep a new ``sz``
# where the schema puts it.
_RPR_ATTR_ORDER = (
    'kumimoji', 'lang', 'altLang', 'sz', 'b', 'i', 'u', 'strike', 'kern',
    'cap', 'spc', 'normalizeH', 'baseline', 'noProof', 'dirty', 'err',
    'smtClean', 'smtId', 'bmk',
)
_TCPR_ATTR_ORDER = (
    'marL', 'marR', 'marT', 'marB', 'vert', 'anchor', 'anchorCtr',
    'horzOverflow',
)

_LEVEL_PPR_TAGS = frozenset(
    [f"{_A}pPr", f"{_A}defPPr"] + [f"{_A}lvl{i}pPr" for i in range(1, 10)]
)
_RPR_TAGS = frozenset([f"{_A}rPr", f"{_A}defRPr", f"{_A}endParaRPr"])
_SHAPE_TAGS = frozenset([f"{_P}sp", f"{_P}pic", f"{_P}cxnSp", f"{_P}graphicFrame",
                         f"{_P}grpSp", f"{_P}contentPart"])
_MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'


# ---------------------------------------------------------------- arithmetic

def _f32(value: float) -> float:
    """``value`` rounded to single precision."""
    return struct.unpack('<f', struct.pack('<f', value))[0]


def _round(value: float) -> int:
    return int(round(value))


def _to_pt(emu: int) -> float:
    return _f32(emu / _EMU_PER_POINT)


def _to_emu(pt: float) -> int:
    return _round(pt * _EMU_PER_POINT)


def _scale_pt(value: int, factor: float, unit: int) -> int:
    """Scale ``value`` (in ``unit`` per point) as a single-precision point value."""
    return _round(_f32(_f32(value / unit) * factor) * unit)


def _int_attr(element: ET._Element, name: str) -> Optional[int]:
    raw = element.get(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _scale_emu_attr(element: ET._Element, name: str, factor: float) -> None:
    value = _int_attr(element, name)
    if value is not None:
        element.set(name, str(_scale_pt(value, factor, _EMU_PER_POINT)))


def _scale_double_attr(element: ET._Element, name: str, factor: float) -> None:
    value = _int_attr(element, name)
    if value is not None:
        element.set(name, str(_round(value * factor)))


def _scale_centipoint_attr(element: ET._Element, name: str, factor: float,
                           lo: Optional[int] = None, hi: Optional[int] = None) -> None:
    value = _int_attr(element, name)
    if value is None:
        return
    scaled = _scale_pt(value, factor, _CENTIPOINTS_PER_POINT)
    if lo is not None:
        scaled = max(lo, scaled)
    if hi is not None:
        scaled = min(hi, scaled)
    element.set(name, str(scaled))


def _set_in_order(element: ET._Element, name: str, value: str, order: tuple) -> None:
    """Set an attribute, placing a new one where the schema orders it."""
    if name in element.attrib or name not in order:
        element.set(name, value)
        return
    items = list(element.attrib.items())
    element.attrib.clear()
    rank = order.index(name)
    placed = False
    for key, val in items:
        if not placed and key in order and order.index(key) > rank:
            element.set(name, value)
            placed = True
        element.set(key, val)
    if not placed:
        element.set(name, value)


# ------------------------------------------------------------------ geometry

class _AxisMap:
    """Maps positions (in points) of one coordinate space onto their new values.

    ``fx``/``fy`` scale extents; ``map_x``/``map_y`` take a position in points
    and return its new position in points.
    """

    def __init__(self, fx: float, fy: float,
                 map_x: Callable[[float], float], map_y: Callable[[float], float]):
        self.fx = fx
        self.fy = fy
        self.map_x = map_x
        self.map_y = map_y


def _linear_map(fx: float, fy: float, dx: float, dy: float) -> _AxisMap:
    return _AxisMap(fx, fy,
                    lambda x: _f32(_f32(x * fx) + dx),
                    lambda y: _f32(_f32(y * fy) + dy))


def _xfrm_of(shape: ET._Element) -> Optional[ET._Element]:
    tag = shape.tag
    if tag == f"{_P}graphicFrame":
        return shape.find(f"{_P}xfrm")
    if tag == f"{_P}grpSp":
        pr = shape.find(f"{_P}grpSpPr")
    else:
        pr = shape.find(f"{_P}spPr")
    return pr.find(f"{_A}xfrm") if pr is not None else None


def _transform_xfrm(xfrm: ET._Element, amap: _AxisMap) -> None:
    off = xfrm.find(f"{_A}off")
    ext = xfrm.find(f"{_A}ext")
    if off is not None:
        off.set('x', str(_to_emu(amap.map_x(_to_pt(int(off.get('x', '0')))))))
        off.set('y', str(_to_emu(amap.map_y(_to_pt(int(off.get('y', '0')))))))
    if ext is not None:
        _scale_emu_attr(ext, 'cx', amap.fx)
        _scale_emu_attr(ext, 'cy', amap.fy)


def _transform_group(group: ET._Element, amap: _AxisMap) -> None:
    xfrm = _xfrm_of(group)
    off = xfrm.find(f"{_A}off") if xfrm is not None else None
    ch_off = xfrm.find(f"{_A}chOff") if xfrm is not None else None
    if off is None or ch_off is None:
        if xfrm is not None:
            _transform_xfrm(xfrm, amap)
        _transform_shapes(group, amap)
        return

    ox, oy = int(off.get('x', '0')), int(off.get('y', '0'))
    cox, coy = int(ch_off.get('x', '0')), int(ch_off.get('y', '0'))
    _transform_xfrm(xfrm, amap)
    # The distance between the group's position and its child space origin
    # is kept; the child space itself is scaled about that origin.
    new_cox = int(off.get('x')) - (ox - cox)
    new_coy = int(off.get('y')) - (oy - coy)
    ch_off.set('x', str(new_cox))
    ch_off.set('y', str(new_coy))
    ch_ext = xfrm.find(f"{_A}chExt") if xfrm is not None else None
    if ch_ext is not None:
        _scale_emu_attr(ch_ext, 'cx', amap.fx)
        _scale_emu_attr(ch_ext, 'cy', amap.fy)

    fx, fy = amap.fx, amap.fy
    old_x, old_y = _to_pt(cox), _to_pt(coy)
    new_x, new_y = _to_pt(new_cox), _to_pt(new_coy)
    inner = _AxisMap(
        fx, fy,
        lambda c: _f32(new_x + _f32(_f32(c - old_x) * fx)),
        lambda c: _f32(new_y + _f32(_f32(c - old_y) * fy)),
    )
    _transform_shapes(group, inner)


def _shape_children(container: ET._Element) -> Iterable[ET._Element]:
    """Shapes directly in a shape tree or group, looking inside mc:AlternateContent."""
    for child in container:
        if child.tag in _SHAPE_TAGS:
            yield child
        elif child.tag == f"{_MC}AlternateContent":
            for branch in child:
                for inner in branch:
                    if inner.tag in _SHAPE_TAGS:
                        yield inner


def _transform_shapes(container: ET._Element, amap: _AxisMap) -> None:
    for shape in _shape_children(container):
        if shape.tag == f"{_P}grpSp":
            _transform_group(shape, amap)
            continue
        xfrm = _xfrm_of(shape)
        if xfrm is not None:
            _transform_xfrm(xfrm, amap)


# ---------------------------------------------------------------------- text

def _scale_text_metrics(root: ET._Element, s: float, insets: bool) -> None:
    """Scale every text metric in a part by ``s``; text insets only if ``insets``."""
    f = _f32(s)
    in_table = set()
    for tbl in root.iter(f"{_A}tbl"):
        in_table.update(tbl.iter(f"{_A}endParaRPr"))
    for el in root.iter():
        tag = el.tag
        if tag in _RPR_TAGS:
            # The end-of-paragraph size of table text keeps its value.
            if el in in_table:
                continue
            _scale_centipoint_attr(el, 'sz', f, _MIN_FONT_SIZE, _MAX_FONT_SIZE)
        elif tag in _LEVEL_PPR_TAGS:
            _scale_emu_attr(el, 'marL', f)
            _scale_emu_attr(el, 'indent', f)
            _scale_emu_attr(el, 'defTabSz', f)
        elif tag == f"{_A}spcPts" or tag == f"{_A}buSzPts":
            _scale_centipoint_attr(el, 'val', f)
        elif tag == f"{_A}tab":
            _scale_emu_attr(el, 'pos', f)
        elif insets and tag == f"{_A}bodyPr":
            for name in ('lIns', 'tIns', 'rIns', 'bIns'):
                _scale_double_attr(el, name, f)


def _scale_tables(root: ET._Element, fx: float, fy: float, s: float) -> None:
    for tbl in root.iter(f"{_A}tbl"):
        grid = tbl.find(f"{_A}tblGrid")
        if grid is not None:
            for col in grid.findall(f"{_A}gridCol"):
                _scale_emu_attr(col, 'w', _f32(fx))
        for tr in tbl.findall(f"{_A}tr"):
            _scale_double_attr(tr, 'h', _f32(fy))
            for tc in tr.findall(f"{_A}tc"):
                tc_pr = tc.find(f"{_A}tcPr")
                if tc_pr is None:
                    tc_pr = ET.SubElement(tc, f"{_A}tcPr")
                for name, default in (('marL', _DEFAULT_CELL_MARGIN_LR),
                                      ('marR', _DEFAULT_CELL_MARGIN_LR),
                                      ('marT', _DEFAULT_CELL_MARGIN_TB),
                                      ('marB', _DEFAULT_CELL_MARGIN_TB)):
                    value = _int_attr(tc_pr, name)
                    if value is None:
                        value = default
                    _set_in_order(tc_pr, name, str(_round(value * _f32(s))), _TCPR_ATTR_ORDER)


def _is_placeholder(sp: ET._Element) -> bool:
    nv = sp.find(f"{_P}nvSpPr")
    if nv is None:
        return False
    nv_pr = nv.find(f"{_P}nvPr")
    return nv_pr is not None and nv_pr.find(f"{_P}ph") is not None


def _def_rpr_size(container: Optional[ET._Element]) -> Optional[int]:
    if container is None:
        return None
    def_rpr = container.find(f"{_A}defRPr")
    return _int_attr(def_rpr, 'sz') if def_rpr is not None else None


def _effective_size(tx_body: ET._Element, para: ET._Element,
                    default_size: Callable[[int], Optional[int]]) -> int:
    """Font size a run of ``para`` gets when it states none."""
    p_pr = para.find(f"{_A}pPr")
    level = 0
    if p_pr is not None:
        level = _int_attr(p_pr, 'lvl') or 0
    size = _def_rpr_size(p_pr)
    lst = tx_body.find(f"{_A}lstStyle")
    if size is None and lst is not None:
        size = _def_rpr_size(lst.find(f"{_A}lvl{level + 1}pPr"))
        if size is None:
            size = _def_rpr_size(lst.find(f"{_A}defPPr"))
    if size is None:
        size = default_size(level)
    return size if size is not None else _FALLBACK_FONT_SIZE


def _fix_text_sizes(tx_body: ET._Element,
                    default_size: Callable[[int], Optional[int]]) -> None:
    """Write the effective size into runs that state none."""
    for para in tx_body.findall(f"{_A}p"):
        size = str(_effective_size(tx_body, para, default_size))
        for run in para:
            if run.tag not in (f"{_A}r", f"{_A}fld"):
                continue
            r_pr = run.find(f"{_A}rPr")
            if r_pr is None:
                r_pr = ET.Element(f"{_A}rPr")
                run.insert(0, r_pr)
            if r_pr.get('sz') is None:
                _set_in_order(r_pr, 'sz', size, _RPR_ATTR_ORDER)


def _fix_shape_text_sizes(sp_tree: ET._Element,
                          default_size: Callable[[int], Optional[int]]) -> None:
    for sp in sp_tree.iter(f"{_P}sp"):
        if _is_placeholder(sp):
            continue
        tx_body = sp.find(f"{_P}txBody")
        if tx_body is not None:
            _fix_text_sizes(tx_body, default_size)


def _fix_table_text_sizes(sp_tree: ET._Element,
                          default_size: Callable[[int], Optional[int]]) -> None:
    for tbl in sp_tree.iter(f"{_A}tbl"):
        for tx_body in tbl.iter(f"{_A}txBody"):
            _fix_text_sizes(tx_body, default_size)


def _reset_autofit(sp_tree: ET._Element) -> None:
    """Drop shrink-on-overflow results; they were computed for the old metrics."""
    for autofit in sp_tree.iter(f"{_A}normAutofit"):
        for name in ('fontScale', 'lnSpcReduction'):
            if name in autofit.attrib:
                del autofit.attrib[name]


# -------------------------------------------------------------------- public

def scale_factors(old_size: tuple[int, int], new_size: tuple[int, int],
                  maximize: bool) -> tuple[float, float, float]:
    """``(sx, sy, s)`` for a size change: per-axis factors and the uniform one."""
    sx = new_size[0] / old_size[0]
    sy = new_size[1] / old_size[1]
    if maximize:
        if sx > 1.0 and sy > 1.0:
            s = min(sx, sy)        # grows both ways: grow until one side fills
        elif sx > 1.0 or sy > 1.0:
            s = max(sx, sy)        # grows one way only: grow to fill that side
        else:
            s = 1.0                # never shrinks
    else:
        s = min(sx, sy, 1.0)       # never grows
    return sx, sy, s


def scale_slide(root: ET._Element, old_size: tuple[int, int],
                new_size: tuple[int, int], maximize: bool,
                default_size: Callable[[int], Optional[int]]) -> None:
    """Scale a slide uniformly and centre it on the new slide size."""
    _, _, s = scale_factors(old_size, new_size, maximize)
    sp_tree = root.find(f"{_P}cSld/{_P}spTree")
    if sp_tree is None:
        return
    f = _f32(s)
    dx = _f32((new_size[0] - old_size[0] * s) / 2 / _EMU_PER_POINT)
    dy = _f32((new_size[1] - old_size[1] * s) / 2 / _EMU_PER_POINT)
    _transform_shapes(sp_tree, _linear_map(f, f, dx, dy))
    if s != 1.0:
        _fix_table_text_sizes(sp_tree, default_size)
        _scale_tables(sp_tree, s, s, s)
        _scale_text_metrics(sp_tree, s, insets=True)
        _fix_shape_text_sizes(sp_tree, default_size)
        _reset_autofit(sp_tree)


def scale_layout_or_master(root: ET._Element, old_size: tuple[int, int],
                           new_size: tuple[int, int], maximize: bool) -> None:
    """Stretch a layout or master to the new slide size."""
    sx, sy, s = scale_factors(old_size, new_size, maximize)
    sp_tree = root.find(f"{_P}cSld/{_P}spTree")
    if sp_tree is not None:
        fx = _f32(_to_pt(new_size[0]) / _to_pt(old_size[0]))
        fy = _f32(_to_pt(new_size[1]) / _to_pt(old_size[1]))
        _transform_shapes(sp_tree, _linear_map(fx, fy, 0.0, 0.0))
    if s != 1.0:
        if sp_tree is not None:
            _scale_tables(sp_tree, sx, sy, s)
        _scale_text_metrics(root, s, insets=False)
