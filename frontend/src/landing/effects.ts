// What each mood's chords look like on the landing page's keyboard: specks drawn
// on a canvas over the keys, how fast the chords come, and a small move of the
// keys themselves. Nothing here makes a sound.

import type { Mode } from "../api.ts";

type Shape =
  | "glow" // a soft round light
  | "bubble" // a small ring that floats and sways
  | "star" // a four-pointed sparkle
  | "ray" // a beam of light rising from a key
  | "dust" // a speck
  | "ring" // a ring that opens out
  | "smoke" // a dark cloud
  | "wisp" // a wide, thin band of fog
  | "bolt" // a jagged line, like a crack of lightning
  | "streak" // a flat flare of light that sweeps across
  | "ember" // a small spark that flickers as it rises
  | "scan"; // a line across the whole keyboard, like a bad tape

/** One speck of an effect. Positions are in CSS px from the canvas's top left,
 * speeds in px per second, ages in seconds. */
export type Particle = {
  shape: Shape;
  x: number;
  y: number;
  vx: number;
  vy: number;
  age: number; // below 0 while it waits to appear
  life: number;
  size: number;
  seed: number; // 0 to 1: its own phase, so no two sway or flicker alike
  width?: number; // a ray's or a scan line's width
};

/** Where the chord was played, in canvas px: the middle of each sounding key,
 * the keys' top and bottom edges, one white key's width, and the canvas's width. */
export type Hit = {
  keys: number[];
  top: number;
  bottom: number;
  keyWidth: number;
  width: number;
};

/** A move of the keyboard, or of the chord's keys, as the Web Animations API
 * takes it. */
type Move = {
  on: "keyboard" | "chord";
  frames: Keyframe[];
  ms: number;
  easing?: string;
};

export type MoodEffect = {
  /** The specks for one chord. */
  burst: (hit: Hit) => Particle[];
  gravity: number; // px/s², downward; below 0 floats up
  drag: number; // the share of its speed a speck keeps each second
  every: [number, number]; // ms from one chord to the next: at least, at most
  move?: Move;
};

const rand = (low: number, high: number) => low + Math.random() * (high - low);

/** `count` specks for each key, made by `make` from the key's middle. */
const perKey = (hit: Hit, count: number, make: (x: number) => Particle) =>
  hit.keys.flatMap((x) => Array.from({ length: count }, () => make(x)));

const speck = (shape: Shape, fields: Partial<Particle>): Particle => ({
  shape,
  x: 0,
  y: 0,
  vx: 0,
  vy: 0,
  age: 0,
  life: 1,
  size: 4,
  seed: Math.random(),
  ...fields,
});

