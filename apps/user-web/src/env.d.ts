/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_DESKTOP_EDITION?: 'engineering' | 'standard'
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
