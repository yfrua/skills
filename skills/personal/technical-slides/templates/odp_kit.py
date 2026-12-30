#!/usr/bin/env python3
"""Reusable ODP builder kit implementing the visual style in VISUAL-STYLE.md.

Requires: lxml, Pillow.
Supports both creating a fresh 16:9 .odp deck (create_blank_odp) and patching
an existing LibreOffice-saved .odp while preserving its masters and custom edits.
"""

import copy
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from lxml import etree
from PIL import Image, ImageDraw

# 16:9 widescreen safe content bounds (cm)
PAGE_W_CM = 33.867
PAGE_H_CM = 19.05
X_LEFT = 0.90
X_RIGHT = 33.17
W_FULL = X_RIGHT - X_LEFT  # 32.27 cm
Y_TOP = 2.65
Y_BOTTOM = 17.45
H_AREA = Y_BOTTOM - Y_TOP  # 14.80 cm

ODP_NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
    "presentation": "urn:oasis:names:tc:opendocument:xmlns:presentation:1.0",
    "manifest": "urn:oasis:names:tc:opendocument:xmlns:manifest:1.0",
}

MIMETYPE_ODP = b"application/vnd.oasis.opendocument.presentation"
MIMETYPE_ODF = b"application/vnd.oasis.opendocument.formula"
MIMETYPE_ODT = b"application/vnd.oasis.opendocument.text"
MATH_COLOR_RGB = (12, 74, 110)  # #0C4A6E deep slate-teal


def qname(ns, prefix, local):
    return f"{{{ns[prefix]}}}{local}"


def ensure_style(auto_styles, ns, name, builder):
    sname = qname(ns, "style", "name")
    for ch in auto_styles:
        if ch.attrib.get(sname) == name:
            return
    auto_styles.append(builder())


