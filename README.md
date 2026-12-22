# My Portfolio

The source of [stuible.com](https://stuible.com), built with
[Astro](https://astro.build), Vue islands and MDX.

## Getting started

You need the Node version in `.nvmrc` (24).

```sh
nvm use
npm install
cp .env.example .env
npm run dev
```

The site runs at `http://localhost:4321`. Everything in `.env` is optional for
local development except `SITE_URL`, which canonical links and share images use.

## Commands

| Command                                 | Action                                               |
| :-------------------------------------- | :--------------------------------------------------- |
| `npm run dev`                           | Start the dev server at `localhost:4321`             |
| `npm run build`                         | Build the production site to `./dist/`               |
| `npm run preview`                       | Preview the build locally                            |
| `npm run generate:story <project-slug>` | Make Instagram story images in `dist/social-stories` |
| `npx astro check`                       | Check types                                          |
| `npx prettier --write .`                | Format the code                                      |

`npm run build` clears `dist/`, so generate story images after building.

## Project structure

```
├── design/              FigCraft mockups
├── public/              Files served as they are, such as the favicon and og.png
├── scripts/             The story image generator
└── src/
    ├── assets/          Fonts, icons, images and shared SCSS
    ├── components/
    ├── composables/     Vue composables
    ├── content/         The site's content (see below)
    ├── layouts/
    ├── lib/             Data fetching and helpers
    ├── pages/
    └── content.config.ts   The fields each type of content can have
```

## Content

| Location                     | What it is                                                       |
| :--------------------------- | :--------------------------------------------------------------- |
| `src/content/pages/home.md`  | Homepage text, the “On my mind” thought and the projects to show |
| `src/content/projects/`      | One case study per file, published at `/project/<file name>`     |
| `src/content/categories/`    | The skills list, which project `tags` refer to by `slug`         |
| `src/content/project-lists/` | Custom selections to send to clients, at `/projects/<file name>` |

- **Hiding a project:** set `enabled: false` in its frontmatter. It gets no page
  or share image, and the build fails if the homepage or a project list still
  includes it.
- **Project lists are public:** they're hidden from search engines, but anyone
  with the link can open one.
- **Share images** are made at build time by `src/pages/open-graph/[...route].ts`.

## Styles

`variables.scss`, `breakpoints.scss` and `mixins.scss` in `src/assets/scss` are
available in every component's `<style lang="scss">` without importing them.
They're added to every style block, so they mustn't contain CSS rules of their
own. Shared classes go in `design-system.scss`, which is loaded once.

## Homepage “right now” section

The homepage shows my most recent public commit, found at build time with
GitHub’s commit search (`author:<owner>`, set by `githubOwner` in
`src/components/home/Now.astro`). That covers every public repository I commit
to, including client and organisation ones. The “On my mind” text is `thought`
in `src/content/pages/home.md`. An optional `GITHUB_TOKEN` raises GitHub’s rate
limit.

The music card reads the three most recently added tracks from a Spotify
playlist. Copy `.env.example` to `.env`, then provide `SPOTIFY_CLIENT_ID`,
`SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REFRESH_TOKEN`, and `SPOTIFY_PLAYLIST_ID`.
The refresh token must belong to the playlist owner or a collaborator and have
the `playlist-read-private` scope. These values are server-only and must also be
configured in the deployment environment.

If Spotify is unavailable or returns no tracks, the build reuses the last
successful track list, kept in Astro's cache directory
(`node_modules/.astro/now/`), which persists between Netlify builds. With no
saved list or missing credentials, the site still builds and shows a quiet empty
state.
