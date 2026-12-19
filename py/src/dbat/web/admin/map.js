// An Area's (or a prototype's) map, for the admin page: one level (z) at a time on a canvas, each tile coloured by its
// sector, the edges between Shapes drawn, overrides outlined, the destination marked (and a vehicle prototype's
// controls). It zooms (the wheel, or + and −) and pans (dragging);
// clicking a tile picks it.
//
// Which tile is where is worked out here from the Area's document, as entities/areas.py does it (Shape.holds,
// Area.shape_at, Area.look): tests/test_admin_browser.py checks the two agree, tile by tile.

const REACH = { x: ["east", "west"], y: ["north", "south"], z: ["up", "down"] };

// Whether a Shape holds the tile at (x, y, z): Shape.holds.
export function holds(shape, x, y, z) {
  const [cx, cy, cz] = shape.centre ?? [0, 0, 0];
  const reach = shape.reach ?? {};
  const d = { x: x - cx, y: y - cy, z: z - cz };
  const r = {};
  for (const axis of ["x", "y", "z"]) {
    r[axis] = reach[REACH[axis][d[axis] >= 0 ? 0 : 1]] ?? 0;
    if (Math.abs(d[axis]) > r[axis]) return false;
  }
  if ((shape.kind ?? "box") === "box") return true;
  let sum = 0;
  for (const axis of ["x", "y", "z"]) if (r[axis]) sum += (d[axis] / r[axis]) ** 2;
  return sum <= 1;
}

// The index of the Shape that decides the tile: the highest priority, the later of equals; -1 for none.
export function shapeAt(shapes, x, y, z) {
  let best = -1;
  shapes.forEach((s, i) => {
    if ((best < 0 || (s.priority ?? 0) >= (shapes[best].priority ?? 0)) && holds(s, x, y, z)) best = i;
  });
  return best;
}

export const key = (x, y, z) => `${x}:${y}:${z}`;

// The tile at (x, y, z): its sector, the Shape deciding it (-1: none) and its override's index (-1: none); null if
// there's no tile there. `overrides` is the document's overrides by key().
export function look(area, overrides, x, y, z) {
  const shapes = area.shapes ?? [];
  const shape = shapeAt(shapes, x, y, z);
  const over = overrides.get(key(x, y, z)) ?? -1;
  if (over < 0 && shape < 0 && area.sector == null) return null;
  let sector = area.sector ?? "inside";
  if (shape >= 0) sector = shapes[shape].sector;
  if (over >= 0 && area.overrides[over].sector != null) sector = area.overrides[over].sector;
  return { sector, shape, override: over };
}

export function overridesByKey(area) {
  return new Map((area.overrides ?? []).map((o, i) => [key(...o.at), i]));
}

// The coordinates the Shapes, overrides, destination (and a Vehicle's controls) cover, one tile wider each way.
export function bounds(area) {
  const lo = [...(area.destination ?? [0, 0, 0])];
  const hi = [...lo];
  const take = (x, y, z) => [x, y, z].forEach((v, i) => { lo[i] = Math.min(lo[i], v); hi[i] = Math.max(hi[i], v); });
  if (area.controls) take(...area.controls);
  for (const s of area.shapes ?? []) {
    const [cx, cy, cz] = s.centre ?? [0, 0, 0];
    const r = s.reach ?? {};
    take(cx + (r.east ?? 0), cy + (r.north ?? 0), cz + (r.up ?? 0));
    take(cx - (r.west ?? 0), cy - (r.south ?? 0), cz - (r.down ?? 0));
  }
  for (const o of area.overrides ?? []) take(...o.at);
  return { x: [lo[0] - 1, hi[0] + 1], y: [lo[1] - 1, hi[1] + 1], z: [lo[2], hi[2]] };
}

// The sectors' colours (dbat.consts.Sector, by the names the documents use); one not here gets grey.
export const COLOURS = {
  inside: "#9c8a74", city: "#a3a3a3", field: "#b6d26e", forest: "#2f7d34", hills: "#8f9c4c", mountain: "#79604a",
  shallows: "#86cbe9", water: "#2f7fc1", flying: "#d2e7fb", underwater: "#1f3f78", shop: "#e3a73a",
  important: "#d0485a", desert: "#e6d18e", space: "#15152c", lava: "#e0561c",
};

const colourOf = (sector) => COLOURS[sector] ?? "#808080";

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [n >> 16, (n >> 8) & 255, n & 255];
}

const MIN_SCALE = 1;
const MAX_SCALE = 64;