def ensure_styles(auto_styles, ns):
    """Explicitly register all text, paragraph, graphic, and table-cell styles.

    LibreOffice rewrites automatic style names on every save, so builders must
    always register every style name they emit.
    """
    def text_style(name, font, pt, color, bold=False, italic=False, text_position=None,
                   underline_style=None):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "text"},
        )
        weight = "bold" if bold else "normal"
        fstyle = "italic" if italic else "normal"
        props = {
            qname(ns, "fo", "color"): color,
            qname(ns, "style", "font-name"): font,
            qname(ns, "fo", "font-size"): pt,
            qname(ns, "fo", "font-weight"): weight,
            qname(ns, "fo", "font-style"): fstyle,
            qname(ns, "style", "font-size-asian"): pt,
            qname(ns, "style", "font-weight-asian"): weight,
            qname(ns, "style", "font-style-asian"): fstyle,
            qname(ns, "style", "font-size-complex"): pt,
            qname(ns, "style", "font-weight-complex"): weight,
            qname(ns, "style", "font-style-complex"): fstyle,
        }
        if text_position:
            props[qname(ns, "style", "text-position")] = text_position
        if underline_style == "solid":
            props[qname(ns, "style", "text-underline-style")] = "solid"
            props[qname(ns, "style", "text-underline-width")] = "auto"
            props[qname(ns, "style", "text-underline-color")] = "font-color"
        elif underline_style == "none":
            props[qname(ns, "style", "text-underline-style")] = "none"
        etree.SubElement(st, qname(ns, "style", "text-properties"), props)
        return st

    def ensure_text_script_variants(base_name, font, pt, color, bold=False):
        ensure_style(
            auto_styles, ns, f"{base_name}_sub",
            lambda n=f"{base_name}_sub", f=font, p=pt, c=color, b=bold: text_style(
                n, f, p, c, bold=b, text_position="-25% 65%"
            ),
        )
        ensure_style(
            auto_styles, ns, f"{base_name}_sup",
            lambda n=f"{base_name}_sup", f=font, p=pt, c=color, b=bold: text_style(
                n, f, p, c, bold=b, text_position="30% 65%"
            ),
        )
        ensure_style(
            auto_styles, ns, f"{base_name}_it",
            lambda n=f"{base_name}_it", f=font, p=pt, c=color, b=bold: text_style(
                n, f, p, c, bold=b, italic=True
            ),
        )
        link_color = "#ffffff" if color.lower() == "#ffffff" else "#0b80c3"
        ensure_style(
            auto_styles, ns, f"{base_name}_link",
            lambda n=f"{base_name}_link", f=font, p=pt, c=link_color: text_style(
                n, f, p, c, bold=True, underline_style="solid"
            ),
        )

    def para_style(name, align="left", mt="0.04cm", mb="0.10cm", lh="115%", ml="0cm", ti="0cm"):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "paragraph"},
        )
        props = {
            qname(ns, "fo", "text-align"): align,
            qname(ns, "fo", "margin-top"): mt,
            qname(ns, "fo", "margin-bottom"): mb,
            qname(ns, "fo", "line-height"): lh,
        }
        if ml != "0cm":
            props[qname(ns, "fo", "margin-left")] = ml
        if ti != "0cm":
            props[qname(ns, "fo", "text-indent")] = ti
        etree.SubElement(st, qname(ns, "style", "paragraph-properties"), props)
        return st

    def graphic_style(name, fill="none", fill_color=None, stroke="none", stroke_color=None,
                      stroke_w="0cm", pad="0.15cm", halign="left", valign="top"):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "graphic"},
        )
        attrs = {
            qname(ns, "draw", "stroke"): stroke,
            qname(ns, "svg", "stroke-width"): stroke_w,
            qname(ns, "draw", "fill"): fill,
            qname(ns, "fo", "padding-top"): pad,
            qname(ns, "fo", "padding-bottom"): pad,
            qname(ns, "fo", "padding-left"): pad,
            qname(ns, "fo", "padding-right"): pad,
            qname(ns, "draw", "textarea-horizontal-align"): halign,
            qname(ns, "draw", "textarea-vertical-align"): valign,
        }
        if fill_color:
            attrs[qname(ns, "draw", "fill-color")] = fill_color
        if stroke_color:
            attrs[qname(ns, "svg", "stroke-color")] = stroke_color
        etree.SubElement(st, qname(ns, "style", "graphic-properties"), attrs)
        return st

    def table_cell_style(name, fill_color, border_color="#cbd5e1", border_w="0.025cm",
                         pad_lr="0.16cm", pad_tb="0.10cm", valign="middle"):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "table-cell"},
        )
        etree.SubElement(
            st,
            qname(ns, "style", "graphic-properties"),
            {qname(ns, "draw", "fill"): "solid", qname(ns, "draw", "fill-color"): fill_color},
        )
        etree.SubElement(
            st,
            qname(ns, "style", "table-cell-properties"),
            {
                qname(ns, "fo", "background-color"): fill_color,
                qname(ns, "fo", "border"): f"{border_w} solid {border_color}",
                qname(ns, "fo", "padding-left"): pad_lr,
                qname(ns, "fo", "padding-right"): pad_lr,
                qname(ns, "fo", "padding-top"): pad_tb,
                qname(ns, "fo", "padding-bottom"): pad_tb,
                qname(ns, "style", "vertical-align"): valign,
            },
        )
        return st

    def table_frame_style(name):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "graphic"},
        )
        etree.SubElement(
            st,
            qname(ns, "style", "graphic-properties"),
            {qname(ns, "draw", "stroke"): "none", qname(ns, "draw", "fill"): "none"},
        )
        return st

    def math_frame_style(name):
        st = etree.Element(
            qname(ns, "style", "style"),
            {qname(ns, "style", "name"): name, qname(ns, "style", "family"): "graphic"},
        )
        etree.SubElement(
            st,
            qname(ns, "style", "graphic-properties"),
            {
                qname(ns, "draw", "stroke"): "none",
                qname(ns, "draw", "fill"): "none",
                qname(ns, "draw", "ole-draw-aspect"): "1",
            },
        )
        return st

    # Slide titles
    ensure_style(auto_styles, ns, "T_ex_t28", lambda: text_style("T_ex_t28", "Georgia", "28pt", "#0b80c3", bold=True))
    ensure_style(auto_styles, ns, "T_ex_t24", lambda: text_style("T_ex_t24", "Georgia", "24pt", "#0b80c3", bold=True))
    ensure_style(auto_styles, ns, "T_ex_t21", lambda: text_style("T_ex_t21", "Georgia", "21pt", "#0b80c3", bold=True))

    # Card headers and body text
    standard_text_specs = [
        ("T_ex_hdr16", "Georgia", "16pt", "#0b80c3", True),
        ("T_ex_hdr15", "Georgia", "15pt", "#0b80c3", True),
        ("T_ex_hdr14", "Georgia", "14pt", "#0b80c3", True),
        ("T_ex_hdr_warn", "Georgia", "15pt", "#b45309", True),
        ("T_ex_hdr_ok", "Georgia", "15pt", "#0f766e", True),
        ("T_ex_14", "Georgia", "14pt", "#1f2937", False),
        ("T_ex_14b", "Georgia", "14pt", "#111827", True),
        ("T_ex_13", "Georgia", "13pt", "#1f2937", False),
        ("T_ex_13b", "Georgia", "13pt", "#111827", True),
        ("T_ex_12", "Georgia", "12pt", "#1f2937", False),
        ("T_ex_12b", "Georgia", "12pt", "#111827", True),
        ("T_ex_11", "Georgia", "11pt", "#1f2937", False),
        ("T_ex_11b", "Georgia", "11pt", "#111827", True),
        ("T_v4_115", "Georgia", "11.5pt", "#1f2937", False),
        ("T_v4_115b", "Georgia", "11.5pt", "#111827", True),
        # Captions and tables (Georgia for tables, Liberation Sans for captions/pills)
        ("T_ex_cap", "Liberation Sans", "11.5pt", "#1e293b", True),
        ("T_ex_cap_em", "Liberation Sans", "11.5pt", "#b45309", True),
        ("T_ex_th", "Georgia", "11.5pt", "#ffffff", True),
        ("T_ex_td", "Georgia", "11pt", "#1f2937", False),
        ("T_ex_tdb", "Georgia", "11pt", "#0f172a", True),
        ("T_ex_td_ok", "Georgia", "11pt", "#0f766e", True),
        ("T_ex_td_bad", "Georgia", "11pt", "#b91c1c", True),
    ]
    for name, font, pt, color, bold in standard_text_specs:
        ensure_style(
            auto_styles, ns, name,
            lambda n=name, f=font, p=pt, c=color, b=bold: text_style(n, f, p, c, bold=b),
        )
        ensure_text_script_variants(name, font, pt, color, bold=bold)
    ensure_style(auto_styles, ns, "T_ex_footer", lambda: text_style("T_ex_footer", "Liberation Sans", "10pt", "#64748b"))

    # Divider text styles
    ensure_style(auto_styles, ns, "T_div_eyebrow", lambda: text_style("T_div_eyebrow", "Liberation Sans", "18pt", "#0b80c3", bold=True))
    ensure_style(auto_styles, ns, "T_div_title", lambda: text_style("T_div_title", "Georgia", "34pt", "#0f172a", bold=True))
    ensure_style(auto_styles, ns, "T_div_sub", lambda: text_style("T_div_sub", "Georgia", "15.5pt", "#334155"))
    ensure_style(auto_styles, ns, "T_div_pill_on", lambda: text_style("T_div_pill_on", "Liberation Sans", "12pt", "#ffffff", bold=True, underline_style="none"))
    ensure_style(auto_styles, ns, "T_div_pill_off", lambda: text_style("T_div_pill_off", "Liberation Sans", "12pt", "#64748b", underline_style="none"))
    ensure_style(auto_styles, ns, "T_ex_back_pill", lambda: text_style("T_ex_back_pill", "Georgia", "11pt", "#0b80c3", bold=True, underline_style="none"))

    # Paragraph styles (including hanging indents)
    ensure_style(auto_styles, ns, "P_title", lambda: para_style("P_title", "left", "0cm", "0cm", "105%"))
    ensure_style(auto_styles, ns, "P_ex_bul", lambda: para_style("P_ex_bul", "left", "0.04cm", "0.12cm", "116%"))
    ensure_style(auto_styles, ns, "P_ex_bul_sm", lambda: para_style("P_ex_bul_sm", "left", "0.03cm", "0.09cm", "114%"))
    ensure_style(auto_styles, ns, "P_ex_sub", lambda: para_style("P_ex_sub", "left", "0.10cm", "0.09cm", "112%"))
    ensure_style(auto_styles, ns, "P_ex_cap", lambda: para_style("P_ex_cap", "center", "0cm", "0cm", "105%"))
    ensure_style(auto_styles, ns, "P_ex_tbl", lambda: para_style("P_ex_tbl", "left", "0cm", "0cm", "110%"))
    ensure_style(auto_styles, ns, "P_ex_tblc", lambda: para_style("P_ex_tblc", "center", "0cm", "0cm", "110%"))
    ensure_style(auto_styles, ns, "P_div_left", lambda: para_style("P_div_left", "left", "0cm", "0cm", "112%"))
    ensure_style(auto_styles, ns, "P_div_ctr", lambda: para_style("P_div_ctr", "center", "0cm", "0cm", "105%"))
    ensure_style(auto_styles, ns, "P_v4_bul", lambda: para_style("P_v4_bul", "left", "0.03cm", "0.10cm", "116%", ml="0.32cm", ti="-0.32cm"))
    ensure_style(auto_styles, ns, "P_v4_subbul", lambda: para_style("P_v4_subbul", "left", "0.02cm", "0.08cm", "114%", ml="0.78cm", ti="-0.30cm"))
    ensure_style(auto_styles, ns, "P_v4_subnum", lambda: para_style("P_v4_subnum", "left", "0.02cm", "0.08cm", "114%", ml="0.76cm", ti="-0.42cm"))

    # Graphic boxes
    ensure_style(auto_styles, ns, "gr_ex_txt", lambda: graphic_style("gr_ex_txt", fill="none", stroke="none", pad="0.08cm"))
    ensure_style(auto_styles, ns, "gr_ex_plain", lambda: graphic_style("gr_ex_plain", fill="none", stroke="none", pad="0cm", halign="left", valign="top"))
    ensure_style(auto_styles, ns, "gr_ex_math", lambda: math_frame_style("gr_ex_math"))
    ensure_style(auto_styles, ns, "gr_ex_card", lambda: graphic_style("gr_ex_card", fill="solid", fill_color="#f4f8fb", stroke="solid", stroke_color="#cbd5e1", stroke_w="0.03cm", pad="0.28cm"))
    ensure_style(auto_styles, ns, "gr_ex_card_blue", lambda: graphic_style("gr_ex_card_blue", fill="solid", fill_color="#eef6fc", stroke="solid", stroke_color="#7cb8e0", stroke_w="0.035cm", pad="0.26cm"))
    ensure_style(auto_styles, ns, "gr_ex_card_accent", lambda: graphic_style("gr_ex_card_accent", fill="solid", fill_color="#fff7ed", stroke="solid", stroke_color="#fdba74", stroke_w="0.035cm", pad="0.25cm"))
    ensure_style(auto_styles, ns, "gr_ex_card_ok", lambda: graphic_style("gr_ex_card_ok", fill="solid", fill_color="#f0fdfa", stroke="solid", stroke_color="#5eead4", stroke_w="0.035cm", pad="0.25cm"))
    ensure_style(auto_styles, ns, "gr_ex_cap", lambda: graphic_style("gr_ex_cap", fill="none", stroke="none", pad="0.02cm", halign="center", valign="middle"))
    ensure_style(auto_styles, ns, "gr_ex_img", lambda: graphic_style("gr_ex_img", fill="none", stroke="none", pad="0cm", halign="center", valign="middle"))
    ensure_style(auto_styles, ns, "gr_ex_tbl", lambda: table_frame_style("gr_ex_tbl"))
    ensure_style(auto_styles, ns, "gr_div_bar", lambda: graphic_style("gr_div_bar", fill="solid", fill_color="#0b80c3", stroke="none", pad="0cm"))
    ensure_style(auto_styles, ns, "gr_div_pill_on", lambda: graphic_style("gr_div_pill_on", fill="solid", fill_color="#0b80c3", stroke="solid", stroke_color="#0b80c3", stroke_w="0.03cm", pad="0.10cm", halign="center", valign="middle"))
    ensure_style(auto_styles, ns, "gr_div_pill_off", lambda: graphic_style("gr_div_pill_off", fill="solid", fill_color="#f1f5f9", stroke="solid", stroke_color="#cbd5e1", stroke_w="0.025cm", pad="0.10cm", halign="center", valign="middle"))
    ensure_style(auto_styles, ns, "gr_ex_back_pill", lambda: graphic_style("gr_ex_back_pill", fill="solid", fill_color="#f0f7fc", stroke="solid", stroke_color="#93c5fd", stroke_w="0.025cm", pad="0.06cm", halign="center", valign="middle"))

    # Table cell styles
    ensure_style(auto_styles, ns, "tc_ex_hdr", lambda: table_cell_style("tc_ex_hdr", "#0b80c3", "#0b80c3", "0.025cm", "0.16cm", "0.11cm"))
    ensure_style(auto_styles, ns, "tc_ex_even", lambda: table_cell_style("tc_ex_even", "#ffffff", "#cbd5e1", "0.02cm", "0.16cm", "0.09cm"))
    ensure_style(auto_styles, ns, "tc_ex_odd", lambda: table_cell_style("tc_ex_odd", "#f1f5f9", "#cbd5e1", "0.02cm", "0.16cm", "0.09cm"))
    ensure_style(auto_styles, ns, "tc_ex_hi", lambda: table_cell_style("tc_ex_hi", "#e0f2fe", "#7cb8e0", "0.025cm", "0.16cm", "0.09cm"))
    ensure_style(auto_styles, ns, "tc_ex_warn", lambda: table_cell_style("tc_ex_warn", "#fef3c7", "#f59e0b", "0.025cm", "0.16cm", "0.09cm"))


