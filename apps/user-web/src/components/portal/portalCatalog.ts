import type { PortalCatalog, PortalVisibleCategory } from '../../api/appPortal'

/** Filter portal categories by keyword across app name, description and tags. */
export function filterPortalCatalog(catalog: PortalCatalog, keyword: string): PortalCatalog {
  const term = String(keyword || '').trim().toLowerCase()
  if (!term) {
    return {
      categories: catalog.categories.filter(category => (category.apps || []).length > 0),
      totalApps: catalog.categories.reduce((sum, category) => sum + (category.apps || []).length, 0),
    }
  }

  const categories: PortalVisibleCategory[] = []
  let totalApps = 0
  for (const category of catalog.categories) {
    const apps = (category.apps || []).filter((app) => {
      const haystack = [app.name, app.description, ...(app.tags || [])]
      return haystack.some(field => String(field || '').toLowerCase().includes(term))
    })
    if (apps.length > 0) {
      categories.push({ ...category, apps })
      totalApps += apps.length
    }
  }
  return { categories, totalApps }
}
