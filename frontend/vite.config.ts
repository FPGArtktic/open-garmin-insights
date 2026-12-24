import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import type { Plugin } from 'vite'
import { defineConfig } from 'vitest/config'

// The build writes straight into the Python package, which serves it as static files.
const outDir = fileURLToPath(new URL('../src/open_garmin_insights/static', import.meta.url))
const docs = fileURLToPath(new URL('../docs', import.meta.url))
const GUIDE_LANGUAGES = ['en', 'pl']
const GUIDE_FILE = /^[a-z0-9-]+\.md$/
const GUIDE_IMAGE = /images\/([A-Za-z0-9._-]+\.png)/g

/** The pictures the guide shows, and no others: the README's pictures need not ship twice. */
function guideImages(): string[] {
  const names = new Set<string>()
  for (const language of GUIDE_LANGUAGES) {
    const folder = join(docs, 'user', language)
    for (const file of readdirSync(folder).filter((name) => GUIDE_FILE.test(name))) {
      for (const match of readFileSync(join(folder, file), 'utf8').matchAll(GUIDE_IMAGE)) {
        if (match[1]) names.add(match[1])
      }
    }
  }
  return [...names].sort()
}

/**
 * The user guide, bundled with the application so the Help screen works offline and describes the
 * installed version. It is copied into the build beside the interface, so the wheel and the
 * one-file executable carry it the way they already carry the interface: as static files, found
 * through `importlib.resources` with the rest. The development server reads the same files from
 * `docs/` directly, so an edit to the guide shows without a build.
 */
function userGuide(): Plugin {
  return {
    name: 'ogi-user-guide',
    configureServer(server) {
      server.middlewares.use('/guide', (request, response, next) => {
        const path = (request.url ?? '').split('?')[0] ?? ''
        const chapter = /^\/(en|pl)\/([a-z0-9-]+\.md)$/.exec(path)
        const image = /^\/images\/([A-Za-z0-9._-]+\.png)$/.exec(path)
        const file =
          chapter?.[1] && chapter[2]
            ? join(docs, 'user', chapter[1], chapter[2])
            : image?.[1]
              ? join(docs, 'images', image[1])
              : null
        if (!file || !existsSync(file)) {
          response.statusCode = 404
          response.end()
          return
        }
        response.setHeader('Content-Type', chapter ? 'text/markdown; charset=utf-8' : 'image/png')
        response.end(readFileSync(file))
        void next
      })
    },
    closeBundle() {
      for (const language of GUIDE_LANGUAGES) {
        const from = join(docs, 'user', language)
        const to = join(outDir, 'guide', language)
        mkdirSync(to, { recursive: true })
        for (const file of readdirSync(from).filter((name) => GUIDE_FILE.test(name))) {
          copyFileSync(join(from, file), join(to, file))
        }
      }
      const images = join(outDir, 'guide', 'images')
      mkdirSync(images, { recursive: true })
      for (const name of guideImages()) copyFileSync(join(docs, 'images', name), join(images, name))
    },
  }
}

// The backend chooses its own port when the default is taken; override with OGI_PORT for dev.
const backend = `http://127.0.0.1:${process.env.OGI_PORT ?? 8777}`

/**
 * The licence of every library the interface ships, written beside it as `licenses/<name>.txt`.
 * Leaflet's BSD licence asks that its notice travel with every copy, and the build strips the
 * comment that carried it; the wheel and the one-file executable carry these files the way they
 * carry the interface. Read from `package.json`, so a new dependency cannot be forgotten.
 */
function thirdPartyLicences(): Plugin {
  const here = fileURLToPath(new URL('.', import.meta.url))
  return {
    name: 'ogi-third-party-licences',
    generateBundle() {
      const manifest = JSON.parse(readFileSync(join(here, 'package.json'), 'utf8')) as {
        dependencies?: Record<string, string>
      }
      for (const name of Object.keys(manifest.dependencies ?? {}).sort()) {
        const folder = join(here, 'node_modules', name)
        const file = readdirSync(folder).find((entry) => /^licen[cs]e(\.(md|txt))?$/i.test(entry))
        if (!file) throw new Error(`${name} ships no licence file; it cannot be bundled without one`)
        this.emitFile({
          type: 'asset',
          fileName: `licenses/${name}.txt`,
          source: readFileSync(join(folder, file), 'utf8'),
        })
      }
    },
  }
}

export default defineConfig({
  plugins: [svelte(), userGuide(), thirdPartyLicences()],
  build: {
    outDir,
    emptyOutDir: true,
    target: 'es2022',
    cssCodeSplit: false,
    sourcemap: false,
    reportCompressedSize: true,
    rollupOptions: {
      output: {
        // Stable, cacheable names. Fonts and assets keep a hash.
        assetFileNames: 'assets/[name]-[hash][extname]',
        chunkFileNames: 'assets/[name]-[hash].js',
        entryFileNames: 'assets/[name]-[hash].js',
      },
    },
  },
  server: {
    port: 5173,
    strictPort: false,
    // `changeOrigin: false` is load-bearing: the backend's guard (ADR 0029) compares a write's
    // Origin with its Host, and only an unchanged Host still matches this page's own origin.
    proxy: {
      '/api': { target: backend, changeOrigin: false },
      '/mcp': { target: backend, changeOrigin: false },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.test.ts'],
    setupFiles: ['./vitest-setup.ts'],
  },
})