def _svg_dimensions(svg_bytes):
    """Return positive intrinsic (width, height) from an SVG viewBox or root size attributes."""
    root = etree.fromstring(svg_bytes)
    vb = root.attrib.get("viewBox", "").strip()
    if vb:
        parts = [p for p in re.split(r"[\s,]+", vb) if p]
        if len(parts) == 4:
            w, h = float(parts[2]), float(parts[3])
            if w > 0 and h > 0:
                return w, h

    def parse_dim(raw):
        s = raw.strip()
        m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*(px)?", s)
        if m:
            return float(m.group(1))
        return _parse_length_cm(s)

    w_raw = root.attrib.get("width", "")
    h_raw = root.attrib.get("height", "")
    if w_raw and h_raw:
        w, h = parse_dim(w_raw), parse_dim(h_raw)
        if w > 0 and h > 0:
            return w, h
    raise ValueError("Unable to determine positive intrinsic dimensions from SVG.")


class PictureStore:
    """Content-hashed PNG/SVG/raster registry for embedding images without duplicates."""

    def __init__(self, prefix="kit"):
        self.prefix = prefix
        self.by_href = {}
        self.dims = {}
        self.mime_types = {}

    def register(self, path):
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Missing plot: {path}")
        with open(path, "rb") as fh:
            data = fh.read()
        digest = hashlib.sha256(data).hexdigest()[:16]
        ext = os.path.splitext(path)[1].lstrip(".").lower() or "png"
        href = f"Pictures/{self.prefix}_{digest}.{ext}"
        if href not in self.by_href:
            self.by_href[href] = data
            if ext == "svg":
                self.mime_types[href] = "image/svg+xml"
                self.dims[href] = _svg_dimensions(data)
            else:
                self.mime_types[href] = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
                with Image.open(path) as im:
                    self.dims[href] = im.size
        return href, self.dims[href]

    def get_mime_type(self, href):
        return self.mime_types.get(href, "image/png")


def ensure_font_faces(doc_root, ns):
    """Ensure Georgia and Liberation Sans font-face declarations exist."""
    office_uri = ns["office"]
    style_uri = ns["style"]
    svg_uri = ns["svg"]
    ff_tag = f"{{{office_uri}}}font-face-decls"
    ff_el = doc_root.find(ff_tag)
    if ff_el is None:
        ff_el = etree.Element(ff_tag)
        doc_root.insert(0, ff_el)
    name_attr = f"{{{style_uri}}}name"
    existing = {ch.attrib.get(name_attr) for ch in ff_el}
    for fname, family in [
        ("Georgia", "Georgia"),
        ("Liberation Sans", "'Liberation Sans'"),
    ]:
        if fname not in existing:
            etree.SubElement(
                ff_el,
                f"{{{style_uri}}}font-face",
                {
                    name_attr: fname,
                    f"{{{svg_uri}}}font-family": family,
                    f"{{{style_uri}}}font-family-generic": "roman",
                    f"{{{style_uri}}}font-pitch": "variable",
                },
            )


def create_blank_odp(out_path, footer_text=""):
    """Create a minimal valid 16:9 (33.867 x 19.05 cm) blank .odp archive."""
    font_decls = """  <office:font-face-decls>
    <style:font-face style:name="Georgia" svg:font-family="Georgia" style:font-family-generic="roman" style:font-pitch="variable"/>
    <style:font-face style:name="Liberation Sans" svg:font-family="'Liberation Sans'" style:font-family-generic="swiss" style:font-pitch="variable"/>
  </office:font-face-decls>"""

    styles_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles
  xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
  xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
  xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
  xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
  xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
  xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
  xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"
  office:version="1.2">
{font_decls}
  <office:styles>
    <style:default-style style:family="graphic">
      <style:graphic-properties draw:stroke="none" draw:fill="none"/>
      <style:text-properties style:font-name="Georgia" fo:font-size="12pt" fo:color="#1f2937"/>
    </style:default-style>
  </office:styles>
  <office:automatic-styles>
    <style:page-layout style:name="PM0">
      <style:page-layout-properties fo:margin-top="0cm" fo:margin-bottom="0cm"
        fo:margin-left="0cm" fo:margin-right="0cm"
        fo:page-width="21cm" fo:page-height="29.7cm"
        style:print-orientation="portrait"/>
    </style:page-layout>
    <style:page-layout style:name="PM1">
      <style:page-layout-properties fo:margin-top="0cm" fo:margin-bottom="0cm"
        fo:margin-left="0cm" fo:margin-right="0cm"
        fo:page-width="{PAGE_W_CM}cm" fo:page-height="{PAGE_H_CM}cm"
        style:print-orientation="landscape"/>
    </style:page-layout>
    <style:style style:name="Mdp1" style:family="drawing-page">
      <style:drawing-page-properties draw:background-size="full" draw:fill="solid" draw:fill-color="#ffffff"/>
    </style:style>
  </office:automatic-styles>
  <office:master-styles>
    <style:master-page style:name="Default" style:page-layout-name="PM1" draw:style-name="Mdp1">
      <presentation:notes style:page-layout-name="PM0">
        <draw:page-thumbnail draw:layer="backgroundobjects" svg:width="19.798cm" svg:height="11.136cm" svg:x="0.6cm" svg:y="2.257cm" presentation:class="page"/>
        <draw:frame draw:layer="backgroundobjects" svg:width="16.799cm" svg:height="13.364cm" svg:x="2.1cm" svg:y="14.107cm" presentation:class="notes" presentation:placeholder="true"><draw:text-box/></draw:frame>
      </presentation:notes>
    </style:master-page>
  </office:master-styles>
