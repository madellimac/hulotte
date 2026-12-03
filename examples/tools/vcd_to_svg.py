"""Draw a time window of a VCD file as an SVG waveform, for the documentation.

    python vcd_to_svg.py traces/fir_filter.vcd -o waveform.svg --start 590 --end 720 \
        --signal TOP.clk --signal TOP.in_valid --signal TOP.in_data:signed --signal TOP.in_last ...

A signal is a full VCD name (scopes joined by dots); ":signed" shows a bus as signed decimal, ":hex" as
hexadecimal, ":enum=IDLE,RUN,DONE" by the names of its values 0, 1, 2... (default: unsigned decimal).
Standard library only.
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path

INK = "#0E4F56"
ACCENT = "#E8603C"
GRID = "#D5DEDC"
TEXT = "#1F2A2C"


def read_vcd(path: Path, names: list[str], end: float) -> tuple[dict, dict]:
    """Widths and value changes [(time, value string)] of the named signals, up to time end."""
    codes: dict[str, list[str]] = {}
    widths: dict[str, int] = {}
    scopes: list[str] = []
    changes: dict[str, list] = {name: [] for name in names}
    time = 0.0
    with open(path, encoding="ascii", errors="replace") as vcd:
        for line in vcd:
            words = line.split()
            if not words:
                continue
            if words[0] == "$scope":
                scopes.append(words[2])
            elif words[0] == "$upscope":
                scopes.pop()
            elif words[0] == "$var":
                full = ".".join(scopes + [words[4]])
                if full in changes:
                    codes.setdefault(words[3], []).append(full)
                    widths[full] = int(words[2])
            elif words[0] == "$enddefinitions":
                break
        missing = [name for name in names if name not in widths]
        if missing:
            raise SystemExit(f"signals not found in {path}: {', '.join(missing)}")
        for line in vcd:
            line = line.strip()
            if not line:
                continue
            if line[0] == "#":
                time = float(line[1:])
                if time > end:
                    break
                continue
            if line[0] in "bBrR":
                value, code = line[1:].split()
            elif line[0] in "01xXzZ":
                value, code = line[0], line[1:]
            else:
                continue
            for full in codes.get(code, ()):
                changes[full].append((time, value))
    return widths, changes


def value_at(changes: list, time: float) -> str | None:
    value = None
    for change_time, change_value in changes:
        if change_time > time:
            break
        value = change_value
    return value


def format_bus(bits: str, width: int, style: str) -> str:
    if any(c in "xXzZ" for c in bits):
        return "x"
    number = int(bits, 2)
    if style.startswith("enum="):
        names = style[len("enum="):].split(",")
        return names[number] if number < len(names) else str(number)
    if style == "hex":
        return f"{number:0{(width + 3) // 4}x}"
    if style == "signed" and number >= 1 << (width - 1):
        number -= 1 << width
    return str(number)


def draw(widths: dict, changes: dict, signals: list[tuple[str, str]], start: float, end: float) -> str:
    label_width, row, pad, wave_width = 110, 30, 12, 760
    height = pad * 2 + row * len(signals) + 18
    x_of = lambda t: label_width + (t - start) / (end - start) * wave_width
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {label_width + wave_width + pad} {height}" '
           f'font-family="Inter, Helvetica, Arial, sans-serif" font-size="12">',
           f'<rect width="100%" height="100%" fill="white"/>']
    clock = next((name for name, _ in signals if name.endswith("clk")), None)
    if clock:
        for time, value in changes[clock]:
            if value == "1" and start <= time <= end:
                x = x_of(time)
                out.append(f'<line x1="{x:.1f}" y1="{pad}" x2="{x:.1f}" y2="{height - 18}" stroke="{GRID}"/>')
    for index, (name, style) in enumerate(signals):
        top = pad + index * row
        high, low, middle = top + 6, top + row - 6, top + row / 2
        short = name.split(".")[-1]
        out.append(f'<text x="{label_width - 10}" y="{middle + 4:.1f}" text-anchor="end" fill="{TEXT}">'
                   f'{html.escape(short)}</text>')
        points = [(start, value_at(changes[name], start))] + [(t, v) for t, v in changes[name] if start < t < end]
        points.append((end, None))
        color = ACCENT if short.startswith("out") else INK
        for (t0, v0), (t1, _) in zip(points, points[1:]):
            if v0 is None:
                continue
            x0, x1 = x_of(t0), x_of(t1)
            if widths[name] == 1:
                y = high if v0 == "1" else low
                out.append(f'<line x1="{x0:.1f}" y1="{y}" x2="{x1:.1f}" y2="{y}" stroke="{color}" stroke-width="1.6"/>')
                out.append(f'<line x1="{x1:.1f}" y1="{high}" x2="{x1:.1f}" y2="{low}" stroke="{color}" '
                           f'stroke-width="1.6" opacity="{1 if t1 < end else 0}"/>')
            else:
                slope = min(3.0, (x1 - x0) / 3)
                out.append(f'<path d="M{x0:.1f} {middle} L{x0 + slope:.1f} {high} L{x1 - slope:.1f} {high} '
                           f'L{x1:.1f} {middle} L{x1 - slope:.1f} {low} L{x0 + slope:.1f} {low} Z" fill="none" '
                           f'stroke="{color}" stroke-width="1.3"/>')
                text = format_bus(v0, widths[name], style)
                if x1 - x0 > 7 * len(text) + 6:
                    out.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{middle + 4:.1f}" text-anchor="middle" '
                               f'font-size="10.5" fill="{TEXT}">{html.escape(text)}</text>')
    out.append(f'<text x="{label_width}" y="{height - 4}" font-size="10" fill="{TEXT}">{start:g} ns</text>')
    out.append(f'<text x="{label_width + wave_width}" y="{height - 4}" font-size="10" text-anchor="end" '
               f'fill="{TEXT}">{end:g} ns</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("vcd", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--start", type=float, required=True, help="first time shown, in VCD time units")
    parser.add_argument("--end", type=float, required=True, help="last time shown")
    parser.add_argument("--signal", action="append", required=True,
                        help="NAME, NAME:signed, NAME:hex or NAME:enum=A,B,C")
    args = parser.parse_args()
    signals = [(s.partition(":")[0], s.partition(":")[2] or "unsigned") for s in args.signal]
    widths, changes = read_vcd(args.vcd, [name for name, _ in signals], args.end)
    args.output.write_text(draw(widths, changes, signals, args.start, args.end), encoding="utf-8")
    print(f"Waveform drawn in {args.output}")


if __name__ == "__main__":
    main()
