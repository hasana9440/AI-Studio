"""Build one bounded FFmpeg graph per scene. All textures are generated locally."""
import math
import random
from array import array

from PIL import Image, ImageDraw, ImageFilter

FPS = 24


def camera(motion, frames, w, h, mode, *, endpoint=False):
    smooth = mode in ("gentle", "dramatic")
    scale = 2 if smooth and min(w, h) <= 720 else 1
    width, height = w * scale, h * scale
    cover = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
             f"crop={width}:{height},setsar=1,format=yuv444p")
    t = "1" if endpoint else f"(on/{max(1, frames-1)})"
    if smooth:
        t = f"(0.5-0.5*cos(PI*{t}))"
    strength = {"still": 0, "gentle": .08, "dramatic": .21, "storyboard": .12}[mode]
    z, x, y = f"1+{strength}*{t}", "0.5", "0.5"
    if motion == "slow-zoom-out":
        z = f"1+{strength}*(1-{t})"
    elif motion.startswith("pan-"):
        z, x = str(1 + strength * 1.25), t if motion == "pan-right" else f"(1-{t})"
    elif motion == "tilt-up":
        z, y = str(1 + strength * 1.25), f"(1-{t})"
    elif motion == "static-pulse":
        z = f"1+{strength/6}*sin(PI*{t})"
    elif motion == "ken-burns":
        x = t
    return (f"{cover},zoompan=z='{z}':x='(iw-iw/zoom)*{x}':y='(ih-ih/zoom)*{y}'"
            f":d={1 if endpoint else frames}:s={w}x{h}:fps={FPS},format=yuv420p")


def texture(path, kind, seed):
    rng = random.Random(seed)
    if kind == "dust":
        layer = Image.new("RGBA", (900, 900))
        draw = ImageDraw.Draw(layer)
        for _ in range(180):
            x, y = rng.randrange(900), rng.randrange(900)
            radius = rng.choice([.5, .8, 1, 1, 2])
            draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                         fill=(255, 227, 181, rng.randrange(45, 155)))
        layer = layer.filter(ImageFilter.GaussianBlur(.8))
    else:
        alpha = Image.new("L", (240, 180))
        draw = ImageDraw.Draw(alpha)
        if kind == "fog":
            for _ in range(85):
                x, y = rng.randrange(240), rng.randrange(82, 180)
                draw.ellipse((x-22, y-6, x+22, y+6), fill=rng.randrange(6, 55))
            tint = (188, 211, 226)
        else:
            draw.ellipse((55, -32, 150, 58), fill=42)
            draw.polygon([(104, 0), (160, 139), (130, 0)], fill=26)
            tint = (255, 211, 149)
        layer = Image.new("RGB", alpha.size, tint)
        layer.putalpha(alpha.filter(ImageFilter.GaussianBlur(6 if kind == "fog" else 15)))
    layer.save(path)


def transition_audio(pcm, rate, frames):
    """Mix a short, low-level filtered noise sweep at a scene boundary."""
    samples = array("h", pcm)
    count = min(len(samples), round(rate * frames / FPS))
    rng = random.Random(71)
    low = high = 0
    for i in range(count):
        t = i / count
        low += (.025 + .15*t) * (rng.uniform(-1, 1) - low)
        high += .015 * (low - high)
        value = samples[i] + int(3600 * (low-high) * math.sin(math.pi*t)**2)
        samples[i] = max(-32768, min(32767, value))
    return samples.tobytes()


def scene_filters(tmp, inputs, index, frames, w, h, options, captions):
    scene, image, _ = inputs[index]
    args = ["-i", image]
    graph = []
    current = "[0:v]" + camera(scene["camera_motion"], frames, w, h, options.motion)
    span = min(round(options.transition_seconds * FPS), frames // 2)
    if index and options.transition == "dissolve":
        # Hold the outgoing endpoint over the incoming shot. No overlapping audio or lost frames.
        previous, source, _ = inputs[index-1]
        args.extend(["-i", source])
        last = camera(previous["camera_motion"], frames, w, h, options.motion, endpoint=True)
        graph.extend([current + "[shot]",
                      f"[1:v]{last},loop=loop={span}:size=1:start=0,setpts=N/({FPS}*TB),"
                      f"format=yuva420p,fade=t=out:s=0:n={span}:alpha=1[tail]"])
        current = "[shot][tail]overlay=eof_action=pass:repeatlast=0"

    if options.grade == "moonlight":
        current += ",eq=contrast=1.07:saturation=0.83,colorbalance=rs=-0.045:bs=0.075:bm=0.04"
    elif options.grade == "amber":
        current += ",eq=contrast=1.05:saturation=0.91,colorbalance=rm=0.055:bh=-0.09:rh=0.04"

    for kind, x, y in [
        ("fog", "-0.23*w*t/D", "-0.12*h"),
        ("light", "-0.25*w*(1-t/D)", "-0.04*h"),
        ("dust", "-0.08*w*t/D", "-0.24*h*t/D"),
    ]:
        if not getattr(options, kind):
            continue
        filename = kind + ".png"
        texture(tmp / filename, kind, index)
        stream = len(args) // 2
        args.extend(["-i", filename])
        graph.extend([current + f"[base{stream}]",
                      f"[{stream}:v]scale={w*3//2}:{h*3//2},format=yuva420p[layer{stream}]"])
        duration = str(frames / FPS)
        current = (f"[base{stream}][layer{stream}]overlay=x='{x.replace('D', duration)}':"
                   f"y='{y.replace('D', duration)}':eval=frame:repeatlast=1")

    if options.vignette:
        current += ",vignette=PI/5"
    if options.grain:
        current += ",noise=alls=5:allf=t+u"
    if options.transition == "black":
        half = max(1, span // 2)
        if index:
            current += f",fade=t=in:s=0:n={half}"
        if index < len(inputs)-1:
            current += f",fade=t=out:s={frames-half-1}:n={half}"
    graph.append(current + captions + ",format=yuv420p[video]")
    return [*args, "-filter_complex", ";".join(graph), "-map", "[video]"]