export const EFFECTS: Record<Mode, MoodEffect> = {
  // Soft lights bloom on the keys and drift up, with bubbles.
  dreamy: {
    every: [1800, 3000],
    gravity: 0,
    drag: 0.7,
    burst: (hit) => [
      ...perKey(hit, 1, (x) =>
        speck("glow", {
          x,
          y: hit.top + rand(20, 60),
          vx: rand(-8, 8),
          vy: rand(-34, -18),
          life: rand(2.6, 3.4),
          size: rand(80, 120),
        }),
      ),
      ...perKey(hit, 6, (x) =>
        speck("bubble", {
          x: x + rand(-16, 16),
          y: hit.top + rand(0, 40),
          vy: rand(-90, -45),
          life: rand(2, 3.2),
          size: rand(4, 10),
        }),
      ),
    ],
    move: {
      on: "chord",
      frames: [{ filter: "brightness(1.2)" }, { filter: "brightness(1)" }],
      ms: 1600,
      easing: "ease-out",
    },
  },

  // A flash on each key, then sparks burst up and fall back.
  bright: {
    every: [900, 1600],
    gravity: 420,
    drag: 0.4,
    burst: (hit) => [
      ...perKey(hit, 1, (x) =>
        speck("glow", { x, y: hit.top + 30, life: 0.45, size: 70 }),
      ),
      ...perKey(hit, 12, (x) =>
        speck("star", {
          x: x + rand(-6, 6),
          y: hit.top + rand(0, 20),
          vx: rand(-160, 160),
          vy: rand(-430, -220),
          life: rand(0.9, 1.4),
          size: rand(8, 16),
        }),
      ),
    ],
    move: {
      on: "chord",
      frames: [{ filter: "brightness(1.5)" }, { filter: "brightness(1)" }],
      ms: 320,
    },
  },

  // Beams of light rise through the keys; the keys lift a little.
  hopeful: {
    every: [1300, 2200],
    gravity: 0,
    drag: 0.8,
    burst: (hit) => [
      ...perKey(hit, 1, (x) =>
        speck("ray", {
          x,
          y: hit.bottom,
          life: rand(1.4, 1.9),
          size: hit.bottom - hit.top + rand(130, 170),
          width: hit.keyWidth * 0.9,
        }),
      ),
      ...perKey(hit, 4, (x) =>
        speck("ember", {
          x: x + rand(-12, 12),
          y: hit.top - rand(0, 30),
          vy: rand(-110, -60),
          life: rand(1.4, 2.2),
          size: rand(2, 3.5),
        }),
      ),
    ],
    move: {
      on: "chord",
      frames: [
        { translate: "0 0" },
        { translate: "0 -4px" },
        { translate: "0 0" },
      ],
      ms: 700,
      easing: "ease-out",
    },
  },

  // Dust drifts off the keys, lines roll across them, and the picture wobbles
  // like an old tape.
  lofi: {
    every: [1500, 2400],
    gravity: 30,
    drag: 0.5,
    burst: (hit) => [
      ...perKey(hit, 14, (x) =>
        speck("dust", {
          x: x + rand(-16, 16),
          y: hit.top + rand(-4, 30),
          vx: rand(-40, 40),
          vy: rand(-90, -20),
          life: rand(1.4, 2.4),
          size: rand(2, 3.5),
        }),
      ),
      ...Array.from({ length: 4 }, () =>
        speck("scan", {
          y: rand(hit.top, hit.bottom),
          vy: rand(-40, 40),
          life: rand(0.3, 0.6),
          size: rand(1, 3),
          width: hit.width,
        }),
      ),
    ],
    move: {
      on: "keyboard",
      frames: [
        { translate: "0 0", filter: "none" },
        { translate: "2px 0", filter: "sepia(0.6) saturate(1.4)" },
        { translate: "-2px 0", filter: "sepia(0.3) blur(0.5px)" },
        { translate: "0 0", filter: "none" },
      ],
      ms: 460,
    },
  },

  // Rings pop open one key after another, and the keys bounce.
  jazzy: {
    every: [700, 1500],
    gravity: 0,
    drag: 0.5,
    burst: (hit) =>
      hit.keys.flatMap((x, i) => [
        speck("ring", {
          x,
          y: hit.top - 10,
          age: -i * 0.08, // one after another, like a walking bass
          life: 0.8,
          size: rand(40, 60),
        }),
        speck("ring", {
          x,
          y: hit.top - 10,
          age: -i * 0.08 - 0.14, // and a small echo
          life: 0.7,
          size: rand(20, 30),
        }),
      ]),
    move: {
      on: "chord",
      frames: [
        { translate: "0 0" },
        { translate: "0 7px" },
        { translate: "0 0" },
      ],
      ms: 380,
      easing: "cubic-bezier(0.3, 1.6, 0.5, 1)",
    },
  },

  // Dark smoke rolls up from the keys, and the keyboard dims.
  dark: {
    every: [2000, 3200],
    gravity: 0,
    drag: 0.7,
    burst: (hit) =>
      perKey(hit, 3, (x) =>
        speck("smoke", {
          x: x + rand(-14, 14),
          y: hit.top + rand(10, 50),
          vx: rand(-18, 18),
          vy: rand(-34, -14),
          life: rand(2.6, 3.6),
          size: rand(60, 100),
        }),
      ),
    move: {
      on: "keyboard",
      frames: [{ filter: "brightness(0.7)" }, { filter: "brightness(1)" }],
      ms: 1600,
      easing: "ease-out",
    },
  },

  // Fog drifts along the keys, and small lights wander off them.
  mysterious: {
    every: [1800, 3000],
    gravity: 0,
    drag: 0.9,
    burst: (hit) => [
      ...Array.from({ length: 4 }, () =>
        speck("wisp", {
          x: rand(0.05, 0.95) * hit.width,
          y: rand(hit.top - 60, hit.top + 60),
          vx: rand(-30, 30),
          life: rand(3, 4),
          size: rand(70, 110),
        }),
      ),
      ...perKey(hit, 4, (x) =>
        speck("ember", {
          x: x + rand(-10, 10),
          y: hit.top + rand(-10, 20),
          vx: rand(-34, 34),
          vy: rand(-44, -14),
          life: rand(2.5, 3.5),
          size: rand(2, 3.5),
        }),
      ),
    ],
    move: {
      on: "chord",
      frames: [{ opacity: 1 }, { opacity: 0.5 }, { opacity: 1 }],
      ms: 1200,
    },
  },

  // Cracks of light jump from the keys, they flash, and the keyboard shakes.
  tense: {
    every: [600, 1200],
    gravity: 0,
    drag: 0.3,
    burst: (hit) => [
      ...perKey(hit, 1, (x) =>
        speck("glow", { x, y: hit.top + 20, life: 0.3, size: 60 }),
      ),
      ...perKey(hit, 2, (x) =>
        speck("bolt", {
          x: x + rand(-6, 6),
          y: hit.top + rand(0, 30),
          life: rand(0.35, 0.55),
          size: rand(120, 200),
        }),
      ),
      ...perKey(hit, 4, (x) =>
        speck("dust", {
          x,
          y: hit.top,
          vx: rand(-200, 200),
          vy: rand(-240, -80),
          life: 0.45,
          size: 3,
        }),
      ),
    ],
    move: {
      on: "keyboard",
      frames: [
        { translate: "0 0" },
        { translate: "-5px 0" },
        { translate: "5px 0" },
        { translate: "-4px 0" },
        { translate: "3px 0" },
        { translate: "0 0" },
      ],
      ms: 280,
    },
  },

  // A flare sweeps across the keyboard, big lights bloom, and sparks rise
  // slowly.
  cinematic: {
    every: [2200, 3400],
    gravity: -10,
    drag: 0.85,
    burst: (hit) => [
      speck("streak", {
        x: -0.2 * hit.width,
        y: hit.top + 40,
        vx: hit.width / 1.3,
        life: 1.6,
        size: hit.width * 0.35,
      }),
      ...perKey(hit, 1, (x) =>
        speck("glow", {
          x,
          y: hit.top + rand(20, 60),
          vy: rand(-14, -6),
          life: rand(2, 2.6),
          size: rand(110, 150),
        }),
      ),
      ...perKey(hit, 5, (x) =>
        speck("ember", {
          x: x + rand(-16, 16),
          y: hit.top - rand(0, 20),
          vx: rand(-12, 12),
          vy: rand(-60, -25),
          life: rand(2, 3),
          size: rand(2, 3.5),
        }),
      ),
    ],
    move: {
      on: "keyboard",
      frames: [{ scale: "1" }, { scale: "1.015" }, { scale: "1" }],
      ms: 1800,
      easing: "ease-in-out",
    },
  },
};

