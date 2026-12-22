<!--
Every picture here is generated: see scripts/. The city is redrawn daily by .github/workflows/city.yml.

Keep the wide light source first. When a visitor forces the light theme, GitHub drops the width condition from
every light source, so the first one wins at any size.
-->
<picture>
  <source media="(min-width: 601px) and (prefers-color-scheme: light)" srcset="./assets/hero-light.svg">
  <source media="(max-width: 600px) and (prefers-color-scheme: light)" srcset="./assets/hero-mobile-light.svg">
  <source media="(max-width: 600px)" srcset="./assets/hero-mobile-dark.svg">
  <img alt="A voxel desk on a floating island. An old computer writes code by itself and projects a rotating cube. antoinerg05, full-stack developer, building with agents." src="./assets/hero-dark.svg" width="100%">
</picture>

I build products from the database to the last pixel, with several coding agents working in parallel. Each one gets its own git worktree. I set the direction, review what comes back and keep what holds up.

### PlayRight

<a href="https://github.com/karibew/Playright">
<picture>
  <source media="(min-width: 601px) and (prefers-color-scheme: light)" srcset="./assets/playright-light.svg">
  <source media="(max-width: 600px) and (prefers-color-scheme: light)" srcset="./assets/playright-mobile-light.svg">
  <source media="(max-width: 600px)" srcset="./assets/playright-mobile-dark.svg">
  <img alt="Memory for 15 browser sessions, one block per 50 MB. Playwright: about 7,800 MB. PlayRight: 348.3 MB, 22 times less." src="./assets/playright-dark.svg" width="100%">
</picture>
</a>

Run fifteen agents and you get fifteen browsers. **[PlayRight](https://github.com/karibew/Playright)** gives them one: an open source browser runtime and end-to-end test runner, written in Rust. I build it with the team at Karibew. The Playwright figure is an estimate. Details are in the [benchmarks](https://github.com/karibew/Playright#benchmarks).

### The last year, as a city

<picture>
  <source media="(min-width: 601px) and (prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/antoinerg05/antoinerg05/city/city-light.svg">
  <source media="(max-width: 600px) and (prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/antoinerg05/antoinerg05/city/city-mobile-light.svg">
  <source media="(max-width: 600px)" srcset="https://raw.githubusercontent.com/antoinerg05/antoinerg05/city/city-mobile-dark.svg">
  <img alt="My contribution graph as a voxel city: one building per day, taller on busier days." src="https://raw.githubusercontent.com/antoinerg05/antoinerg05/city/city-dark.svg" width="100%">
</picture>

Busy days are towers, days off are parks, and the crane is on today.

Most of what those buildings hold is private: CRMs, health platforms and internal tools.

<sub>This page is plain Python writing SVG. No bitmaps, no JavaScript, no dependencies: <a href="./scripts">scripts/</a>.</sub>
