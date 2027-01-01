// A zone's rooms laid out by their exits (GET /admin/zones/N/layout, systems/room_layout.py), for the zone page: one
// level (z) at a time on a canvas, each room a square coloured by its sector. An exit that fits is a grey line to the
// room next door; one that doesn't lead back, orange, with an arrowhead; one that disagrees (to a room of the zone that
// isn't next door that way), red, straight to that room; one out of the zone, a short blue stroke; up and down, a small
// triangle. It zooms (the wheel, or + and −) and pans (dragging); clicking a room opens it.
//
// The zone studio (web/zones_studio/) gives it more, each optional: paint (a room's colour, else its sector's),
// outlines (lines between rooms next door to each other that are of different groups: [{ of, colour }], of(room)
// giving the group), isPicked (the rooms drawn picked), onBox (a shift-drag draws a box, and gives the rooms of this
// level in it), describe (what the status line says of the room under the pointer) and the canvas's size.

import { COLOURS } from "./map.js";

const STEP = {
  north: [0, 1, 0], east: [1, 0, 0], south: [0, -1, 0], west: [-1, 0, 0], up: [0, 0, 1], down: [0, 0, -1],
  northwest: [-1, 1, 0], northeast: [1, 1, 0], southeast: [1, -1, 0], southwest: [-1, -1, 0],
};
const MIN_SCALE = 2;
const MAX_SCALE = 96;
const colourOf = (sector) => COLOURS[sector] ?? "#808080";
// Each kind of exit's line: its colour, and its width as a part of a place's
const LINES = {
  fits: ["#555", 14], one_way: ["#e3a73a", 10], disagrees: ["#d0485a", 10], unplaced: ["#8a5cc2", 10],
  out: ["#2f7fc1", 12], nowhere: ["#000", 12],
};

export class RoomsMap {
  constructor({ onPick, paint = null, outlines = [], isPicked = null, onBox = null, describe = null, width = 900,
    height = 560 }) {
    Object.assign(this, { onPick, paint, outlines, isPicked, onBox, describe });
    this.canvas = document.createElement("canvas");
    this.canvas.className = "rooms-map";
    this.canvas.width = width;
    this.canvas.height = height;
    this.level = document.createElement("input");
    Object.assign(this.level, { type: "number", step: 1, value: 0, title: "The level shown (z)" });
    this.level.className = "level";
    this.level.addEventListener("change", () => this.showLevel(Number(this.level.value) || 0));
    const button = (text, title, onclick) => {
      const b = document.createElement("button");
      Object.assign(b, { type: "button", textContent: text, title });
      b.addEventListener("click", onclick);
      return b;
    };
    const label = document.createElement("label");
    label.append("Level (z) ", this.level);
    this.status = document.createElement("span");
    this.status.className = "map-status";
    const bar = document.createElement("div");
    bar.className = "actions";
    bar.append(label,
      button("Up", "The level above", () => this.showLevel(this.z + 1)),
      button("Down", "The level below", () => this.showLevel(this.z - 1)),
      button("+", "Zoom in", () => this.zoom(2)),
      button("−", "Zoom out", () => this.zoom(0.5)),
      button("Fit", "The whole of this level", () => this.fit()),
      this.status);
    this.element = document.createElement("div");
    this.element.className = "map";
    this.element.append(bar, this.canvas);
    this.selected = null;
    this.listen();
  }

  // Shows a layout: its first room's level, all of it in view (or, keepView, the level and view as they are).
  setLayout(layout, { keepView = false } = {}) {
    this.layout = layout;
    this.byNumber = new Map(layout.rooms.map((r) => [r.number, r]));
    this.byPlace = new Map(layout.rooms.map((r) => [r.at.join(":"), r]));
    if (keepView && this.scale) {
      this.draw();
      return;
    }
    this.z = layout.rooms.length ? layout.rooms[0].at[2] : 0;
    this.level.value = this.z;
    this.fit();
  }

  showLevel(z) {
    this.z = z;
    this.level.value = z;
    this.fit();
  }

  // Shows a room: its level, centred on it, marked.
  show(number) {
    const r = this.byNumber.get(number);
    if (!r) return;
    this.selected = number;
    this.z = r.at[2];
    this.level.value = this.z;
    [this.cx, this.cy] = [r.at[0], r.at[1]];
    this.scale = Math.max(this.scale, 24);
    this.draw();
  }

  onLevel() {
    return this.layout.rooms.filter((r) => r.at[2] === this.z);
  }