</office:document-styles>
""".encode("utf-8")

    content_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
  xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
  xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
  xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
  xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
  xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
  xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
  xmlns:xlink="http://www.w3.org/1999/xlink"
  xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
  xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"
  office:version="1.2">
{font_decls}
  <office:automatic-styles>
    <style:style style:name="dp1" style:family="drawing-page">
      <style:drawing-page-properties draw:background-size="full" draw:fill="solid" draw:fill-color="#ffffff"/>
    </style:style>
  </office:automatic-styles>
  <office:body>
    <office:presentation/>
  </office:body>
</office:document-content>
""".encode("utf-8")

    manifest_xml = """<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
  <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/>
  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
  <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>
</manifest:manifest>
""".encode("utf-8")

    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(out_path, "w") as zout:
        zout.writestr("mimetype", MIMETYPE_ODP, compress_type=zipfile.ZIP_STORED)
        zout.writestr("styles.xml", styles_xml, compress_type=zipfile.ZIP_DEFLATED)
        zout.writestr("content.xml", content_xml, compress_type=zipfile.ZIP_DEFLATED)
        zout.writestr("META-INF/manifest.xml", manifest_xml, compress_type=zipfile.ZIP_DEFLATED)

    return footer_text


def _parse_length_cm(val):
    """Convert an ODF length string (cm, mm, in, pt) to centimeters."""
    s = val.strip()
    m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*(cm|mm|in|pt)", s)
    if not m:
        raise ValueError(f"Unsupported ODF length: {val!r}")
    num = float(m.group(1))
    unit = m.group(2)
    if unit == "cm":
        return num
    if unit == "mm":
        return num / 10.0
    if unit == "in":
        return num * 2.54
    if unit == "pt":
        return num * 2.54 / 72.0
    raise ValueError(f"Unsupported ODF length unit: {unit!r}")


class MathObjectStore:
    """Registry for native LibreOffice Math OLE objects (MathML + StarMath 5.0)."""

    def __init__(self, start_index=1):
        self.next_idx = start_index
        self.objects = {}
        self.sizes_cm = {}

    @classmethod
    def from_entries(cls, orig_entries):
        """Start numbering after any existing Object N/ entries in a deck."""
        max_idx = 0
        for info, _ in orig_entries:
            m = re.match(r"^Object (\d+)/", info.filename)
            if m:
                max_idx = max(max_idx, int(m.group(1)))
        return cls(start_index=max_idx + 1)

    def register(self, starmath, color_rgb=MATH_COLOR_RGB, base_font_pt=12,
                 font_name="Georgia", margin_hmm=20, wrap_color=True, mathml_xml=None):
        """Register a formula object and return its directory name (e.g. 'Object 1')."""
        obj_name = f"Object {self.next_idx}"
        self.next_idx += 1

        if wrap_color and color_rgb is not None:
            r, g, b = color_rgb
            expr = f"color rgb {r} {g} {b} {{ {starmath} }}"
        else:
            expr = starmath

        if mathml_xml is not None:
            content_bytes = mathml_xml.encode("utf-8") if isinstance(mathml_xml, str) else mathml_xml
        else:
            math_ns = "http://www.w3.org/1998/Math/MathML"
            math_el = etree.Element(f"{{{math_ns}}}math", nsmap={None: math_ns}, display="block")
            sem_el = etree.SubElement(math_el, f"{{{math_ns}}}semantics")
            ann_el = etree.SubElement(sem_el, f"{{{math_ns}}}annotation", encoding="StarMath 5.0")
            ann_el.text = expr
            content_bytes = etree.tostring(math_el, xml_declaration=True, encoding="UTF-8")

        office_ns = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
        config_ns = "urn:oasis:names:tc:opendocument:xmlns:config:1.0"
        ooo_ns = "http://openoffice.org/2004/office"
        settings_el = etree.Element(
            f"{{{office_ns}}}document-settings",
            nsmap={"office": office_ns, "config": config_ns, "ooo": ooo_ns},
            attrib={f"{{{office_ns}}}version": "1.3"},
        )
        office_settings = etree.SubElement(settings_el, f"{{{office_ns}}}settings")
        cfg_set = etree.SubElement(
            office_settings,
            f"{{{config_ns}}}config-item-set",
            {f"{{{config_ns}}}name": "ooo:configuration-settings"},
        )
        items = [
            ("BaseFontHeight", "short", str(base_font_pt)),
            ("FontNameVariables", "string", font_name),
            ("FontNameFunctions", "string", font_name),
            ("FontNameNumbers", "string", font_name),
            ("FontNameText", "string", font_name),
            ("LeftMargin", "short", str(margin_hmm)),
            ("RightMargin", "short", str(margin_hmm)),
            ("TopMargin", "short", str(margin_hmm)),
            ("BottomMargin", "short", str(margin_hmm)),
        ]
        for cname, ctype, cval in items:
            ci = etree.SubElement(
                cfg_set,
                f"{{{config_ns}}}config-item",
                {f"{{{config_ns}}}name": cname, f"{{{config_ns}}}type": ctype},
            )
            ci.text = cval
        settings_bytes = etree.tostring(settings_el, xml_declaration=True, encoding="UTF-8")

        self.objects[obj_name] = {"content": content_bytes, "settings": settings_bytes}
        return obj_name

    def compile_and_measure(self, lo_profile_dir="/tmp/lo_profile_math", soffice_bin="soffice"):
        """Batch-compile StarMath to MathML and measure intrinsic sizes via LibreOffice Writer."""
        if not self.objects:
            return {}

        tmp_dir = tempfile.mkdtemp(prefix="odp_math_measure_")
        try:
            in_odt = os.path.join(tmp_dir, "measure.odt")
            out_dir = os.path.join(tmp_dir, "out")
            os.makedirs(out_dir, exist_ok=True)

            frames_xml = []
            manifest_entries = [
                '  <manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>',
                '  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>',
            ]
            for obj_name in self.objects:
                frames_xml.append(
                    f'    <draw:frame draw:name="{obj_name}" text:anchor-type="as-char">'
                    f'<draw:object xlink:href="./{obj_name}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
                    f"</draw:frame>"
                )
                manifest_entries.append(
                    f'  <manifest:file-entry manifest:full-path="{obj_name}/" manifest:media-type="application/vnd.oasis.opendocument.formula"/>'
                )
                manifest_entries.append(
                    f'  <manifest:file-entry manifest:full-path="{obj_name}/content.xml" manifest:media-type="text/xml"/>'
                )
                manifest_entries.append(
                    f'  <manifest:file-entry manifest:full-path="{obj_name}/settings.xml" manifest:media-type="text/xml"/>'
                )

            odt_content = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<office:document-content'
                ' xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"'
                ' xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
                ' xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"'
                ' xmlns:xlink="http://www.w3.org/1999/xlink"'
                ' xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"'
                ' office:version="1.2">\n'
                "  <office:body><office:text><text:p>\n"
                + "\n".join(frames_xml)
                + "\n  </text:p></office:text></office:body>\n"
                "</office:document-content>\n"
            ).encode("utf-8")

            odt_manifest = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">\n'
                + "\n".join(manifest_entries)
                + "\n</manifest:manifest>\n"
            ).encode("utf-8")

            with zipfile.ZipFile(in_odt, "w") as zout:
                zout.writestr("mimetype", MIMETYPE_ODT, compress_type=zipfile.ZIP_STORED)
                zout.writestr("content.xml", odt_content, compress_type=zipfile.ZIP_DEFLATED)
                for obj_name, payload in self.objects.items():
                    zout.writestr(f"{obj_name}/content.xml", payload["content"], compress_type=zipfile.ZIP_DEFLATED)
                    zout.writestr(f"{obj_name}/settings.xml", payload["settings"], compress_type=zipfile.ZIP_DEFLATED)
                zout.writestr("META-INF/manifest.xml", odt_manifest, compress_type=zipfile.ZIP_DEFLATED)

            subprocess.run(
                [
                    soffice_bin,
                    f"-env:UserInstallation=file://{lo_profile_dir}",
                    "--headless",
                    "--convert-to",
                    "odt",
                    "--outdir",
                    out_dir,
                    in_odt,
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            out_odt = os.path.join(out_dir, "measure.odt")
            draw_ns = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
            svg_ns = "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
            with zipfile.ZipFile(out_odt, "r") as zin:
                root = etree.fromstring(zin.read("content.xml"))
                for fr in root.findall(f".//{{{draw_ns}}}frame"):
                    name = fr.attrib.get(f"{{{draw_ns}}}name")
                    w_str = fr.attrib.get(f"{{{svg_ns}}}width")
                    h_str = fr.attrib.get(f"{{{svg_ns}}}height")
                    if name in self.objects and w_str and h_str:
                        self.sizes_cm[name] = (_parse_length_cm(w_str), _parse_length_cm(h_str))
                for obj_name in self.objects:
                    cpath = f"{obj_name}/content.xml"
                    if cpath in zin.namelist():
                        self.objects[obj_name]["content"] = zin.read(cpath)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

        return dict(self.sizes_cm)

    def get_size_cm(self, obj_name):
        return self.sizes_cm.get(obj_name)


def add_math_object(page, ns, obj_name, x, y, w, h, name=None):
    """Embed a registered MathObjectStore formula frame at explicit cm coordinates."""
    frame_name = name or f"Math_{obj_name.replace(' ', '_')}"
    fr = etree.SubElement(
        page,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): frame_name,
            qname(ns, "draw", "style-name"): "gr_ex_math",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "x"): f"{x:.3f}cm",
            qname(ns, "svg", "y"): f"{y:.3f}cm",
            qname(ns, "svg", "width"): f"{w:.3f}cm",
            qname(ns, "svg", "height"): f"{h:.3f}cm",
        },
    )
    etree.SubElement(
        fr,
        qname(ns, "draw", "object"),
        {
            qname(ns, "xlink", "href"): f"./{obj_name}",
            qname(ns, "xlink", "type"): "simple",
            qname(ns, "xlink", "show"): "embed",
            qname(ns, "xlink", "actuate"): "onLoad",
        },
    )
    return fr


