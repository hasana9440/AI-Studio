"""Small offline illustration vocabulary for scenes without generated artwork."""
import math

from PIL import Image, ImageDraw


def subject(text):
    text = text.casefold()
    for kind, words in (
        ("tree", ("చెట్టు", "చెట్టుగా", "పెరిగి", "tree", "grown")),
        ("rain", ("వాన", "వర్ష", "rain", "storm")),
        ("seed", ("విత్తన", "మొక్క", "seed", "planting")),
        ("village", ("గ్రామ", "పల్లె", "village", "farm")),
        ("river", ("నది", "సముద్ర", "నీటి", "river", "lake", "ocean")),
        ("forest", ("అడవి", "అరణ్య", "forest", "jungle")),
        ("desert", ("ఎడారి", "రాజస్థాన్", "desert", "rajasthan")),
        ("fort", ("కోట", "fortress", "fort ")),
        ("temple", ("ఆలయ", "దేవాలయ", "గుడి", "temple")),
        ("ruins", ("శిథిల", "ruins", "corridor")),
        ("person", ("బాలుడు", "రాజు", "అతని", "నవ్వు", "boy", "girl", "child")),
    ):
        if any(word in text for word in words):
            return kind
    return None


def illustrate(size, rng, kind, index, character):
    w, h = size
    unit = min(size)
    rain = kind == "rain"
    desert = kind == "desert"
    sky = ("#32475e", "#acb9b4") if rain else rng.choice([
        ("#376083", "#ffcf8d"), ("#635f88", "#ffae73"), ("#398591", "#ffe3ac")])
    gradient = Image.new("RGB", (1, 2))
    gradient.putdata(sky_colors(sky))
    image = gradient.resize(size, Image.Resampling.BILINEAR)
    d = ImageDraw.Draw(image)
    r = unit * .081
    sx, sy = w * rng.choice([.25, .72]), h * rng.uniform(.21, .42)
    if not rain:
        d.ellipse((sx-r, sy-r, sx+r, sy+r), "#fff2bb")
    for i in range(7):
        x, y = rng.uniform(-.1, .95)*w, rng.uniform(.08, .37)*h
        d.ellipse((x, y, x+w*.18, y+h*.018), "#83949d" if rain else "#ffe2b4")
    colors = ("#ce8350", "#ab5f3b", "#76392c") if desert else ("#647c75", "#385e56", "#203f3b")
    for layer, color in enumerate(colors):
        phase = rng.random()*6
        points = [(w*i/60, h*(.48 + layer*.12 + .064*math.sin(i/9+phase) + .025*math.sin(i/4))) for i in range(61)]
        d.polygon([(0,h), *points, (w,h)], color)
    if kind == "river":
        d.rectangle((0,.6*h,w,h), "#468494")
        for _ in range(80):
            x,y = rng.random()*w, rng.uniform(.62,1)*h
            d.line((x,y,x+w*.05,y), "#93c6bf", 2)
    elif not desert:
        d.polygon([(w*.45,h*.64),(w*.52,h*.64),(w*.84,h),(w*.27,h)], "#bb8259")

    def tree(x, y, height):
        d.polygon([(x-height*.05,y),(x,y-height),(x+height*.05,y)], "#39272a")
        for i in range(18):
            a = i * 2.4
            cx = x + height*.26*math.cos(a)
            cy = y - height*(.77 + .16*math.sin(a))
            radius = height * rng.uniform(.13,.19)
            d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),
                      rng.choice(["#234539","#305c3a","#51824b","#769653"]))

    if kind in ("village", "person", "rain"):
        for x in (.08, .25, .74, .93):
            x, y, b = x*w, rng.uniform(.59,.69)*h, unit*rng.uniform(.065,.11)
            d.rectangle((x-b,y-b,x+b,y), "#da995a")
            d.polygon([(x-b*1.2,y-b),(x,y-b*1.85),(x+b*1.2,y-b)], "#883d33")
            d.rectangle((x-b*.32,y-b*.75,x+b*.32,y), "#482e29")
    if kind == "forest":
        for i in range(14):
            tree(rng.random()*w, rng.uniform(.65,.9)*h, rng.uniform(.25,.65)*unit)
    if kind == "tree":
        tree(w*.66, h*.84, unit*.58)
    if kind in ("seed", "rain"):
        x, y = w*.62, h*.84
        d.ellipse((x-.17*unit,y-.04*unit,x+.17*unit,y+.04*unit), "#57372c")
        d.line((x,y,x,y-.2*unit), "#90cb55", int(unit*.012))
        for sign in (-1,1):
            d.ellipse((x+min(0,sign*.14*unit),y-.23*unit,x+max(0,sign*.14*unit),y-.15*unit), "#a6d456")
    if character or kind == "person":
        x = w*(.34 if kind in ("seed","tree","rain") else (.4,.58,.5)[index%3])
        y, b = h*.87, unit*(.047 if kind != "person" else .08)
        for sign in (-1,1):
            d.line((x,y-2*b,x+sign*.68*b,y), "#172d3b", int(b*.59))
            reach = -5 if index%3 == 2 else -2.5
            d.line((x,y-3.5*b,x+sign*1.54*b,y+reach*b), "#83452d", int(b*.42))
        d.polygon([(x-b,y-2*b),(x-.75*b,y-4*b),(x+.75*b,y-4*b),(x+b,y-2*b)], "#ed9330")
        d.ellipse((x-b,y-5.8*b,x+b,y-3.85*b), "#a35935")
        d.pieslice((x-b,y-5.95*b,x+b,y-4.1*b), 160, 360, "#261f29")
        for sign in (-1,1):
            d.ellipse((x+sign*.38*b-.09*b,y-4.78*b,x+sign*.38*b+.09*b,y-4.57*b), "#241924")
        d.arc((x-.36*b,y-4.61*b,x+.36*b,y-4.12*b), 10, 170, "#582521", max(2,int(.06*b)))
    if rain:
        for _ in range(420):
            x, y = rng.random()*w, rng.random()*h
            d.line((x,y,x-5,y+18), "#9aafb5", 1)
    return image


def sky_colors(colors):
    return [tuple(bytes.fromhex(c[1:])) for c in colors]