  fit() {
    const here = this.onLevel();
    const xs = here.map((r) => r.at[0]);
    const ys = here.map((r) => r.at[1]);
    const [x0, x1, y0, y1] = here.length
      ? [Math.min(...xs) - 1, Math.max(...xs) + 1, Math.min(...ys) - 1, Math.max(...ys) + 1] : [-1, 1, -1, 1];
    this.scale = Math.max(MIN_SCALE, Math.min(MAX_SCALE,
      Math.min(this.canvas.width / (x1 - x0 + 1), this.canvas.height / (y1 - y0 + 1))));
    [this.cx, this.cy] = [(x0 + x1) / 2, (y0 + y1) / 2];
    this.draw();
  }

  screen(x, y) {
    return [(x - this.cx) * this.scale + this.canvas.width / 2, (this.cy - y) * this.scale + this.canvas.height / 2];
  }

  placeAt(px, py) {
    return [
      Math.round((px - this.canvas.width / 2) / this.scale + this.cx),
      Math.round(this.cy - (py - this.canvas.height / 2) / this.scale),
    ];
  }

  roomAt(px, py) {
    const [x, y] = this.placeAt(px, py);
    return this.byPlace.get(`${x}:${y}:${this.z}`) ?? null;
  }

  zoom(by, px = this.canvas.width / 2, py = this.canvas.height / 2) {
    const scale = Math.max(MIN_SCALE, Math.min(MAX_SCALE, this.scale * by));
    const fx = (px - this.canvas.width / 2) / this.scale + this.cx;
    const fy = this.cy - (py - this.canvas.height / 2) / this.scale;
    this.scale = scale;
    this.cx = fx - (px - this.canvas.width / 2) / scale;
    this.cy = fy + (py - this.canvas.height / 2) / scale;
    this.draw();
  }