def add_math_fit(page, ns, math_store, obj_name, x, y, max_w, max_h=None,
                 scale=1.0, halign="center", valign="top", name=None):
    """Place a compiled formula preserving its intrinsic aspect ratio."""
    nat = math_store.get_size_cm(obj_name)
    if nat is None:
        raise ValueError(
            f"Missing intrinsic size for {obj_name}; call math_store.compile_and_measure() first."
        )
    nat_w, nat_h = nat
    w = nat_w * scale
    h = nat_h * scale
    if w > max_w:
        factor = max_w / w
        w *= factor
        h *= factor
    if max_h is not None and h > max_h:
        factor = max_h / h
        w *= factor
        h *= factor

    if halign == "center":
        fx = x + (max_w - w) / 2.0
    elif halign == "right":
        fx = x + (max_w - w)
    else:
        fx = x

    if max_h is not None:
        if valign == "center":
            fy = y + (max_h - h) / 2.0
        elif valign == "bottom":
            fy = y + (max_h - h)
        else:
            fy = y
    else:
        fy = y

    add_math_object(page, ns, obj_name, fx, fy, w, h, name=name)
    return fx, fy, w, h


def _append_rich_spans(p, ns, segs, base_style, bold_style=None):
    """Append text spans supporting bool bold flags, sub/sup/it modes, and optional href links."""
    ts = qname(ns, "text", "style-name")
    b_st = bold_style or base_style
    for seg in segs:
        if len(seg) == 3:
            seg_text, mode, href = seg
        else:
            seg_text, mode = seg
            href = None

        if mode is True:
            style_name = b_st
        elif mode is False or mode is None or mode == "norm":
            style_name = base_style
        elif mode == "sub":
            style_name = f"{base_style}_sub"
        elif mode == "sup":
            style_name = f"{base_style}_sup"
        elif mode == "it":
            style_name = f"{base_style}_it"
        elif mode == "bsub":
            style_name = f"{b_st}_sub"
        elif mode == "bsup":
            style_name = f"{b_st}_sup"
        elif mode == "bit":
            style_name = f"{b_st}_it"
        elif mode == "link":
            style_name = f"{base_style}_link"
        elif mode == "plain_link":
            style_name = base_style
        elif isinstance(mode, str) and mode.startswith("style:"):
            style_name = mode[6:]
        else:
            raise ValueError(f"Unsupported span mode: {mode!r}")

        sp = etree.SubElement(p, qname(ns, "text", "span"), {ts: style_name})
        if href:
            a = etree.SubElement(
                sp,
                qname(ns, "text", "a"),
                {
                    qname(ns, "xlink", "href"): href,
                    qname(ns, "xlink", "type"): "simple",
                },
            )
            a.text = seg_text
        else:
            sp.text = seg_text


def add_rich_paragraphs(tb, ns, items, p_style="P_v4_bul", body_style="T_ex_12",
                        bold_style="T_ex_12b", hdr_style="T_ex_hdr15"):
    ts = qname(ns, "text", "style-name")
    for item in items:
        kind = item[0]
        if kind == "hdr":
            st = item[2] if len(item) > 2 else hdr_style
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: "P_ex_sub"})
            if isinstance(item[1], list):
                _append_rich_spans(p, ns, item[1], st, st)
            else:
                sp = etree.SubElement(p, qname(ns, "text", "span"), {ts: st})
                sp.text = item[1]
        elif kind == "txt":
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: p_style})
            if isinstance(item[1], list):
                _append_rich_spans(p, ns, item[1], body_style, bold_style)
            else:
                sp = etree.SubElement(p, qname(ns, "text", "span"), {ts: body_style})
                sp.text = item[1]
        elif kind == "bul":
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: p_style})
            sp_b = etree.SubElement(p, qname(ns, "text", "span"), {ts: bold_style})
            sp_b.text = "\u2022 "
            _append_rich_spans(p, ns, item[1], body_style, bold_style)
        elif kind == "subbul":
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: "P_v4_subbul"})
            sp_b = etree.SubElement(p, qname(ns, "text", "span"), {ts: bold_style})
            sp_b.text = "\u2013 "
            _append_rich_spans(p, ns, item[1], body_style, bold_style)
        elif kind == "num":
            n_label, segs = item[1], item[2]
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: p_style})
            sp_b = etree.SubElement(p, qname(ns, "text", "span"), {ts: bold_style})
            sp_b.text = f"{n_label} "
            _append_rich_spans(p, ns, segs, body_style, bold_style)
        elif kind == "subnum":
            n_label, segs = item[1], item[2]
            p = etree.SubElement(tb, qname(ns, "text", "p"), {ts: "P_v4_subnum"})
            sp_b = etree.SubElement(p, qname(ns, "text", "span"), {ts: bold_style})
            sp_b.text = f"{n_label} "
            _append_rich_spans(p, ns, segs, body_style, bold_style)


def create_base_page(ns, page_name, title, master_page_name="Default",
                     page_style="dp1", layout_name=None, footer_name=None):
    attrs = {
        qname(ns, "draw", "name"): page_name,
        qname(ns, "draw", "style-name"): page_style,
        qname(ns, "draw", "master-page-name"): master_page_name,
    }
    if layout_name:
        attrs[qname(ns, "presentation", "presentation-page-layout-name")] = layout_name
    if footer_name:
        attrs[qname(ns, "presentation", "use-footer-name")] = footer_name
    page = etree.Element(qname(ns, "draw", "page"), attrs)

    if len(title) > 66:
        t_span = "T_ex_t21"
    elif len(title) > 54:
        t_span = "T_ex_t24"
    else:
        t_span = "T_ex_t28"

    tf = etree.SubElement(
        page,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): "Title",
            qname(ns, "draw", "style-name"): "gr_ex_txt",
            qname(ns, "draw", "text-style-name"): "P_title",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "width"): "32.662cm",
            qname(ns, "svg", "height"): "2.093cm",
            qname(ns, "svg", "x"): "0.907cm",
            qname(ns, "svg", "y"): "0.481cm",
        },
    )
    tb = etree.SubElement(tf, qname(ns, "draw", "text-box"))
    tp = etree.SubElement(tb, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): "P_title"})
    ts = etree.SubElement(tp, qname(ns, "text", "span"), {qname(ns, "text", "style-name"): t_span})
    ts.text = title
    return page


