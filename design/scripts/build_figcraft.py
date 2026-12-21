#!/usr/bin/env python3
"""Bootstrap design/portfolio.figcraft from the Astro site.

Builds a reusable design system (variables, text styles, icon and UI
components) and composes the site's pages out of instances of it:

  Foundations  colour, spacing and radius tokens, type specimens
  Components   icons, tech pills, cards, callouts, layout pieces
  Home         /            (desktop, 1440)
  Projects     /projects    (desktop, 1440)
  Disbar       /project/disbar, first sections (desktop, 1440)

Sizes are the site's own at desktop width, where 1rem = 28px
(src/assets/scss/_base.scss). Token names follow src/assets/scss/variables.scss.

This is a one-time generator: once the file exists, edit it in FigCraft.
Re-running refuses to overwrite unless --force is given.

    python3 design/scripts/build_figcraft.py [--force] [--out PATH]
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.dirname(HERE)
REPO = os.path.dirname(DESIGN)
ICONS = os.path.join(REPO, "src", "assets", "icons")
PUBLIC = os.path.join(REPO, "public")
IMAGES = os.path.join(REPO, "src", "assets", "images", "projects")
LUCIDE = os.path.join(REPO, "node_modules", "@iconify-json", "lucide", "icons.json")
CLI = "/Applications/FigCraft.app/Contents/MacOS/figcraft-cli"
FONT = "Graphik"

# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------
PRIMITIVES = {
    "white": "#FFFFFF",
    "grey/25": "#FCFCFC",
    "grey/50": "#FAFAFA",
    "grey/75": "#F5F5F5",
    "grey/100": "#EDEDED",
    "grey/125": "#EBEBEB",
    "grey/150": "#E8E8E8",
    "grey/200": "#D3D3D3",
    "grey/400": "#8F8F8F",
    "grey/500": "#707070",
    "grey/700": "#4A4A4A",
    "grey/800": "#333333",
    "grey/900": "#2E2E2E",
    "blue/50": "#EEF2FF",
    "blue/200": "#AEBDEB",
    "blue/500": "#5282FD",
    "blue/700": "#2F5FE0",
    "green/50": "#E6F5EB",
    "green/500": "#55B875",
    "amber/50": "#FEF3C7",
    "amber/700": "#A16207",
    "red/50": "#FEE4E2",
    "red/700": "#C2410C",
}

# semantic name -> primitive
COLOR = {
    "text/primary": "grey/900",
    "text/strong": "grey/800",
    "text/secondary": "grey/700",
    "text/muted": "grey/500",
    "text/link": "blue/500",
    "icon/muted": "grey/400",
    "surface/page": "white",
    "surface/card": "white",
    "surface/card-hover": "grey/25",
    "surface/subtle": "grey/50",
    "surface/pill": "grey/75",
    "surface/medium": "grey/100",
    "border/default": "grey/125",
    "border/card": "grey/150",
    "border/hover": "grey/200",
    "status/live": "green/500",
    "status/live-ring": "green/50",
    "accent/underline": "blue/200",
    "callout/info-bg": "blue/50",
    "callout/info-ink": "blue/700",
    "callout/idea-bg": "amber/50",
    "callout/idea-ink": "amber/700",
    "callout/caution-bg": "red/50",
    "callout/caution-ink": "red/700",
}

SPACING = {"xs": 14, "sm": 28, "md": 56, "lg": 112, "xl": 224, "section": 140}
RADIUS = {"sm": 14, "md": 16, "card": 28, "button": 17, "pill": 999}

# name, size, weight, line height (px or None), letter spacing (%), description
TYPE = [
    ("Display/Project Title", 56, 400, 62, -1, "Project page h1"),
    ("Heading/Section", 32, 500, 40, 0, ".section-title (lowercase)"),
    ("Heading/Thought", 35, 300, 38, -3.5, "Now: on my mind quote"),
    ("Heading/Card", 21, 500, 26, 0, "Project card title, role name"),
    ("Heading/Subsection", 21, 500, 26, 0, ".section-subtitle"),
    ("Body/Large", 20, 300, 28, 0, ".body: intro, write-up paragraphs"),
    ("Body/Default", 16, 300, 24, 0, "Roles, secondary paragraphs"),
    ("Body/Card", 15, 300, 23, 0, "Card and callout body"),
    ("Label/Default", 14, 400, 18, 0, "Link button, meta"),
    ("Label/Strong", 15, 500, 20, 0, "Card labels, card titles"),
    ("Caption/Default", 14, 400, 18, 0, "Project card subtitle"),
    ("Caption/Small", 12, 400, 16, 0, "Dates, live label, track artist"),
    ("Label/Pill", 12.6, 500, 16, 0, "Tech pill label"),
    ("Label/Pill Small", 9.5, 500, 12, 0, "Tech pill label, small"),
    ("Stat/Value", 30, 300, 30, -1, "Stat card value"),
    ("Footer", 17, 500, 17, 0, "Footer credit"),
]

# ---------------------------------------------------------------------------
# Content (mirrors src/content)
# ---------------------------------------------------------------------------
def load_tech():
    t = open(os.path.join(REPO, "src", "content", "categories", "tech.md")).read()
    out = {}
    for m in re.finditer(r"\{([^}]*)\}", t):
        b = m.group(1)
        g = lambda k: (re.search(k + r':\s*"?([^",\n]+)"?', b) or [None, None])[1]
        out[g("slug")] = {"name": g("name"), "icon": g("icon"), "colour": (g("colour") or "#F5F5F5").upper()}
    return out


def load_projects():
    out = []
    folder = os.path.join(REPO, "src", "content", "projects")
    for f in sorted(os.listdir(folder)):
        fm = open(os.path.join(folder, f)).read().split("---")[1]
        title = re.search(r"^title:\s*\"?(.+?)\"?\s*$", fm, re.M).group(1)
        sub = re.search(r"^subtitle:\s*\"?(.+?)\"?\s*$", fm, re.M).group(1)
        tags = re.search(r"^tags:\n((?:  - .+\n)+)", fm, re.M)
        tags = [t.strip()[2:] for t in tags.group(1).splitlines()] if tags else []
        out.append({"slug": f[:-4], "title": title, "subtitle": sub, "tags": tags})
    return out


TECH = load_tech()
PROJECTS = {p["slug"]: p for p in load_projects()}
HOME_PROJECTS = ["pt-med", "ed-wait-times", "cymhsu", "dtes", "roar", "acid-art"]
SKILLS = [s for s in TECH if s not in ("keystone", "swift")]

LUCIDE_ICONS = ["calendar", "flask-conical", "star", "download", "message-circle", "github", "bug",
                "newspaper", "globe", "arrow-up-right", "lightbulb", "info", "triangle-alert", "mail",
                "linkedin"]


def lucide_svg(name, colour="#8F8F8F"):
    data = json.load(open(LUCIDE))
    body = data["icons"][name]["body"].replace("currentColor", colour)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="' + colour +
            '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + body + "</svg>")


def R(name, field=None):
    return {"$ref": name, "field": field} if field else {"$ref": name}


class Builder:
    def __init__(self):
        self.cmds = []
        self.n = 0
        self.icons = {}   # icon name -> ref of its component
        self.ratio = {}   # icon name -> height / width
        self.comp = {}    # component name -> ref

    def _id(self, prefix):
        self.n += 1
        return f"{prefix}{self.n}"

    def cmd(self, command, params, as_=None):
        c = {"command": command, "params": params}
        if as_:
            c["as"] = as_
        self.cmds.append(c)
        return as_

    # ---- primitives -------------------------------------------------------
    def set(self, ref, **props):
        self.cmd("node.set", {"ids": [R(ref)], **props})

    def frame(self, parent, name, direction="vertical", gap=0, padding=0, w=None, h=None,
              sizingH="hug", sizingV="hug", crossAlign="min", fill=None, stroke=None, radius=None,
              x=None, y=None, gap_var=None, **props):
        ref = self._id("f")
        p = {"layout": direction, "gap": gap, "padding": padding, "crossAlign": crossAlign,
             "fill": "none", **props}
        if radius is not None:
            p["cornerRadius"] = RADIUS[radius] if isinstance(radius, str) else radius
        params = {"type": "frame", "name": name, "props": p, "select": False}
        if w is not None:
            params["width"] = w
        if h is not None:
            params["height"] = h
        if x is not None:
            params["x"], params["y"] = x, y
        if parent:
            params["parent"] = R(parent)
        self.cmd("node.create", params, ref)
        self.set(ref, sizingH=sizingH, sizingV=sizingV)
        if fill:
            self.set(ref, fill={"$var": fill})
        if stroke:
            self.set(ref, strokes=[{"type": "solid", "color": "#000000"}], strokeWeight=1, strokeAlign="inside")
            self.cmd("variable.bind", {"ids": [R(ref)], "field": "stroke", "variable": stroke})
        if isinstance(radius, str):
            self.cmd("variable.bind", {"ids": [R(ref)], "field": "cornerRadius", "variable": f"radius/{radius}"})
        if gap_var:
            self.cmd("variable.bind", {"ids": [R(ref)], "field": "gap", "variable": f"space/{gap_var}"})
        return ref

    def spacer(self, parent):
        ref = self._id("sp")
        self.cmd("node.create", {"type": "frame", "name": "Spacer", "parent": R(parent), "width": 1, "height": 1,
                                 "props": {"fill": "none"}, "select": False}, ref)
        self.set(ref, sizingH="fill")
        return ref

    def text(self, parent, s, style="Body/Default", color="text/primary", wrap=False, name=None, **extra):
        ref = self._id("t")
        params = {"type": "text", "text": s, "name": name or s[:40], "select": False,
                  "props": {"fontFamily": FONT}}
        if parent:
            params["parent"] = R(parent)
        self.cmd("node.create", params, ref)
        self.cmd("style.apply", {"ids": [R(ref)], "style": style})
        if wrap:
            extra.update(sizingH="fill", textAutoResize="height")
        if extra:
            self.set(ref, **extra)
        self.set(ref, fill={"$var": color})
        return ref

    def rect(self, parent, name, w, h, fill, radius=0):
        ref = self._id("r")
        self.cmd("node.create", {"type": "rectangle", "parent": R(parent), "name": name, "width": w, "height": h,
                                 "props": {"cornerRadius": radius}, "select": False}, ref)
        self.set(ref, fill={"$var": fill})
        return ref

    def icon(self, parent, name, size=None):
        ref = self._id("i")
        self.cmd("instance.create", {"component": R(self.icons[name]), "parent": R(parent)}, ref)
        if size:  # size is the width; height keeps the icon's proportions
            self.set(ref, width=size, height=round(size * self.ratio.get(name, 1), 2))
        return ref

    def inst(self, comp, parent, props=None, name=None, **set_):
        ref = self._id("in")
        self.cmd("instance.create", {"component": R(self.comp[comp]), "parent": R(parent)}, ref)
        if props:
            self.cmd("instance.setProperties", {"ids": [R(ref)], "properties": props})
        if name:
            self.set(ref, name=name)
        if set_:
            self.set(ref, **set_)
        return ref

    def make_component(self, host, name, description, props=()):
        """props: [(name, type, layer ref)]"""
        self.cmd("component.create", {"ids": [R(host)]})
        self.set(host, name=name, description=description)
        for pname, ptype, layer in props:
            self.cmd("component.addProperty", {"id": R(host), "name": pname, "type": ptype, "layer": R(layer)})
        return host

    def variant_set(self, name, description, variants, x, y):
        """variants: [(variant name, fn(x, y) -> component ref)]"""
        refs = [fn(x, y + i * 10) for i, (_, fn) in enumerate(variants)]
        for (vname, _), ref in zip(variants, refs):
            self.set(ref, name=vname)
        s = self._id("set")
        self.cmd("component.combineVariants", {"ids": [R(r) for r in refs]}, s)
        self.set(s, name=name, description=description, layout="vertical", gap=16, padding=16,
                 sizingH="hug", sizingV="hug", x=x, y=y)
        self.comp[name] = s
        return s


# ---------------------------------------------------------------------------
# Foundations: variables, styles and their documentation
# ---------------------------------------------------------------------------
def tokens(b):
    b.cmd("variable.createCollection", {"name": "Primitives"})
    for k, v in PRIMITIVES.items():
        b.cmd("variable.create", {"collection": "Primitives", "name": k, "type": "color", "value": v})
    b.cmd("variable.createCollection", {"name": "Color"})
    for k, v in COLOR.items():
        b.cmd("variable.create", {"collection": "Color", "name": k, "type": "color", "value": {"alias": v},
                                  "description": f"→ {v}"})
    b.cmd("variable.createCollection", {"name": "Tech"})
    for slug, t in TECH.items():
        b.cmd("variable.create", {"collection": "Tech", "name": f"tech/{slug}", "type": "color", "value": t["colour"],
                                  "description": f"{t['name']} pill background (tech.md colour)"})
    b.cmd("variable.createCollection", {"name": "Spacing"})
    for k, v in SPACING.items():
        b.cmd("variable.create", {"collection": "Spacing", "name": f"space/{k}", "type": "number", "value": v,
                                  "description": f"$spacing-{k}" if k != "section" else ".section margin-bottom"})
    b.cmd("variable.createCollection", {"name": "Radius"})
    for k, v in RADIUS.items():
        b.cmd("variable.create", {"collection": "Radius", "name": f"radius/{k}", "type": "number", "value": v})
    # Text styles, each made from a scratch layer that is then removed.
    for name, size, weight, lh, ls, desc in TYPE:
        t = b._id("spec")
        b.cmd("node.create", {"type": "text", "name": "scratch", "select": False, "text": "Aa",
                              "props": {"fontFamily": FONT, "fontSize": size, "fontWeight": weight,
                                        "lineHeight": lh, "letterSpacing": f"{ls}%"}}, t)
        b.cmd("style.create", {"type": "text", "name": name, "from": R(t), "description": desc})
        b.cmd("edit.delete", {"ids": [R(t)]})


def foundations_page(b):
    b.cmd("page.rename", {"name": "Foundations"})
    root = b.frame(None, "Foundations", gap=64, padding=64, x=0, y=0, w=1440, sizingH="fixed", fill="surface/page")
    # Type specimens document the styles made in tokens().
    b.text(root, "foundations", "Heading/Section")
    tsec = b.frame(root, "Type", gap=20, sizingH="fill")
    b.text(tsec, "type · Graphik", "Heading/Subsection", "text/muted")
    for name, size, weight, lh, ls, desc in TYPE:
        row = b.frame(tsec, name, "horizontal", gap=32, sizingH="fill", crossAlign="center")
        meta = b.frame(row, "Meta", gap=2, w=260, sizingH="fixed")
        b.text(row, "The quick brown fox jumps over", name, name="Specimen")
        b.text(meta, name, "Label/Strong")
        b.text(meta, f"{size}/{lh} · {weight} · {desc}", "Caption/Small", "text/muted")

    def swatches(title, names, collection_prefix=""):
        sec = b.frame(root, title, gap=16, sizingH="fill")
        b.text(sec, title, "Heading/Subsection", "text/muted")
        grid = b.frame(sec, "Swatches", "horizontal", gap=16, sizingH="fill", wrap=True, crossGap=20)
        for n, sub in names:
            sw = b.frame(grid, n, gap=8, w=150, sizingH="fixed")
            chip = b.frame(sw, "Chip", h=64, sizingH="fill", sizingV="fixed", radius="sm", stroke="border/default")
            b.set(chip, fill={"$var": collection_prefix + n})
            b.text(sw, n, "Label/Strong")
            b.text(sw, sub, "Caption/Small", "text/muted")

    swatches("color · semantic", [(k, f"{v} {PRIMITIVES[v]}") for k, v in COLOR.items()])
    swatches("color · primitives", [(k, v) for k, v in PRIMITIVES.items()])
    swatches("color · tech pills", [(f"tech/{k}", f"{t['name']} {t['colour']}") for k, t in TECH.items()])

    sp = b.frame(root, "Spacing", gap=12, sizingH="fill")
    b.text(sp, "spacing · 1rem = 28px", "Heading/Subsection", "text/muted")
    for k, v in SPACING.items():
        row = b.frame(sp, f"space/{k}", "horizontal", gap=24, crossAlign="center")
        lab = b.frame(row, "Label", w=200, sizingH="fixed")
        b.text(lab, f"space/{k} · {v}px", "Label/Default")
        bar = b.frame(row, "Bar", w=v, h=16, sizingH="fixed", sizingV="fixed", fill="text/link", radius=4)
        b.cmd("variable.bind", {"ids": [R(bar)], "field": "width", "variable": f"space/{k}"})

    rd = b.frame(root, "Radius", gap=12, sizingH="fill")
    b.text(rd, "radius", "Heading/Subsection", "text/muted")
    row = b.frame(rd, "Radii", "horizontal", gap=24)
    for k, v in RADIUS.items():
        col = b.frame(row, k, gap=8, crossAlign="center")
        b.frame(col, "Sample", w=96, h=64, sizingH="fixed", sizingV="fixed", fill="surface/subtle",
                stroke="border/card", radius=k)
        b.text(col, f"radius/{k} · {v if v < 999 else 'full'}", "Caption/Small", "text/muted")


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------
def icon_components(b, x, y):
    board = b.frame(None, "Icons", "horizontal", gap=24, padding=24, x=x, y=y, w=1100, sizingH="fixed",
                    wrap=True, crossGap=24, fill="surface/page")
    sources = []
    for slug, t in TECH.items():
        sources.append((f"Tech/{t['icon']}", open(os.path.join(ICONS, t["icon"] + ".svg")).read(), 16))
    for n in ("github", "linkedin", "mail", "globe", "lt", "q5"):
        p = os.path.join(ICONS, n + ".svg")
        sources.append((f"Brand/{n}", open(p).read(), 24))
    sources.append(("Brand/logo-sideways", open(os.path.join(PUBLIC, "logo-sideways.svg")).read(), 56))
    sources.append(("Brand/logo-umbrella", open(os.path.join(PUBLIC, "logo-umbrella.svg")).read(), 50))
    for n in LUCIDE_ICONS:
        sources.append((f"Lucide/{n}", lucide_svg(n), 24))
    for name, svg, size in sources:
        ref = b._id("ico")
        b.cmd("vector.generate", {"prompt": name, "svg": svg, "size": size, "parent": R(board)}, ref)
        b.cmd("component.create", {"ids": [R(ref)]})
        b.set(ref, name=name)
        b.icons[name] = ref
        vb = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', svg)
        b.ratio[name] = float(vb.group(2)) / float(vb.group(1)) if vb else 1
    return board


def tech_icon(slug):
    return f"Tech/{TECH[slug]['icon']}"


def build_components(b):
    b.cmd("page.add", {"name": "Components"}, "componentsPage")
    b.cmd("page.select", {"id": R("componentsPage")})
    icon_components(b, 0, 0)
    X = 0
    Y = 200

    # ---- Tech Pill (IconPill.vue) ----------------------------------------
    def pill(size):
        def fn(x, y):
            small = size == "Small"
            d = 16 if small else 21
            host = b.frame(None, "Tech Pill", "horizontal", gap=0, padding=[0, 10 if small else 14, 0, 0],
                           crossAlign="center", radius="pill", fill="surface/pill", x=x, y=y)
            ring = b.frame(host, "Icon", "horizontal", w=d, h=d, sizingH="fixed", sizingV="fixed",
                           crossAlign="center", mainAlign="center", radius=999,
                           fills=[{"type": "solid", "color": "#FFFFFF", "opacity": 0.3}],
                           strokes=[{"type": "solid", "color": "#FFFFFF", "opacity": 0.4}], strokeWeight=1,
                           strokeAlign="inside")
            ico = b.icon(ring, tech_icon("vue"), 10 if small else 14)
            lab = b.text(host, "Vue", "Label/Pill Small" if small else "Label/Pill", "text/primary", name="Label",
                         opacity=0.8)
            # icon circle has a 0.25em margin all round
            b.set(host, padding=[5 if small else 7, 10 if small else 14, 5 if small else 7, 5 if small else 7],
                  gap=5 if small else 7)
            return b.make_component(host, "Tech Pill", "", [("Label", "text", lab), ("Icon", "instanceSwap", ico)])
        return fn

    b.variant_set("Tech Pill", "src/components/global/IconPill.vue. Swap Icon, set Label, and bind the fill to "
                  "a Tech/tech/* variable.", [("Size=Default", pill("Default")), ("Size=Small", pill("Small"))], X, Y)

    # ---- Link Button (LinkButton.astro) ----------------------------------
    host = b.frame(None, "Link Button", "horizontal", gap=11, padding=[11, 14, 11, 14], crossAlign="center",
                   radius="button", fill="surface/subtle", stroke="border/default", x=X + 300, y=Y)
    ico = b.icon(host, "Brand/github", 22)
    lab = b.text(host, "github", "Label/Default", name="Label")
    b.make_component(host, "Link Button", "src/components/global/LinkButton.astro",
                     [("Label", "text", lab), ("Icon", "instanceSwap", ico)])
    b.comp["Link Button"] = host

    # ---- Section Title -----------------------------------------------------
    host = b.frame(None, "Section Title", "horizontal", gap_var="sm", w=708, sizingH="fixed", crossAlign="max",
                   x=X + 520, y=Y)
    t = b.text(host, "my focus", "Heading/Section", name="Title")
    b.spacer(host)
    live = b.frame(host, "Live Label", "horizontal", gap=8, crossAlign="center", padding=[0, 0, 6, 0])
    dot = b.frame(live, "Dot", w=13, h=13, sizingH="fixed", sizingV="fixed", radius=999, fill="status/live")
    b.set(dot, effects=[{"type": "dropShadow", "color": "#E6F5EB", "offset": [0, 0], "radius": 0, "spread": 4,
                         "visible": True, "blend": "normal"}])
    lt = b.text(live, "Updated today", "Caption/Small", "text/muted", name="Live Text")
    b.make_component(host, "Section Title", ".section-title, with the Now section's live label",
                     [("Title", "text", t), ("Live", "boolean", live), ("Live Text", "text", lt)])
    b.comp["Section Title"] = host

    # ---- Project Card (ProjectCard.astro + BaseCard.astro) ----------------
    def project_card(state):
        def fn(x, y):
            hover = state == "Hover"
            host = b.frame(None, "Project Card", gap=14, padding=[35, 35, 28, 35], w=330, sizingH="fixed",
                           radius="card", fill="surface/card-hover" if hover else "surface/card",
                           stroke="border/hover" if hover else "border/default", x=x, y=y)
            t = b.text(host, "PT Med", "Heading/Card", wrap=True, name="Title")
            s = b.text(host, "How I built a fast, offline-capable medication reference for physiotherapists",
                       "Caption/Default", "text/muted", wrap=True, name="Subtitle")
            tags = b.frame(host, "Tags", "horizontal", gap=7, sizingH="fill", wrap=True, crossGap=7)
            b.inst("Tech Pill", tags, {"Size": "Small"})
            b.make_component(host, "Project Card", "", [("Title", "text", t), ("Subtitle", "text", s)])
            b.cmd("component.makeSlot", {"id": R(tags), "name": "Tags"})
            b.set(tags, sizingV="hug")
            return host
        return fn

    b.variant_set("Project Card", "src/components/project/ProjectCard.astro on BaseCard. Put Tech Pill "
                  "(Size=Small) instances in Tags.", [("State=Default", project_card("Default")),
                                                      ("State=Hover", project_card("Hover"))], X, Y + 160)

    # ---- Role (Employment.astro) -----------------------------------------
    host = b.frame(None, "Role", gap=28, w=326, sizingH="fixed", x=X + 420, y=Y + 160)
    head = b.frame(host, "Head", "horizontal", gap=10, crossAlign="center")
    logo = b.icon(head, "Brand/lt", 36)
    titles = b.frame(head, "Titles", gap=4)
    n = b.text(titles, "VCH", "Heading/Card", name="Name")
    r = b.text(titles, "Programmer + Analyst", "Body/Default", "text/muted", name="Position", fontWeight=400)
    body = b.text(host, "I currently work on Vancouver Coastal Health's Learning Technologies team.", "Body/Default",
                  wrap=True, name="Body")
    b.make_component(host, "Role", "src/components/home/Employment.astro position",
                     [("Name", "text", n), ("Position", "text", r), ("Body", "text", body),
                      ("Logo", "instanceSwap", logo)])
    b.comp["Role"] = host

    # ---- Stat Card / Info Card (project/Card.astro) -----------------------
    host = b.frame(None, "Stat Card", gap=10, padding=[20, 22, 22, 22], w=346, sizingH="fixed", radius=14,
                   stroke="border/card", fill="surface/card", x=X + 820, y=Y + 160)
    row = b.frame(host, "Stat", "horizontal", gap=8, crossAlign="center")
    v = b.text(row, "~1 week", "Stat/Value", name="Value")
    ico = b.icon(row, "Lucide/calendar", 18)
    body = b.text(host, "From the first prompt to v1.6.0", "Body/Card", "text/secondary", wrap=True, name="Body")
    b.make_component(host, "Stat Card", "src/components/project/Card.astro with value",
                     [("Value", "text", v), ("Body", "text", body), ("Icon", "instanceSwap", ico)])
    b.comp["Stat Card"] = host

    host = b.frame(None, "Info Card", gap=10, padding=[20, 22, 22, 22], w=346, sizingH="fixed", radius=14,
                   stroke="border/card", fill="surface/card", x=X + 1200, y=Y + 160)
    row = b.frame(host, "Title Row", "horizontal", gap=8, crossAlign="center")
    ico = b.icon(row, "Lucide/message-circle", 18)
    t = b.text(row, "Reddit", "Label/Strong", name="Title")
    body = b.text(host, "Body copy for the card.", "Body/Card", "text/secondary", wrap=True, name="Body")
    b.make_component(host, "Info Card", "src/components/project/Card.astro with title",
                     [("Title", "text", t), ("Body", "text", body), ("Icon", "instanceSwap", ico)])
    b.comp["Info Card"] = host

    # ---- Callout (project/Callout.astro) -----------------------------------
    tones = {"Info": ("info", "Lucide/info"), "Idea": ("idea", "Lucide/lightbulb"),
             "Caution": ("caution", "Lucide/triangle-alert")}

    def callout(tone):
        def fn(x, y):
            key, ic = tones[tone]
            host = b.frame(None, "Callout", "horizontal", gap=16, padding=[20, 24, 20, 20], w=620, sizingH="fixed",
                           radius="md", stroke="border/card", fill="surface/card", x=x, y=y)
            badge = b.frame(host, "Badge", "horizontal", w=40, h=40, sizingH="fixed", sizingV="fixed",
                            crossAlign="center", mainAlign="center", radius=999, fill=f"callout/{key}-bg")
            i = b.icon(badge, ic, 20)
            col = b.frame(host, "Text", gap=4, sizingH="fill")
            t = b.text(col, "If we can't remove it, cover it", "Label/Strong", wrap=True, name="Title")
            body = b.text(col, "Callout body copy.", "Body/Card", "text/secondary", wrap=True, name="Body")
            return b.make_component(host, "Callout", "", [("Title", "text", t), ("Body", "text", body)])
        return fn

    b.variant_set("Callout", "src/components/project/Callout.astro. The badge tint follows Tone; recolour the "
                  "icon with callout/*-ink.", [(f"Tone={k}", callout(k)) for k in tones], X, Y + 700)

    # ---- Now: Track Row, cards, thought ----------------------------------
    host = b.frame(None, "Track Row", "horizontal", gap=15, padding=[11, 0, 11, 0], w=420, sizingH="fixed",
                   crossAlign="center", x=X + 700, y=Y + 700)
    b.rect(host, "Album Art", 34, 34, "surface/medium", 4)
    col = b.frame(host, "Titles", gap=2, sizingH="fill")
    t = b.text(col, "Sunglasses", "Label/Strong", name="Track")
    a = b.text(col, "Tinashe", "Caption/Small", "text/muted", name="Artist")
    b.icon(host, "Lucide/arrow-up-right", 14)
    b.make_component(host, "Track Row", "src/components/home/Now.astro track (album art is live from Spotify)",
                     [("Track", "text", t), ("Artist", "text", a)])
    b.comp["Track Row"] = host

    host = b.frame(None, "Now Card", gap=0, padding=[28, 28, 28, 28], w=330, sizingH="fixed", radius="card",
                   stroke="border/default", fill="surface/card", x=X + 1160, y=Y + 700)
    t = b.text(host, "latest commit", "Label/Strong", name="Label")
    slot = b.frame(host, "Content", gap=0, sizingH="fill", padding=[34, 0, 0, 0])
    b.text(slot, "Card content", "Caption/Small", "text/muted")
    b.make_component(host, "Now Card", "src/components/home/Now.astro card: a label over any content",
                     [("Label", "text", t)])
    b.cmd("component.makeSlot", {"id": R(slot), "name": "Content"})
    b.comp["Now Card"] = host

    # ---- Layout: Site Header, Footer -------------------------------------
    host = b.frame(None, "Site Header", "horizontal", gap=56, crossAlign="center", x=X, y=Y + 1100)
    gutter = b.frame(host, "Logo", "horizontal", w=84, sizingH="fixed", crossAlign="center")
    b.icon(gutter, "Brand/logo-sideways", 70)
    t = b.text(host, "josh stuible", "Heading/Section", name="Title")
    b.make_component(host, "Site Header", "Layout.astro header with the Sidebar logo", [("Title", "text", t)])
    b.comp["Site Header"] = host

    host = b.frame(None, "Footer", "horizontal", gap=10, crossAlign="center", x=X + 600, y=Y + 1100)
    b.text(host, "design + implementation by", "Footer")
    b.icon(host, "Brand/logo-sideways", 43)
    b.text(host, "in", "Footer")
    b.icon(host, "Brand/logo-umbrella", 50)
    b.make_component(host, "Footer", "Layout.astro footer")
    b.comp["Footer"] = host



# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_frame(b, name, top_padding=56):
    """A 1440 page laid out as Layout.astro at xl: a 1100 container (56 padding), the 84px logo gutter,
    a 56 gap and the 708px centre column. Returns (column, main); the footer goes in the column."""
    page = b.frame(None, name, gap=0, w=1440, sizingH="fixed", fill="surface/page", padding=[196, 0, 112, 226],
                   x=0, y=0)
    b.inst("Site Header", page)
    col = b.frame(page, "Column", gap=0, padding=[0, 0, 0, 140])
    main = b.frame(col, "Main", gap=0, w=708, sizingH="fixed", padding=[top_padding, 0, 56, 0])
    return col, main


def section(b, parent, name, gap=0):
    s = b.frame(parent, name, gap=gap, sizingH="fill", padding=[0, 0, SPACING["section"], 0])
    b.cmd("variable.bind", {"ids": [R(s)], "field": "paddingBottom", "variable": "space/section"})
    return s


def pill(b, parent, slug, small=False):
    p = b.inst("Tech Pill", parent, {"Size": "Small" if small else "Default", "Label": TECH[slug]["name"],
                                     "Icon": R(b.icons[tech_icon(slug)])}, name=f"Tech Pill: {TECH[slug]['name']}")
    b.set(p, fill={"$var": f"tech/{slug}"})
    return p


def project_card(b, parent, slug):
    p = PROJECTS[slug]
    card = b.inst("Project Card", parent, {"Title": p["title"], "Subtitle": p["subtitle"]},
                  name=f"Project Card: {p['title']}")
    b.set(card, sizingH="fill", sizingV="hug")
    first = True
    for t in p["tags"]:
        if t in TECH:
            ref = b._id("pt")
            b.cmd("instance.slotInsert", {"id": R(card), "slot": "Tags", "component": R(b.comp["Tech Pill"]),
                                          "replace": first}, ref)
            first = False
            b.cmd("instance.setProperties", {"ids": [R(ref)], "properties": {
                "Size": "Small", "Label": TECH[t]["name"], "Icon": R(b.icons[tech_icon(t)])}})
            b.set(ref, fill={"$var": f"tech/{t}"})
    return card


def grid(b, parent, name, items, fn, cols=2, gap=42):
    g = b.frame(parent, name, gap=gap, sizingH="fill")
    for i in range(0, len(items), cols):
        row = b.frame(g, "Row", "horizontal", gap=gap, sizingH="fill", crossAlign="min")
        for it in items[i:i + cols]:
            fn(row, it)
    return g


def home_page(b):
    b.cmd("page.add", {"name": "Home"}, "homePage")
    b.cmd("page.select", {"id": R("homePage")})
    page, main = page_frame(b, "Home — Desktop")

    intro = section(b, main, "Intro", gap=0)
    b.text(intro, "I am a Vancouver-based full stack developer who brings intuitive interfaces to life on the web. "
           "I add humanity to digital experiences using technical expertise that spans beyond the full stack.",
           "Body/Large", wrap=True, name="Bio", paragraphSpacing=0)
    b.frame(intro, "gap", h=56, sizingH="fill", sizingV="fixed")
    links = b.frame(intro, "Contact Links", "horizontal", gap_var="sm")
    for label, icon in (("github", "Brand/github"), ("linkedin", "Brand/linkedin"), ("josh@stuible.com", "Brand/mail")):
        b.inst("Link Button", links, {"Label": label, "Icon": R(b.icons[icon])})

    now = section(b, main, "Right Now", gap=56)
    b.inst("Section Title", now, {"Title": "right now", "Live": True}, sizingH="fill")
    th = b.frame(now, "Thought", gap=8, sizingH="fill")
    b.text(th, "on my mind", "Label/Strong")
    b.text(th, "“You're agentic, but do you have agency?”", "Heading/Thought", w=420, sizingH="fixed",
           textAutoResize="height")
    b.text(th, "September 25, 2026", "Caption/Small", "text/muted")
    cards = b.frame(now, "Cards", "horizontal", gap_var="sm", sizingH="fill", crossAlign="min")
    commit = b.frame(cards, "Now Card: latest commit", gap=0, padding=28, sizingH="fill", radius="card",
                     stroke="border/default", fill="surface/card")
    b.text(commit, "latest commit", "Label/Strong")
    body = b.frame(commit, "Commit", gap=11, sizingH="fill", padding=[34, 0, 0, 0])
    hsh = b.frame(body, "Hash", "horizontal", padding=[3, 6, 3, 6], radius=4, fill="surface/medium")
    b.text(hsh, "bb63385", "Caption/Small", "text/muted")
    b.text(body, "README: add plain overview to How Disbar Works, move details into a disclosure", "Heading/Card",
           wrap=True, fontSize=19)
    b.text(body, "stuible/disbar · today", "Caption/Small", "text/muted")
    rep = b.frame(cards, "Now Card: on repeat", gap=0, padding=28, sizingH="fill", radius="card",
                  stroke="border/default", fill="surface/card")
    b.text(rep, "on repeat", "Label/Strong")
    tl = b.frame(rep, "Tracks", gap=0, sizingH="fill", padding=[22, 0, 0, 0])
    for tr, ar in (("Sunglasses", "Tinashe"), ("Lift Karadey", "Adnan Sami"), ("The Peace", "underscores")):
        b.inst("Track Row", tl, {"Track": tr, "Artist": ar}, sizingH="fill")

    focus = section(b, main, "My Focus", gap=56)
    b.inst("Section Title", focus, {"Title": "my focus", "Live": False}, sizingH="fill")
    b.text(focus, "With knowledge spanning the full stack, my goal is to never stand still as I look to the future of "
           "web developement. I'm currently using JavaScript (TypeScript) on both the backend and frontend but I'll "
           "always have a soft spot for PHP.", "Body/Large", wrap=True)
    sk = b.frame(focus, "Skills", gap=28, sizingH="fill")
    b.text(sk, "Skills", "Heading/Subsection")
    pills = b.frame(sk, "Pills", "horizontal", gap=28, crossGap=21, wrap=True, sizingH="fill")
    for s in SKILLS:
        pill(b, pills, s)

    roles = section(b, main, "My Roles", gap=56)
    b.inst("Section Title", roles, {"Title": "my roles", "Live": False}, sizingH="fill")
    row = b.frame(roles, "Positions", "horizontal", gap_var="md", sizingH="fill")
    b.inst("Role", row, {"Name": "VCH", "Position": "Programmer + Analyst", "Logo": R(b.icons["Brand/lt"]),
                         "Body": "I currently work on Vancouver Coastal Health's Learning Technologies team. There, "
                                 "I implement both patient and clinician-facing web experiences."}, sizingH="fill")
    b.inst("Role", row, {"Name": "Q5", "Position": "Web Developer + Designer", "Logo": R(b.icons["Brand/q5"]),
                         "Body": "I also run a freelance web development consultancy where we focus on small "
                                 "businesses. Need a website? Check us out!"}, sizingH="fill")

    pr = section(b, main, "Projects", gap=56)
    b.inst("Section Title", pr, {"Title": "projects", "Live": False}, sizingH="fill")
    grid(b, pr, "Projects Grid", HOME_PROJECTS, lambda row, s: project_card(b, row, s))
    va = b.frame(pr, "View all", "horizontal", sizingH="fill", mainAlign="center")
    b.text(va, "View all projects", "Label/Default", "text/muted")
    b.inst("Footer", page)
    return page


def projects_page(b):
    b.cmd("page.add", {"name": "Projects"}, "projectsPage")
    b.cmd("page.select", {"id": R("projectsPage")})
    page, main = page_frame(b, "Projects — Desktop")
    s = section(b, main, "All Projects", gap=56)
    b.inst("Section Title", s, {"Title": "projects", "Live": False}, sizingH="fill")
    grid(b, s, "Projects Grid", list(PROJECTS), lambda row, slug: project_card(b, row, slug))
    b.inst("Footer", page)


def disbar_page(b):
    b.cmd("page.add", {"name": "Project — Disbar"}, "disbarPage")
    b.cmd("page.select", {"id": R("disbarPage")})
    page, main = page_frame(b, "Project: Disbar — Desktop")

    head = b.frame(main, "Project Header", gap=8, sizingH="fill", padding=[0, 0, 112, 0])
    b.text(head, "Winter 2026", "Caption/Small", "text/muted")
    b.text(head, "Disbar", "Display/Project Title")
    tags = b.frame(head, "Tags", "horizontal", gap=14, padding=[8, 0, 0, 0])
    for t in ("swift", "agentic", "t3code"):
        pill(b, tags, t)

    tldr = section(b, main, "tl;dr", gap=28)
    b.inst("Section Title", tldr, {"Title": "tl;dr", "Live": False}, sizingH="fill")
    img = b._id("img")
    b.cmd("image.place", {"path": os.path.join(IMAGES, "disbar", "live-activity.webp"), "parent": R(tldr),
                          "width": 708, "height": 59, "name": "Live Activity"}, img)
    b.set(img, cornerRadius=8, sizingH="fill")
    b.text(tldr, "macOS 27.3 forces a permanent \"System & App Protection Override\" indicator onto the menubar of "
           "anyone who uses accessibility apps with no way to turn it off. See the visual wart with the number 7 in "
           "it? I built disbar to hide that. It's built on workarounds that tinkerers found on Reddit, Twitter and "
           "GitHub. I used a team of AI coding agents to expirement fast, keep what held up, and wrap it all in a "
           "friendly and cohesive onboarding flow.", "Body/Large", wrap=True)
    b.inst("Link Button", tldr, {"Label": "check it out", "Icon": R(b.icons["Lucide/globe"])})

    def write(name, title, paras, after=None):
        s = section(b, main, name, gap=28)
        b.inst("Section Title", s, {"Title": title, "Live": False}, sizingH="fill")
        for p in paras:
            b.text(s, p, "Body/Large", wrap=True)
        if after:
            after(s)

    def stats(s):
        grid(b, s, "Stats", [("~1 week", "Lucide/calendar", "From the first prompt to v1.6.0"),
                             ("6", "Lucide/flask-conical", "Different workarounds tried and shipped or thrown away"),
                             ("370", "Lucide/star", "GitHub stars from people who also hate this change"),
                             ("6,100+", "Lucide/download", "Downloads across all releases in the first week")],
             lambda row, it: b.inst("Stat Card", row, {"Value": it[0], "Icon": R(b.icons[it[1]]), "Body": it[2]},
                                    sizingH="fill", sizingV="fill"), gap=12)

    def sources(s):
        grid(b, s, "Sources", [
            ("Reddit", "Lucide/message-circle", "u/JBMLHHT found that the menu bar icon follows ordinary Control "
             "Center preferences, which became the heart of Disbar. Reddit also sent more people to the repo than "
             "every other source combined."),
            ("GitHub", "Lucide/github", "consolelabs/hidden pointed me to a native hiding mechanism. Dimble showed "
             "how to watch the system log for new Live Activities. NoLive showed that Full Disk Access wasn't needed."),
            ("The issue tracker", "Lucide/bug", "17 issues and 9 pull requests in the first week. Users found bugs on "
             "Macs I'll never touch, asked for the features that shaped v1.4 and v1.6, and pushed back when I was "
             "wrong."),
            ("The press", "Lucide/newspaper", "Daring Fireball framed the problem. 9to5Mac's Zac Hall tracked every "
             "workaround, then covered Disbar twice.")],
             lambda row, it: b.inst("Info Card", row, {"Title": it[0], "Icon": R(b.icons[it[1]]), "Body": it[2]},
                                    sizingH="fill", sizingV="fill"), gap=12)

    write("The Nanny State", "the nanny state of cupertino", [
        "In macOS 27.3, Apple decided I needed to be reminded, constantly, that I'd given some of my apps permission "
        "to do their jobs. Any app using the \u201cSystem & App Protection Override\u201d (FKA Accessiblity) "
        "permission now puts a Live Activity in the notch. That covers window managers, clipboard tools, automation "
        "utilities and many of the apps that make a Mac feel like mine. Turn the Live Activity off and you get a "
        "permanent fallback icon in the menu bar instead which isn't much better.",
        "While I believe Apple's intent is benevolant, showing users a permanent badge they can't dismiss will lead "
        "to alert fatigue. We become no better protected, and are instead aestetically assaulted by an unhelpful "
        "display of distrust from our Californian parents.",
        "Daring Fireball laid out the problem better than I could, and I agreed with every word. Accessibility "
        "permissions are powerful, and a one-time warning would be reasonable. A wart-like badge that never goes "
        "away, on a computer I own, for a permission I deliberately granted, is not a well-considered security "
        "feature."], stats)
    write("How I built", "how i built", [
        "Almost all of the code was written by AI coding agents running in T3 Code. I used Gemini, Claude and Codex, "
        "often several at once on separate threads, and often with one reviewing another's work.",
        "That setup is what made the crowdsourced approach practical. When someone posted a new idea, I didn't have "
        "to spend an evening reading private headers. I could hand it to an agent, have a throwaway build in front "
        "of me within the hour, and decide from real behaviour whether it was worth keeping."])
    write("Tinkerers", "standing on the shoulders of tinkerers", [
        "I didn't discover the trick that makes Disbar work. Almost every technique in it came from someone else: a "
        "Reddit comment, a small GitHub project, a thread on X, an issue from a stranger.",
        "What I brought was speed and polish. I turned each new idea into a working build within hours and tested "
        "it on real Macs."], sources)
    s = section(b, main, "Workarounds", gap=28)
    b.inst("Section Title", s, {"Title": "six workarounds in a week", "Live": False}, sizingH="fill")
    b.inst("Callout", s, {"Tone": "Idea", "Title": "If we can't remove it, cover it",
                          "Body": "Paint a menu-bar-coloured window over the icon so it can't be seen."})
    b.inst("Footer", page)


def build():
    b = Builder()
    tokens(b)
    foundations_page(b)
    build_components(b)
    home_page(b)
    projects_page(b)
    disbar_page(b)
    b.cmd("page.select", {"index": 2})
    return [{"command": "command.batch", "params": {"label": "Build portfolio design system", "commands": b.cmds}}]


def main():
    args = sys.argv[1:]
    out = os.path.join(DESIGN, "portfolio.figcraft")
    if "--out" in args:
        out = os.path.abspath(args[args.index("--out") + 1])
    if os.path.exists(out) and "--force" not in args:
        sys.exit(f"{out} exists; edit it in place, or pass --force to rebuild it (loses hand edits).")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(build(), f)
        script = f.name
    r = subprocess.run([CLI, "run", script, "--out", out], capture_output=True, text=True)
    for line in (r.stdout + r.stderr).splitlines():
        print(line[:3000])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