  draw() {
    if (!this.layout) return;
    const c = this.canvas.getContext("2d");
    const s = this.scale;
    Object.assign(this.canvas.dataset, { scale: s, cx: this.cx, cy: this.cy, z: this.z }); // (for the tests)
    c.clearRect(0, 0, this.canvas.width, this.canvas.height);
    c.fillStyle = "#7773";
    c.fillRect(0, 0, this.canvas.width, this.canvas.height);
    const size = s * 0.6;
    c.lineCap = "round";
    const marks = []; // (up and down: drawn over the rooms)
    const arrows = [];
    const paths = new Map(Object.keys(LINES).map((fit) => [fit, new Path2D()])); // (a path a colour: one stroke each)
    for (const e of this.layout.exits) {
      const from = this.byNumber.get(e.room);
      if (!from || from.at[2] !== this.z) continue;
      const [ax, ay] = this.screen(from.at[0], from.at[1]);
      const d = STEP[e.way];
      if (e.fit === "out" || e.fit === "nowhere") {
        if (!d || d[2]) continue;
        const path = paths.get(e.fit);
        path.moveTo(ax + d[0] * size / 2, ay - d[1] * size / 2);
        path.lineTo(ax + d[0] * s * 0.45, ay - d[1] * s * 0.45);
        continue;
      }
      const to = this.byNumber.get(Number(e.to.slice(2)));
      if (!to) continue;
      if (d && d[2] && e.fit !== "disagrees") { // (up or down, as it should be: a triangle, over the room)
        marks.push([ax, ay, d[2], e.fit === "fits" ? "#000" : LINES.one_way[0]]);
        continue;
      }
      if (to.at[2] !== this.z) continue; // (to another level, and not by up or down: in the list below the map)
      const [bx, by] = this.screen(to.at[0], to.at[1]);
      const path = paths.get(e.fit);
      path.moveTo(ax, ay);
      path.lineTo(bx, by);
      if (e.fit !== "fits") arrows.push([ax, ay, bx, by, LINES[e.fit][0]]);
    }
    for (const [fit, path] of paths) {
      const [colour, thinness] = LINES[fit];
      c.strokeStyle = colour;
      c.lineWidth = Math.max(1, s / thinness);
      c.stroke(path);
    }
    for (const [ax, ay, bx, by, colour] of arrows) this.arrowhead(c, ax, ay, bx, by, size / 2, colour);
    const level = this.onLevel();
    for (const r of level) {
      const [px, py] = this.screen(r.at[0], r.at[1]);
      c.fillStyle = this.paint ? this.paint(r) : colourOf(r.sector);
      c.fillRect(px - size / 2, py - size / 2, size, size);
      const picked = this.isPicked?.(r);
      c.strokeStyle = r.number === this.selected ? "#ff2d95" : picked ? "#00e5ff" : "#000";
      c.lineWidth = r.number === this.selected || picked ? Math.max(2, s / 8) : 1;
      c.strokeRect(px - size / 2, py - size / 2, size, size);
      if (s >= 40) {
        c.fillStyle = "#000";
        c.font = `${Math.min(14, s / 4)}px sans-serif`;
        c.textAlign = "center";
        c.textBaseline = "middle";
        c.fillText(String(r.number), px, py);
      }
    }
    for (const { of, colour } of this.outlines) { // (between rooms next door of different groups)
      const path = new Path2D();
      for (const r of level) {
        const [px, py] = this.screen(r.at[0], r.at[1]);
        const mine = of(r);
        const east = this.byPlace.get(`${r.at[0] + 1}:${r.at[1]}:${this.z}`);
        const north = this.byPlace.get(`${r.at[0]}:${r.at[1] + 1}:${this.z}`);
        if (east && of(east) !== mine) {
          path.moveTo(px + s / 2, py - s / 2);
          path.lineTo(px + s / 2, py + s / 2);
        }
        if (north && of(north) !== mine) {
          path.moveTo(px - s / 2, py - s / 2);
          path.lineTo(px + s / 2, py - s / 2);
        }
      }
      c.strokeStyle = colour;
      c.lineWidth = Math.max(2, s / 6);
      c.stroke(path);
    }
    if (this.box) {
      const [x0, y0, x1, y1] = this.box;
      c.strokeStyle = "#00e5ff";
      c.lineWidth = 2;
      c.setLineDash([6, 4]);
      c.strokeRect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0));
      c.setLineDash([]);
    }
    const r = size / 5;
    for (const [ax, ay, up, colour] of marks) {
      const [tx, ty] = [ax + size / 2 - r * 1.3, ay - up * (size / 2 - r * 1.3)];
      c.fillStyle = colour;
      c.beginPath();
      c.moveTo(tx - r, ty + up * r / 1.5);
      c.lineTo(tx + r, ty + up * r / 1.5);
      c.lineTo(tx, ty - up * r);
      c.closePath();
      c.fill();
    }
  }

  // An arrowhead at the edge of the square at (bx, by), pointing at it.
  arrowhead(c, ax, ay, bx, by, inset, colour) {
    const angle = Math.atan2(by - ay, bx - ax);
    const length = Math.hypot(bx - ax, by - ay);
    if (length <= inset) return;
    const [tx, ty] = [bx - Math.cos(angle) * inset, by - Math.sin(angle) * inset];
    const r = Math.max(4, this.scale / 6);
    c.beginPath();
    c.moveTo(tx, ty);
    c.lineTo(tx - r * Math.cos(angle - 0.4), ty - r * Math.sin(angle - 0.4));
    c.lineTo(tx - r * Math.cos(angle + 0.4), ty - r * Math.sin(angle + 0.4));
    c.closePath();
    c.fillStyle = colour;
    c.fill();
  }

  listen() {
    const c = this.canvas;
    let down = null;
    const where = (e) => {
      const r = c.getBoundingClientRect();
      return [(e.clientX - r.left) * (c.width / r.width), (e.clientY - r.top) * (c.height / r.height)];
    };
    c.addEventListener("pointerdown", (e) => {
      const [px, py] = where(e);
      down = { px, py, cx: this.cx, cy: this.cy, moved: false, boxing: Boolean(e.shiftKey && this.onBox) };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      const [px, py] = where(e);
      if (down) {
        if (Math.abs(px - down.px) + Math.abs(py - down.py) > 4) down.moved = true;
        if (down.moved && down.boxing) {
          this.box = [down.px, down.py, px, py];
          this.draw();
        } else if (down.moved) {
          this.cx = down.cx - (px - down.px) / this.scale;
          this.cy = down.cy + (py - down.py) / this.scale;
          this.draw();
        }
      }
      if (!this.layout) return;
      const [x, y] = this.placeAt(px, py);
      const r = this.roomAt(px, py);
      this.status.textContent = `${x}, ${y}, ${this.z}`
        + (r ? `: ${this.describe ? this.describe(r) : `${r.number} ${r.name}`}` : "");
    });
    c.addEventListener("pointerup", (e) => {
      const [px, py] = where(e);
      const was = down;
      down = null;
      if (was?.boxing && was.moved && this.layout) {
        this.box = null;
        const [xa, ya] = this.placeAt(was.px, was.py);
        const [xb, yb] = this.placeAt(px, py);
        const [x0, x1, y0, y1] = [Math.min(xa, xb), Math.max(xa, xb), Math.min(ya, yb), Math.max(ya, yb)];
        const inside = this.onLevel().filter((r) => r.at[0] >= x0 && r.at[0] <= x1 && r.at[1] >= y0 && r.at[1] <= y1);
        this.draw();
        this.onBox(inside, e);
        return;
      }
      const r = was && !was.moved && this.layout ? this.roomAt(px, py) : null;
      if (r) this.onPick?.(r.number, e);
    });
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom(e.deltaY < 0 ? 1.25 : 0.8, ...where(e));
    }, { passive: false });
  }
}
