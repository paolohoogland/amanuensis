const KEY = 'theme'
const { style } = document.documentElement

export function restoreTheme() {
  style.colorScheme = localStorage.getItem(KEY) ?? ''
}

export function toggleTheme() {
  const shown = style.colorScheme || systemTheme()
  const theme = shown === 'dark' ? 'light' : 'dark'
  localStorage.setItem(KEY, theme)
  style.colorScheme = theme
}

function systemTheme() {
  return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}
