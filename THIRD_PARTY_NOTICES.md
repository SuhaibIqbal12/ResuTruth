# Third-party notices and source availability

This repository's original application source is released under GNU AGPL version 3 (see LICENSE, SPDX `AGPL-3.0-only`). It is not represented as an MIT-licensed closed-source SaaS template. Original application copyright: 2026 ResuTruth contributors. Third-party code retains its own copyright and license.

- **PyMuPDF / MuPDF**: open-source AGPLv3 or a separately obtained Artifex commercial license. No commercial license is included or claimed. See [official licensing](https://pymupdf.io/licensing) and [PyMuPDF repository](https://github.com/pymupdf/PyMuPDF).
- **PDF.js (`pdfjs-dist`)**: Apache-2.0. Its worker, fonts, CMaps and WASM are copied by `frontend/scripts/pdf-assets.mjs` from the installed package. Keep upstream license/notice files with redistributed assets.
- **Next.js, React, TypeScript, Tailwind CSS, Supabase JS, FastAPI, Pydantic, HTTPX and other dependencies** retain their upstream licenses; install from the committed lockfiles and retain notices distributed in those packages.
- The serverless Chromium package used as an internal test-runtime workaround is not an application dependency or part of this source archive. CI uses standard Playwright browser installation.

When offering this application over a network under the open-source license, provide the complete corresponding source for the deployed version. Set `NEXT_PUBLIC_SOURCE_URL` to a publicly accessible repository/tag/commit containing that version and its build/setup instructions; the footer offers it to users. Cloud builds require this URL. Do not put authentication tokens in it. Check that the URL is public and actually matches your deployed release before launch.

If you want a proprietary deployment or a different distribution license, resolve the PyMuPDF/commercial-license and other third-party obligations first. This file is a dependency/license inventory, not legal advice or proof that every proposed commercial distribution has been reviewed.

The bundled AGPL text is the canonical SPDX `AGPL-3.0-only` license text, corresponding to GNU AGPL version 3. No licenses for third-party assets are overridden by this project's LICENSE.