def add_box(page, ns, x, y, w, h, items, style="gr_ex_card", p_style="P_v4_bul",
            body_style="T_ex_12", bold_style="T_ex_12b", hdr_style="T_ex_hdr15", name="Text Box"):
    fr = etree.SubElement(
        page,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): name,
            qname(ns, "draw", "style-name"): style,
            qname(ns, "draw", "text-style-name"): p_style,
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "x"): f"{x:.3f}cm",
            qname(ns, "svg", "y"): f"{y:.3f}cm",
            qname(ns, "svg", "width"): f"{w:.3f}cm",
            qname(ns, "svg", "height"): f"{h:.3f}cm",
        },
    )
    tb = etree.SubElement(fr, qname(ns, "draw", "text-box"))
    add_rich_paragraphs(tb, ns, items, p_style=p_style, body_style=body_style,
                        bold_style=bold_style, hdr_style=hdr_style)
    return fr


def add_footer(page, ns, text, dt_template=None):
    if dt_template is not None:
        page.append(copy.deepcopy(dt_template))
        return
    if not text:
        return
    add_box(page, ns, 2.328, 17.657, 12.0, 0.90, [("txt", text)],
            style="gr_ex_txt", p_style="P_div_left", body_style="T_ex_footer",
            bold_style="T_ex_footer", name="Footer")


def add_image_fit(page, ns, pic_store, img_path, x, y, max_w, max_h, caption=None,
                  cap_h=0.50, cap_style="T_ex_cap", valign="center"):
    href, (w_px, h_px) = pic_store.register(img_path)
    ratio = w_px / h_px
    c_h = cap_h if caption else 0.0
    avail_h = max_h - c_h
    w_cm = min(max_w, avail_h * ratio)
    h_cm = w_cm / ratio
    tot_h = c_h + h_cm
    top_y = y + (max_h - tot_h) / 2.0 if valign == "center" else y
    if caption:
        cf = etree.SubElement(
            page,
            qname(ns, "draw", "frame"),
            {
                qname(ns, "draw", "style-name"): "gr_ex_cap",
                qname(ns, "draw", "text-style-name"): "P_ex_cap",
                qname(ns, "draw", "layer"): "layout",
                qname(ns, "svg", "x"): f"{x:.3f}cm",
                qname(ns, "svg", "y"): f"{top_y:.3f}cm",
                qname(ns, "svg", "width"): f"{max_w:.3f}cm",
                qname(ns, "svg", "height"): f"{c_h:.3f}cm",
            },
        )
        ctb = etree.SubElement(cf, qname(ns, "draw", "text-box"))
        cp = etree.SubElement(ctb, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): "P_ex_cap"})
        if isinstance(caption, list):
            _append_rich_spans(cp, ns, caption, cap_style, cap_style)
        else:
            cs = etree.SubElement(cp, qname(ns, "text", "span"), {qname(ns, "text", "style-name"): cap_style})
            cs.text = caption

    img_x = x + (max_w - w_cm) / 2.0
    img_y = top_y + c_h
    fr = etree.SubElement(
        page,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "style-name"): "gr_ex_img",
            qname(ns, "draw", "text-style-name"): "P_ex_cap",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "x"): f"{img_x:.3f}cm",
            qname(ns, "svg", "y"): f"{img_y:.3f}cm",
            qname(ns, "svg", "width"): f"{w_cm:.3f}cm",
            qname(ns, "svg", "height"): f"{h_cm:.3f}cm",
        },
    )
    im = etree.SubElement(
        fr,
        qname(ns, "draw", "image"),
        {
            qname(ns, "xlink", "href"): href,
            qname(ns, "xlink", "type"): "simple",
            qname(ns, "xlink", "show"): "embed",
            qname(ns, "xlink", "actuate"): "onLoad",
            qname(ns, "draw", "mime-type"): pic_store.get_mime_type(href),
        },
    )
    etree.SubElement(im, qname(ns, "text", "p"))


def ensure_col_row_styles(auto_styles, ns, col_widths_cm, row_heights_cm):
    col_names = []
    for cw in col_widths_cm:
        cname = f"tcol_{int(round(cw * 100))}"
        col_names.append(cname)

        def make_col(n=cname, w=cw):
            st = etree.Element(
                qname(ns, "style", "style"),
                {qname(ns, "style", "name"): n, qname(ns, "style", "family"): "table-column"},
            )
            etree.SubElement(st, qname(ns, "style", "table-column-properties"),
                             {qname(ns, "style", "column-width"): f"{w:.3f}cm"})
            return st

        ensure_style(auto_styles, ns, cname, make_col)

    row_names = []
    for rh in row_heights_cm:
        rname = f"trow_{int(round(rh * 100))}"
        row_names.append(rname)

        def make_row(n=rname, h=rh):
            st = etree.Element(
                qname(ns, "style", "style"),
                {qname(ns, "style", "name"): n, qname(ns, "style", "family"): "table-row"},
            )
            etree.SubElement(st, qname(ns, "style", "table-row-properties"),
                             {qname(ns, "style", "row-height"): f"{h:.3f}cm"})
            return st

        ensure_style(auto_styles, ns, rname, make_row)
    return col_names, row_names


def add_table(page, auto_styles, ns, x, y, col_widths_cm, row_heights_cm, headers, rows,
              col_aligns=None, row_style_overrides=None):
    total_w = sum(col_widths_cm)
    total_h = sum(row_heights_cm)
    col_names, row_names = ensure_col_row_styles(auto_styles, ns, col_widths_cm, row_heights_cm)
    col_aligns = col_aligns or ["left"] * len(col_widths_cm)
    row_style_overrides = row_style_overrides or {}

    fr = etree.SubElement(
        page,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): "Table",
            qname(ns, "draw", "style-name"): "gr_ex_tbl",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "x"): f"{x:.3f}cm",
            qname(ns, "svg", "y"): f"{y:.3f}cm",
            qname(ns, "svg", "width"): f"{total_w:.3f}cm",
            qname(ns, "svg", "height"): f"{total_h:.3f}cm",
        },
    )
    tbl = etree.SubElement(fr, qname(ns, "table", "table"), {qname(ns, "table", "template-name"): "default"})
    for cname in col_names:
        etree.SubElement(tbl, qname(ns, "table", "table-column"), {qname(ns, "table", "style-name"): cname})

    tr_h = etree.SubElement(tbl, qname(ns, "table", "table-row"), {qname(ns, "table", "style-name"): row_names[0]})
    for c_idx, htext in enumerate(headers):
        tc = etree.SubElement(tr_h, qname(ns, "table", "table-cell"), {qname(ns, "table", "style-name"): "tc_ex_hdr"})
        p_st = "P_ex_tblc" if col_aligns[c_idx] == "center" else "P_ex_tbl"
        p = etree.SubElement(tc, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): p_st})
        if isinstance(htext, list):
            _append_rich_spans(p, ns, htext, "T_ex_th", "T_ex_th")
        else:
            sp = etree.SubElement(p, qname(ns, "text", "span"), {qname(ns, "text", "style-name"): "T_ex_th"})
            sp.text = htext

    for r_idx, row in enumerate(rows):
        tr = etree.SubElement(tbl, qname(ns, "table", "table-row"),
                              {qname(ns, "table", "style-name"): row_names[r_idx + 1]})
        default_cs = row_style_overrides.get(r_idx, "tc_ex_even" if r_idx % 2 == 0 else "tc_ex_odd")
        for c_idx, cell in enumerate(row):
            if isinstance(cell, tuple):
                txt, t_st, c_st = cell
                cs = c_st if c_st else default_cs
                b_st = t_st
            else:
                txt = cell
                t_st = "T_ex_tdb" if c_idx == 0 else "T_ex_td"
                cs = default_cs
                b_st = "T_ex_tdb"
            tc = etree.SubElement(tr, qname(ns, "table", "table-cell"), {qname(ns, "table", "style-name"): cs})
            p_st = "P_ex_tblc" if col_aligns[c_idx] == "center" else "P_ex_tbl"
            p = etree.SubElement(tc, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): p_st})
            if isinstance(txt, list):
                _append_rich_spans(p, ns, txt, t_st, b_st)
            else:
                sp = etree.SubElement(p, qname(ns, "text", "span"), {qname(ns, "text", "style-name"): t_st})
                sp.text = txt
    return fr


