import { existsSync } from "node:fs";
import { resolve } from "node:path";
import type { APIRoute, GetStaticPaths } from "astro";
import { generateOpenGraphImage, type OGImageOptions } from "astro-og-canvas";
import type { FontConfig } from "node_modules/astro-og-canvas/dist/types";
import sharp from "sharp";
import { getEnabledProjects } from "~/lib/projects";

// astro-og-canvas reads fonts relative to the working directory and silently
// falls back to its default font (or hangs) if one can't be read, so resolve
// them from the project root and fail the build if any are missing.
const fonts = [
  "src/assets/fonts/graphik/Graphik-Regular.woff",
  "src/assets/fonts/graphik/Graphik-Medium.woff",
].map((font) => resolve(process.cwd(), font));

for (const font of fonts) {
  if (!existsSync(font)) {
    throw new Error(`Missing Open Graph font: ${font}`);
  }
}

const PADDING = 100;
const TITLE_SIZE = 70;
const LOGO_WIDTH = 200;
// jslogo.png is 512x158
const LOGO_BOTTOM = PADDING + Math.round((LOGO_WIDTH / 512) * 158);
// The space left below a two-line title with a two-line description
const MIN_BOTTOM_MARGIN = 80;

const titleFont: FontConfig = {
  color: [0, 0, 0],
  families: ["Graphik"],
  weight: "Medium",
  size: TITLE_SIZE,
  lineHeight: 1.1,
};

const descriptionFont: FontConfig = {
  color: [0, 0, 0],
  families: ["Graphik"],
  weight: "Normal",
};

// The project icon, drawn inline before the title like on the site: 0.85em
// square, 0.3em from the title, centred on the first line's capitals
const ICON_SIZE = Math.round(TITLE_SIZE * 0.85);
// Gap between the icon's visible right edge and the first letter
const ICON_GAP = Math.round(TITLE_SIZE * 0.5);
const HAIR_SPACE = "\u200A";
const ICON_RADIUS = Math.round(ICON_SIZE * 0.22);

const iconPath = (id: string) => {
  const path = resolve(process.cwd(), `src/assets/project-icons/${id}.png`);
  return existsSync(path) ? path : undefined;
};

const imageOptions = (title: string, description: string): OGImageOptions => ({
  title,
  description,
  logo: {
    path: "./src/assets/images/jslogo.png",
    size: [LOGO_WIDTH],
  },
  bgGradient: [[255, 255, 255]],
  fonts,
  padding: PADDING,
  font: {
    title: titleFont,
    description: descriptionFont,
  },
});

// generateOpenGraphImage returns a Buffer, though it's typed as BodyInit
const render = async (title: string, description: string) =>
  (await generateOpenGraphImage(imageOptions(title, description))) as Buffer;

/**
 * astro-og-canvas can't put an image inside text, so the title is rendered
 * with leading spaces to leave room, then the icon is composited into the gap.
 * Where the gap ends up depends on the fonts and on how the text wraps, so read
 * it back from the rendered image: the first letter's left edge, top (cap
 * height) and bottom (baseline).
 */
const findFirstLetter = async (png: Buffer) => {
  const { data, info } = await sharp(png)
    .greyscale()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const ink = (x: number, y: number) => data[y * info.width + x] < 128;

  // The title starts below the logo; scan from there for the first inked row
  const left = PADDING;
  const right = info.width - PADDING;

  let top = -1;
  for (let y = LOGO_BOTTOM + 1; y < info.height && top < 0; y++) {
    for (let x = left; x < right; x++) {
      if (ink(x, y)) {
        top = y;
        break;
      }
    }
  }
  if (top < 0) return undefined;

  // Leftmost inked column on the first line is the first letter's edge
  const lineBottom = top + TITLE_SIZE;
  let x0 = -1;
  for (let x = left; x < right && x0 < 0; x++) {
    for (let y = top; y < lineBottom; y++) {
      if (ink(x, y)) {
        x0 = x;
        break;
      }
    }
  }

  // Within that letter, its own top and bottom give cap height and baseline
  // (titles start with a capital, which has no descender). Scan most of the
  // letter's width, not just its left edge: an "A" only reaches cap height
  // at its apex, in the middle.
  let capTop = -1;
  let baseline = -1;
  for (let y = top; y < lineBottom; y++) {
    for (let x = x0; x < x0 + Math.round(TITLE_SIZE * 0.45); x++) {
      if (ink(x, y)) {
        if (capTop < 0) capTop = y;
        baseline = y;
      }
    }
  }

  return { x0, capTop, baseline };
};