// The map of one Area. `element` is what to put in the page; `onPick(x, y, z)` is called when a tile is clicked.
export class AreaMap {
  constructor({ onPick, sectorTitles = {} }) {
    this.onPick = onPick;
    this.sectorTitles = sectorTitles;
    this.canvas = document.createElement("canvas");
    this.canvas.className = "area-map";
    this.canvas.width = 900;
    this.canvas.height = 560;
    this.canvas.tabIndex = 0;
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
    this.legend = document.createElement("div");
    this.legend.className = "legend";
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
    this.element.append(bar, this.canvas, this.legend);
    this.selected = null;
    this.listen();
  }

  // Shows (or shows again, after a change) an Area's document. The first time, at its destination's level, all of
  // it in view.
  setDocument(area) {
    const first = !this.area;
    this.area = area;
    this.overrides = overridesByKey(area);
    this.box = bounds(area);
    if (first) {
      this.z = (area.destination ?? [0, 0, 0])[2];
      this.level.value = this.z;
      this.fit();
    }
    this.paint();
    this.draw();
  }

  showLevel(z) {
    this.z = z;
    this.level.value = z;
    this.paint();
    this.draw();
  }

  // Works out the level's tiles, within the bounds, into an image of a pixel each (drawn larger), and which Shape
  // decides each.
  paint() {
    const { x: [x0, x1], y: [y0, y1] } = this.box;
    const w = x1 - x0 + 1;
    const ht = y1 - y0 + 1;
    this.image = new OffscreenCanvas(w, ht);
    const pixels = new ImageData(w, ht);
    this.deciding = new Int32Array(w * ht);
    this.sectors = new Map();
    for (let y = y1; y >= y0; y--) {
      for (let x = x0; x <= x1; x++) {
        const at = (y1 - y) * w + (x - x0);
        const tile = look(this.area, this.overrides, x, y, this.z);
        this.deciding[at] = tile ? tile.shape : -2;
        if (!tile) continue;
        this.sectors.set(tile.sector, (this.sectors.get(tile.sector) ?? 0) + 1);
        const [r, g, b] = rgb(colourOf(tile.sector));
        pixels.data.set([r, g, b, 255], at * 4);
      }
    }
    this.image.getContext("2d").putImageData(pixels, 0, 0);
    this.drawLegend();
  }

  drawLegend() {
    const items = [...this.sectors.keys()].sort().map((sector) => {
      const item = document.createElement("span");
      const swatch = document.createElement("i");
      swatch.style.background = colourOf(sector);
      item.append(swatch, this.sectorTitles[sector] ?? sector);
      return item;
    });
    this.legend.replaceChildren(...items);
  }

  // Where a tile's middle is on the canvas, and back.
  screen(x, y) {
    return [(x - this.cx) * this.scale + this.canvas.width / 2, (this.cy - y) * this.scale + this.canvas.height / 2];
  }

  tileAt(px, py) {
    return [
      Math.round((px - this.canvas.width / 2) / this.scale + this.cx),
      Math.round(this.cy - (py - this.canvas.height / 2) / this.scale),
    ];
  }

  fit() {
    const { x: [x0, x1], y: [y0, y1] } = this.box;
    this.scale = Math.max(MIN_SCALE, Math.min(MAX_SCALE,
      Math.min(this.canvas.width / (x1 - x0 + 1), this.canvas.height / (y1 - y0 + 1))));
    [this.cx, this.cy] = [(x0 + x1) / 2, (y0 + y1) / 2];
    this.draw();
  }

  zoom(by, px = this.canvas.width / 2, py = this.canvas.height / 2) {
    const scale = Math.max(MIN_SCALE, Math.min(MAX_SCALE, this.scale * by));
    // (keeping the point under (px, py) where it is)
    const fx = (px - this.canvas.width / 2) / this.scale + this.cx;
    const fy = this.cy - (py - this.canvas.height / 2) / this.scale;
    this.scale = scale;
    this.cx = fx - (px - this.canvas.width / 2) / scale;
    this.cy = fy + (py - this.canvas.height / 2) / scale;
    this.draw();
  }

  select(at) {
    this.selected = at;
    this.draw();
  }

  draw() {
    if (!this.area || !this.image) return;
    const c = this.canvas.getContext("2d");
    const s = this.scale;
    Object.assign(this.canvas.dataset, { scale: s, cx: this.cx, cy: this.cy }); // (for the tests)
    c.imageSmoothingEnabled = false;
    c.clearRect(0, 0, this.canvas.width, this.canvas.height);
    c.fillStyle = this.area.sector == null ? "#7773" : colourOf(this.area.sector); // (with a sector, all are tiles)
    c.fillRect(0, 0, this.canvas.width, this.canvas.height);
    const { x: [x0, x1], y: [y0, y1] } = this.box;
    const [left, top] = this.screen(x0, y1);
    c.drawImage(this.image, left - s / 2, top - s / 2, (x1 - x0 + 1) * s, (y1 - y0 + 1) * s);
    if (s >= 6) this.drawEdges(c);
    this.drawOverrides(c);
    this.drawMark(c);
  }