/** Moves a speck on by `dt` seconds. */
export function step(p: Particle, effect: MoodEffect, dt: number): void {
  p.age += dt;
  if (p.age < 0) return; // still waiting to appear
  const kept = effect.drag ** dt;
  p.vx *= kept;
  p.vy = p.vy * kept + effect.gravity * dt;
  p.x += p.vx * dt;
  p.y += p.vy * dt;
}

/** `ink` as a CSS colour with the given opacity. */
const tint = ([r, g, b]: number[], alpha: number) =>
  `rgb(${r} ${g} ${b} / ${Math.max(0, Math.min(1, alpha))})`;

/** Comes in over the first tenth of its life, then fades out. */
const envelope = (t: number) => Math.min(1, t / 0.1) * (1 - t);

/** Draws a speck in the mood's ink, `ink` being [red, green, blue]. */
export function draw(
  ctx: CanvasRenderingContext2D,
  p: Particle,
  ink: number[],
): void {
  if (p.age < 0) return;
  const t = p.age / p.life; // 0 when it appears, 1 when it is gone
  ctx.save();
  switch (p.shape) {
    case "glow":
    case "smoke": {
      // The smoke is the ink taken most of the way to black.
      const color = p.shape === "smoke" ? ink.map((c) => c * 0.3) : ink;
      const radius = p.size * (0.6 + 0.6 * t);
      const strength = p.shape === "smoke" ? 0.6 : 0.75;
      const light = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, radius);
      light.addColorStop(0, tint(color, strength * envelope(t)));
      light.addColorStop(1, tint(color, 0));
      ctx.fillStyle = light;
      ctx.fillRect(p.x - radius, p.y - radius, radius * 2, radius * 2);
      break;
    }
    case "bubble": {
      const sway = Math.sin(p.age * 2.5 + p.seed * 6) * 6;
      ctx.strokeStyle = tint(ink, 0.9 * envelope(t));
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(p.x + sway, p.y, p.size, 0, Math.PI * 2);
      ctx.stroke();
      break;
    }
    case "star": {
      const s = p.size * (1 - 0.6 * t);
      ctx.translate(p.x, p.y);
      ctx.rotate(p.seed * Math.PI + p.age * 3);
      ctx.fillStyle = tint(ink, 1 - t);
      ctx.beginPath();
      for (let i = 0; i < 8; i++) {
        const r = i % 2 === 0 ? s : s * 0.28; // a point, then the waist
        const angle = (i * Math.PI) / 4;
        ctx.lineTo(Math.cos(angle) * r, Math.sin(angle) * r);
      }
      ctx.closePath();
      ctx.fill();
      break;
    }
    case "ray": {
      const height = p.size * (1 - (1 - t) ** 3); // grows fast, then slows
      const width = p.width ?? 20;
      const beam = ctx.createLinearGradient(0, p.y, 0, p.y - height);
      beam.addColorStop(0, tint(ink, 0.7 * Math.sin(Math.PI * t)));
      beam.addColorStop(1, tint(ink, 0));
      ctx.fillStyle = beam;
      ctx.fillRect(p.x - width / 2, p.y - height, width, height);
      break;
    }
    case "dust":
      ctx.fillStyle = tint(ink, 0.9 * (1 - t));
      ctx.fillRect(p.x, p.y, p.size, p.size);
      break;
    case "scan":
      ctx.fillStyle = tint(ink, 0.55 * (1 - t));
      ctx.fillRect(0, p.y, p.width ?? 0, p.size);
      break;
    case "ring":
      ctx.strokeStyle = tint(ink, 1 - t);
      ctx.lineWidth = 1 + 4 * (1 - t);
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size * (1 - (1 - t) ** 3), 0, Math.PI * 2);
      ctx.stroke();
      break;
    case "wisp": {
      // A round fog, stretched three times as wide as it is tall.
      ctx.translate(p.x, p.y);
      ctx.scale(3, 1);
      const fog = ctx.createRadialGradient(0, 0, 0, 0, 0, p.size);
      fog.addColorStop(0, tint(ink, 0.4 * Math.sin(Math.PI * t)));
      fog.addColorStop(1, tint(ink, 0));
      ctx.fillStyle = fog;
      ctx.fillRect(-p.size, -p.size, p.size * 2, p.size * 2);
      break;
    }
    case "bolt": {
      // A new zigzag every frame, so the crack seems to flicker.
      ctx.strokeStyle = tint(ink, 1 - t);
      ctx.lineJoin = "bevel";
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
      for (let i = 1; i <= 6; i++) {
        ctx.lineTo(p.x + rand(-9, 9), p.y - (p.size * i) / 6);
      }
      ctx.lineWidth = 7; // a soft edge first, then the crack itself
      ctx.globalAlpha = 0.25;
      ctx.stroke();
      ctx.lineWidth = 3;
      ctx.globalAlpha = 1;
      ctx.stroke();
      break;
    }
    case "streak": {
      const glow = ctx.createLinearGradient(p.x - p.size, 0, p.x + p.size, 0);
      const strength = 0.85 * Math.sin(Math.PI * t);
      glow.addColorStop(0, tint(ink, 0));
      glow.addColorStop(0.5, tint(ink, strength));
      glow.addColorStop(1, tint(ink, 0));
      ctx.fillStyle = glow;
      ctx.fillRect(p.x - p.size, p.y - 8, p.size * 2, 16);
      break;
    }
    case "ember": {
      const flicker = 0.6 + 0.4 * Math.sin(p.age * 18 + p.seed * 10);
      ctx.fillStyle = tint(ink, flicker * envelope(t));
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
      ctx.fill();
      break;
    }
  }
  ctx.restore();
}