const roundedIcon = async (path: string) => {
  const mask = Buffer.from(
    `<svg width="${ICON_SIZE}" height="${ICON_SIZE}"><rect width="${ICON_SIZE}" height="${ICON_SIZE}" rx="${ICON_RADIUS}" ry="${ICON_RADIUS}"/></svg>`
  );
  return sharp(path)
    .resize(ICON_SIZE, ICON_SIZE, {
      fit: "contain",
      background: { r: 0, g: 0, b: 0, alpha: 0 },
    })
    .composite([{ input: mask, blend: "dest-in" }])
    .png()
    .toBuffer();
};

// Left and right edges of the icon's visible (non-transparent) pixels, so the
// gap to the title can be measured from what you see, not the icon's box
const visibleEdges = async (png: Buffer) => {
  const { data, info } = await sharp(png)
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });
  let left = info.width;
  let right = -1;
  for (let y = 0; y < info.height; y++) {
    for (let x = 0; x < info.width; x++) {
      if (data[(y * info.width + x) * 4 + 3] > 40) {
        left = Math.min(left, x);
        right = Math.max(right, x);
      }
    }
  }
  return right < 0 ? { left: 0, right: info.width - 1 } : { left, right };
};

const renderWithIcon = async (
  title: string,
  description: string,
  icon: string
) => {
  const iconPng = await roundedIcon(icon);
  const edges = await visibleEdges(iconPng);

  const noIndent = await findFirstLetter(await render(title, description));
  if (!noIndent) return render(title, description);

  // Measure how wide a hair space is, so the title can be indented in small steps
  const probeCount = 12;
  const probe = await findFirstLetter(
    await render(HAIR_SPACE.repeat(probeCount) + title, description)
  );
  const step = probe ? (probe.x0 - noIndent.x0) / probeCount : 0;
  const pad = step > 0 ? HAIR_SPACE : " ";
  const padWidth = step > 0 ? step : TITLE_SIZE * 0.25;

  // The icon's visible left edge lines up with the title and description;
  // its visible right edge sits ICON_GAP from the first letter
  const indent = edges.right - edges.left + 1 + ICON_GAP;
  const png = await render(
    pad.repeat(Math.round(indent / padWidth)) + title,
    description
  );
  const letter = await findFirstLetter(png);
  if (!letter) return png;

  const capMiddle = (letter.capTop + letter.baseline) / 2;
  return sharp(png)
    .composite([
      {
        input: iconPng,
        // Keep the gap exact: any rounding in the indent moves the icon, not the gap
        left: letter.x0 - ICON_GAP - edges.right - 1,
        top: Math.round(capMiddle - ICON_SIZE / 2),
      },
    ])
    .png()
    .toBuffer();
};

/**
 * astro-og-canvas keeps the text a fixed distance below the logo, so a long
 * title and description run into the bottom margin. Move the text up when that
 * happens, which narrows the gap under the logo instead.
 */
const keepBottomMargin = async (png: Buffer) => {
  const { data, info } = await sharp(png)
    .greyscale()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const { width, height } = info;
  const lastInk = data.findLastIndex((value) => value < 128);
  const textBottom = Math.floor(lastInk / width) + 1;
  const lift = textBottom - (height - MIN_BOTTOM_MARGIN);
  if (lift <= 0) return png;

  const textTop = LOGO_BOTTOM + lift + 1;
  const text = await sharp(png)
    .extract({ left: 0, top: textTop, width, height: height - textTop })
    .extend({ bottom: lift, background: "#fff" })
    .toBuffer();
  return sharp(png)
    .composite([{ input: text, left: 0, top: textTop - lift }])
    .png()
    .toBuffer();
};

const projects = await getEnabledProjects();

// Served at /open-graph/projects/<id>.png
export const getStaticPaths = (() =>
  projects.map(({ id, data }) => ({
    params: { route: `projects/${id}.png` },
    props: {
      title: data.title,
      description: data.subtitle,
      icon: iconPath(id),
    },
  }))) satisfies GetStaticPaths;

export const GET: APIRoute = async ({ props }) => {
  const { title, description, icon } = props as {
    title: string;
    description: string;
    icon?: string;
  };
  const png = icon
    ? await renderWithIcon(title, description, icon)
    : await render(title, description);
  return new Response(new Uint8Array(await keepBottomMargin(png)), {
    headers: { "Content-Type": "image/png" },
  });
};