  // The edges between tiles decided by different Shapes (or none), within what's in view.
  drawEdges(c) {
    const { x: [x0, x1], y: [y0, y1] } = this.box;
    const w = x1 - x0 + 1;
    const [ax, ay] = this.tileAt(0, 0);
    const [bx, by] = this.tileAt(this.canvas.width, this.canvas.height);
    const decided = (x, y) => (x < x0 || x > x1 || y < y0 || y > y1 ? -2 : this.deciding[(y1 - y) * w + (x - x0)]);
    const s = this.scale;
    c.beginPath();
    for (let y = Math.max(by, y0 - 1); y <= Math.min(ay, y1); y++) {
      for (let x = Math.max(ax, x0 - 1); x <= Math.min(bx, x1); x++) {
        const here = decided(x, y);
        const [px, py] = this.screen(x, y);
        if (here !== decided(x + 1, y)) { c.moveTo(px + s / 2, py - s / 2); c.lineTo(px + s / 2, py + s / 2); }
        if (here !== decided(x, y + 1)) { c.moveTo(px - s / 2, py - s / 2); c.lineTo(px + s / 2, py - s / 2); }
      }
    }
    c.strokeStyle = "#000a";
    c.lineWidth = 1.5;
    c.stroke();
  }

  drawOverrides(c) {
    const s = this.scale;
    c.strokeStyle = "#fff";
    c.lineWidth = Math.max(1, s / 8);
    for (const o of this.area.overrides ?? []) {
      if (o.at[2] !== this.z) continue;
      const [px, py] = this.screen(o.at[0], o.at[1]);
      if (s >= 4) {
        c.strokeRect(px - s / 2 + s / 6, py - s / 2 + s / 6, s * 2 / 3, s * 2 / 3);
      } else {
        c.fillStyle = "#fff";
        c.fillRect(px - 0.5, py - 0.5, 1, 1);
      }
    }
  }

  drawMark(c) {
    const s = Math.max(this.scale, 4);
    const [dx, dy, dz] = this.area.destination ?? [0, 0, 0];
    if (dz === this.z) {
      const [px, py] = this.screen(dx, dy);
      c.beginPath();
      c.arc(px, py, s / 4, 0, Math.PI * 2);
      c.fillStyle = "#ffd400";
      c.strokeStyle = "#000";
      c.lineWidth = 1;
      c.fill();
      c.stroke();
    }
    const controls = this.area.controls; // (a vehicle prototype's: a diamond)
    if (controls && controls[2] === this.z) {
      const [px, py] = this.screen(controls[0], controls[1]);
      const r = s / 3;
      c.beginPath();
      c.moveTo(px, py - r);
      c.lineTo(px + r, py);
      c.lineTo(px, py + r);
      c.lineTo(px - r, py);
      c.closePath();
      c.fillStyle = "#00d4ff";
      c.strokeStyle = "#000";
      c.lineWidth = 1;
      c.fill();
      c.stroke();
    }
    if (this.selected && this.selected[2] === this.z) {
      const [px, py] = this.screen(this.selected[0], this.selected[1]);
      c.strokeStyle = "#ff2d95";
      c.lineWidth = Math.max(2, this.scale / 6);
      c.strokeRect(px - this.scale / 2, py - this.scale / 2, this.scale, this.scale);
    }
  }

  // What the tile at (x, y, z) is, in words.
  describe(x, y, z = this.z) {
    const tile = look(this.area, this.overrides, x, y, z);
    if (!tile) return "no tile";
    const from = tile.shape >= 0 ? `Shape ${tile.shape + 1}` : "the Area";
    return `${this.sectorTitles[tile.sector] ?? tile.sector}, from ${from}` + (tile.override >= 0 ? ", overridden" : "");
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
      down = { px, py, cx: this.cx, cy: this.cy, moved: false };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      const [px, py] = where(e);
      if (down) {
        if (Math.abs(px - down.px) + Math.abs(py - down.py) > 4) down.moved = true;
        if (down.moved) {
          this.cx = down.cx - (px - down.px) / this.scale;
          this.cy = down.cy + (py - down.py) / this.scale;
          this.draw();
        }
      }
      if (!this.area) return;
      const [x, y] = this.tileAt(px, py);
      this.status.textContent = `${x}, ${y}, ${this.z}: ${this.describe(x, y)}`;
    });
    c.addEventListener("pointerup", (e) => {
      const [px, py] = where(e);
      if (down && !down.moved && this.area) {
        const [x, y] = this.tileAt(px, py);
        this.select([x, y, this.z]);
        this.onPick?.(x, y, this.z);
      }
      down = null;
    });
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom(e.deltaY < 0 ? 1.25 : 0.8, ...where(e));
    }, { passive: false });
  }
}
