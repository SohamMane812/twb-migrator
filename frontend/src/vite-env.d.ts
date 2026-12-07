/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

// Natural Earth 1:110m country shapes (public domain) shipped by the world-atlas package.
// Typed loosely on purpose: the file is ~100 KB and only its TopoJSON structure is used.
declare module 'world-atlas/countries-110m.json' {
  const topology: unknown
  export default topology
}