def make_part_divider(ns, page_name, part_idx, part_label, title, subtitle, outline_items,
                      pill_labels, dt_template=None, footer_text="",
                      master_page_name="Default", page_style="dp1",
                      layout_name=None, footer_name=None, pill_targets=None):
    attrs = {
        qname(ns, "draw", "name"): page_name,
        qname(ns, "draw", "style-name"): page_style,
        qname(ns, "draw", "master-page-name"): master_page_name,
    }
    if layout_name:
        attrs[qname(ns, "presentation", "presentation-page-layout-name")] = layout_name
    if footer_name:
        attrs[qname(ns, "presentation", "use-footer-name")] = footer_name
    pg = etree.Element(qname(ns, "draw", "page"), attrs)

    bar = etree.SubElement(
        pg,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): "Accent Bar",
            qname(ns, "draw", "style-name"): "gr_div_bar",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "x"): "0.900cm",
            qname(ns, "svg", "y"): "3.700cm",
            qname(ns, "svg", "width"): "0.320cm",
            qname(ns, "svg", "height"): "10.400cm",
        },
    )
    bar_tb = etree.SubElement(bar, qname(ns, "draw", "text-box"))
    etree.SubElement(bar_tb, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): "P_div_left"})

    add_box(pg, ns, 1.80, 3.75, 16.0, 0.90, [("txt", part_label)],
            style="gr_ex_txt", p_style="P_div_left", body_style="T_div_eyebrow",
            bold_style="T_div_eyebrow", name="Eyebrow")
    add_box(pg, ns, 1.80, 4.75, 30.80, 2.00, [("txt", title)],
            style="gr_ex_txt", p_style="P_div_left", body_style="T_div_title",
            bold_style="T_div_title", name="Part Title")
    add_box(pg, ns, 1.80, 6.95, 30.80, 1.10, [("txt", subtitle)],
            style="gr_ex_txt", p_style="P_div_left", body_style="T_div_sub",
            bold_style="T_div_sub", name="Part Subtitle")
    add_box(pg, ns, 1.80, 8.45, 30.80, 5.65, outline_items,
            style="gr_ex_card", p_style="P_ex_bul", body_style="T_ex_14",
            bold_style="T_ex_14b", hdr_style="T_ex_hdr16", name="Part Outline")

    n_pills = len(pill_labels)
    if pill_targets is not None and len(pill_targets) != n_pills:
        raise ValueError("pill_targets must have the same length as pill_labels.")
    pill_gap = 0.55 if n_pills <= 3 else 0.45
    pill_w = (W_FULL - (n_pills - 1) * pill_gap) / float(n_pills)
    for i, label in enumerate(pill_labels):
        active = (i == part_idx)
        target = pill_targets[i] if pill_targets else None
        if target:
            pill_items = [("txt", [(label, "plain_link", f"#{target.lstrip('#')}")])]
        else:
            pill_items = [("txt", label)]
        add_box(
            pg, ns,
            X_LEFT + i * (pill_w + pill_gap), 15.10, pill_w, 1.20,
            pill_items,
            style="gr_div_pill_on" if active else "gr_div_pill_off",
            p_style="P_div_ctr",
            body_style="T_div_pill_on" if active else "T_div_pill_off",
            bold_style="T_div_pill_on" if active else "T_div_pill_off",
            name=f"Pill_{i + 1}",
        )
    add_footer(pg, ns, footer_text, dt_template=dt_template)
    return pg


def add_back_pill(page, ns, target_page_name, label, x=25.20, y=17.72, w=4.40, h=0.72, name=None):
    """Add a compact footer button linking back to a main slide anchor.

    Use ASCII or Georgia-supported arrows (such as '<- Back to S8' or 'Back to S8');
    avoid U+21A9, which renders blank in Georgia.
    """
    anchor = f"#{target_page_name.lstrip('#')}"
    btn_name = name or f"BackPill_{page.attrib.get(qname(ns, 'draw', 'name'), 'slide')}"
    return add_box(
        page, ns, x, y, w, h,
        [("txt", [(label, "plain_link", anchor)])],
        style="gr_ex_back_pill",
        p_style="P_div_ctr",
        body_style="T_ex_back_pill",
        bold_style="T_ex_back_pill",
        name=btn_name,
    )


def audit_internal_links(pages, ns):
    """Check internal #anchor links for broken targets and stale single-slide numbers."""
    name_attr = qname(ns, "draw", "name")
    href_attr = qname(ns, "xlink", "href")
    page_index = {}
    for idx, pg in enumerate(pages, 1):
        pname = pg.attrib.get(name_attr, "")
        if pname:
            page_index[pname] = idx

    label_re = re.compile(r"(?i)\b(?:back to s|slide |backup slide |backup )(\d+)\b(?!\s*[-\u2013])")
    broken = []
    stale = []
    for idx, pg in enumerate(pages, 1):
        for a in pg.findall(".//text:a", ns):
            href = a.attrib.get(href_attr, "")
            if not href.startswith("#"):
                continue
            target = href[1:]
            label = "".join(a.itertext()).strip()
            if target not in page_index:
                broken.append((idx, target, label))
                continue
            actual_num = page_index[target]
            for m in label_re.finditer(label):
                cited_num = int(m.group(1))
                if cited_num != actual_num:
                    stale.append((idx, target, label, cited_num, actual_num))
    return {"broken": broken, "stale_slide_labels": stale}


def make_left_notes_right_plot(ns, pic_store, page_name, title, notes_items, img_path,
                               notes_w=10.6, body_style="T_ex_12", bold_style="T_ex_12b",
                               hdr_style="T_ex_hdr15", caption=None, card_style="gr_ex_card",
                               dt_template=None, footer_text="", **page_kwargs):
    pg = create_base_page(ns, page_name, title, **page_kwargs)
    add_box(pg, ns, X_LEFT, 2.80, notes_w, 14.35, notes_items,
            style=card_style, p_style="P_v4_bul", body_style=body_style,
            bold_style=bold_style, hdr_style=hdr_style)
    px = X_LEFT + notes_w + 0.35
    pw = X_RIGHT - px
    add_image_fit(pg, ns, pic_store, img_path, px, Y_TOP, pw, H_AREA, caption=caption, cap_h=0.50)
    add_footer(pg, ns, footer_text, dt_template=dt_template)
    return pg


def make_2x2_notes_slide(ns, pic_store, page_name, title, notes_items, grid_items, notes_w=9.1,
                         body_style="T_ex_12", bold_style="T_ex_12b", hdr_style="T_ex_hdr15",
                         dt_template=None, footer_text="", **page_kwargs):
    pg = create_base_page(ns, page_name, title, **page_kwargs)
    add_box(pg, ns, X_LEFT, 2.80, notes_w, 14.35, notes_items,
            style="gr_ex_card", p_style="P_v4_bul", body_style=body_style,
            bold_style=bold_style, hdr_style=hdr_style)
    px = X_LEFT + notes_w + 0.38
    pw = X_RIGHT - px
    col_gap = 0.28
    row_gap = 0.26
    cw = (pw - col_gap) / 2.0
    ch = (H_AREA - row_gap) / 2.0
    for idx, (path, cap) in enumerate(grid_items):
        r, c = divmod(idx, 2)
        add_image_fit(pg, ns, pic_store, path, px + c * (cw + col_gap),
                      Y_TOP + r * (ch + row_gap), cw, ch, caption=cap, cap_h=0.48)
    add_footer(pg, ns, footer_text, dt_template=dt_template)
    return pg


