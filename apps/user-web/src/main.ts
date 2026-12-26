import './polyfills'
import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
import './styles/windows-dark/index.css'
import './styles/nonWindowsDarkSurfaces.css'
import './styles/reactor-theme.css'
import './styles/dark-web-fixes.css'
import './styles/design-tokens.css'
import './styles/personal-preferences.css'
import './styles/resource-lists.css'
import { isWindowsPlatform } from './platform/windowsPlatform'
import { initPersonalPreferences } from './composables/usePersonalPreferences'

document.documentElement.classList.toggle('platform-windows', isWindowsPlatform(navigator))

const storedThemeMode = localStorage.getItem('askai.theme-mode') || 'system'
const startsDark = storedThemeMode === 'dark'
  || (storedThemeMode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
document.documentElement.classList.toggle('theme-dark', startsDark)
document.documentElement.style.colorScheme = startsDark ? 'dark' : 'light'
initPersonalPreferences()

createApp(App).mount('#app')