def replace_images_by_caption(page, ns, pic_store, mapping):
    """Replace draw:image xlink:href by matching the preceding caption frame text."""
    xl = qname(ns, "xlink", "href")
    frames = page.findall("draw:frame", ns)
    replaced = 0
    for i in range(1, len(frames)):
        im = frames[i].find("draw:image", ns)
        if im is None:
            continue
        cap_txt = "".join(frames[i - 1].itertext()).strip()
        for key, path in mapping.items():
            if key in cap_txt:
                href, _ = pic_store.register(path)
                im.attrib[xl] = href
                replaced += 1
                break
    return replaced


def set_speaker_notes(page, ns, lines, page_num=1, para_style="P_ex_bul", text_style="T_ex_14"):
    """Create or replace <presentation:notes> on a slide for Presenter Console."""
    notes_tag = qname(ns, "presentation", "notes")
    existing = page.find(notes_tag)
    if existing is not None:
        page.remove(existing)

    notes_el = etree.SubElement(page, notes_tag)
    fr = etree.SubElement(
        notes_el,
        qname(ns, "draw", "frame"),
        {
            qname(ns, "draw", "name"): "Speaker Notes",
            qname(ns, "draw", "text-style-name"): para_style,
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "width"): "15.239cm",
            qname(ns, "svg", "height"): "11.429cm",
            qname(ns, "svg", "x"): "1.905cm",
            qname(ns, "svg", "y"): "12.065cm",
            qname(ns, "presentation", "class"): "notes",
            qname(ns, "presentation", "user-transformed"): "true",
        },
    )
    tb = etree.SubElement(fr, qname(ns, "draw", "text-box"))
    for line in lines:
        p = etree.SubElement(tb, qname(ns, "text", "p"), {qname(ns, "text", "style-name"): para_style})
        if line:
            sp = etree.SubElement(p, qname(ns, "text", "span"), {qname(ns, "text", "style-name"): text_style})
            sp.text = line

    etree.SubElement(
        notes_el,
        qname(ns, "draw", "page-thumbnail"),
        {
            qname(ns, "draw", "name"): "Slide Thumbnail",
            qname(ns, "draw", "layer"): "layout",
            qname(ns, "svg", "width"): "16.932cm",
            qname(ns, "svg", "height"): "9.524cm",
            qname(ns, "svg", "x"): "1.058cm",
            qname(ns, "svg", "y"): "1.905cm",
            qname(ns, "draw", "page-number"): str(page_num),
            qname(ns, "presentation", "class"): "page",
        },
    )
    return notes_el


def sync_notes_page_numbers(pages, ns):
    """Update draw:page-number inside every <presentation:notes> thumbnail to match 1-based order."""
    pn_attr = qname(ns, "draw", "page-number")
    updated = 0
    for idx, page in enumerate(pages, 1):
        notes_el = page.find(qname(ns, "presentation", "notes"))
        if notes_el is None:
            continue
        thumb = notes_el.find(qname(ns, "draw", "page-thumbnail"))
        if thumb is not None:
            thumb.attrib[pn_attr] = str(idx)
            updated += 1
    return updated


def replace_in_spans(page, ns, old, new):
    """Replace substring inside individual text:span elements preserving formatting."""
    count = 0
    for sp in page.findall(".//text:span", ns):
        if sp.text and old in sp.text:
            sp.text = sp.text.replace(old, new)
            count += 1
    return count


def mask_png_top_band(png_bytes, y_max_px, out_path):
    """Paint the top white margin band [0..y_max_px] pure white without resizing."""
    import io
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    draw = ImageDraw.Draw(im)
    draw.rectangle([0, 0, im.size[0], y_max_px], fill=(255, 255, 255))
    im.save(out_path, format="PNG")
    return im.size


def find_referenced_pictures(content_root, styles_root=None):
    """Return all Pictures/... paths referenced by draw:image elements."""
    draw_ns = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
    xlink_ns = "http://www.w3.org/1999/xlink"
    href_attr = f"{{{xlink_ns}}}href"
    refs = set()
    for root in (content_root, styles_root):
        if root is None:
            continue
        for im in root.findall(f".//{{{draw_ns}}}image"):
            href = im.attrib.get(href_attr, "")
            if href.startswith("./"):
                href = href[2:]
            if href.startswith("Pictures/"):
                refs.add(href)
    return refs


def save_odp_atomic(out_path, orig_entries, content_root, manifest_root, pic_store,
                    math_store=None, prune_unused_pictures=False):
    """Write an .odp atomically with mimetype first (ZIP_STORED) and synced manifest."""
    entry_map = {info.filename: (info, data) for info, data in orig_entries}
    referenced = None
    if prune_unused_pictures:
        styles_root = etree.fromstring(entry_map["styles.xml"][1]) if "styles.xml" in entry_map else None
        referenced = find_referenced_pictures(content_root, styles_root)

    m_ns = manifest_root.nsmap
    m_path = f"{{{m_ns['manifest']}}}full-path"
    m_type = f"{{{m_ns['manifest']}}}media-type"
    if referenced is not None:
        for el in list(manifest_root):
            fp = el.attrib.get(m_path, "")
            if fp.startswith("Pictures/") and fp not in referenced:
                manifest_root.remove(el)

    existing_mp = {el.attrib.get(m_path, "") for el in manifest_root}
    for href in sorted(pic_store.by_href):
        if referenced is not None and href not in referenced:
            continue
        if href not in existing_mp:
            etree.SubElement(
                manifest_root,
                f"{{{m_ns['manifest']}}}file-entry",
                {m_path: href, m_type: pic_store.get_mime_type(href)},
            )
            existing_mp.add(href)

    math_zip_entries = {}
    if math_store is not None:
        for obj_name, payload in sorted(math_store.objects.items()):
            for full_path, media_type in [
                (f"{obj_name}/", "application/vnd.oasis.opendocument.formula"),
                (f"{obj_name}/content.xml", "text/xml"),
                (f"{obj_name}/settings.xml", "text/xml"),
            ]:
                if full_path not in existing_mp:
                    etree.SubElement(
                        manifest_root,
                        f"{{{m_ns['manifest']}}}file-entry",
                        {m_path: full_path, m_type: media_type},
                    )
                    existing_mp.add(full_path)
            math_zip_entries[f"{obj_name}/content.xml"] = payload["content"]
            math_zip_entries[f"{obj_name}/settings.xml"] = payload["settings"]

    new_content_bytes = etree.tostring(content_root, xml_declaration=True, encoding="UTF-8")
    new_manifest_bytes = etree.tostring(manifest_root, xml_declaration=True, encoding="UTF-8")

    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_odp_", suffix=".odp", dir=out_dir)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_path, "w") as zout:
            zout.writestr("mimetype", entry_map["mimetype"][1], compress_type=zipfile.ZIP_STORED)
            for info, data in orig_entries:
                fn = info.filename
                if fn == "mimetype":
                    continue
                if referenced is not None and fn.startswith("Pictures/") and fn not in referenced:
                    continue
                if fn == "content.xml":
                    zout.writestr("content.xml", new_content_bytes, compress_type=zipfile.ZIP_DEFLATED)
                elif fn == "META-INF/manifest.xml":
                    zout.writestr("META-INF/manifest.xml", new_manifest_bytes, compress_type=zipfile.ZIP_DEFLATED)
                elif fn in math_zip_entries:
                    zout.writestr(fn, math_zip_entries[fn], compress_type=zipfile.ZIP_DEFLATED)
                else:
                    zout.writestr(fn, data, compress_type=zipfile.ZIP_DEFLATED)
            for href in sorted(pic_store.by_href):
                if referenced is not None and href not in referenced:
                    continue
                if href not in entry_map:
                    zout.writestr(href, pic_store.by_href[href], compress_type=zipfile.ZIP_DEFLATED)
            for fn, data in sorted(math_zip_entries.items()):
                if fn not in entry_map:
                    zout.writestr(fn, data, compress_type=zipfile.ZIP_DEFLATED)
        os.chmod(tmp_path, 0o644)
        shutil.move(tmp_path, out_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
