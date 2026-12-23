import assert from 'node:assert/strict'
import test from 'node:test'
import type { PortalCatalog } from '../src/api/appPortal'
import { filterPortalCatalog } from '../src/components/portal/portalCatalog'
import { resolveViewFromPath } from '../src/composables/useAppNavigation'

function makeCatalog(): PortalCatalog {
  return {
    categories: [
      {
        id: 'c1',
        name: '通用',
        apps: [
          { id: 'a1', categoryId: 'c1', name: '流程审批助手', description: '报销与审批', icon: 'apps', iconUrl: '', iconColor: '', url: 'https://a.local', openMode: 'iframe', displayOrder: 1, tags: ['OA'] },
          { id: 'a2', categoryId: 'c1', name: '工艺问答', description: '核电工艺查询', icon: 'apps', iconUrl: '', iconColor: '', url: 'https://b.local', openMode: 'window', displayOrder: 2, tags: ['核电'] },
        ],
      },
      {
        id: 'c2',
        name: '设计管理',
        apps: [
          { id: 'a3', categoryId: 'c2', name: '图纸规范', description: '制图标准查询', icon: 'apps', iconUrl: '', iconColor: '', url: 'https://c.local', openMode: 'iframe', displayOrder: 1, tags: ['图纸'] },
        ],
      },
      { id: 'c-empty', name: '空分类', apps: [] },
    ],
    totalApps: 3,
  }
}

test('filterPortalCatalog drops empty categories and returns original apps for blank keyword', () => {
  const filtered = filterPortalCatalog(makeCatalog(), '   ')
  assert.deepEqual(filtered.categories.map(c => c.id), ['c1', 'c2'])
  assert.equal(filtered.totalApps, 3)
})

test('filterPortalCatalog matches name, description and tags case-insensitively', () => {
  const catalog = makeCatalog()

  const byTag = filterPortalCatalog(catalog, 'oa')
  assert.deepEqual(byTag.categories.map(c => c.id), ['c1'])
  assert.deepEqual(byTag.categories[0].apps.map(a => a.id), ['a1'])
  assert.equal(byTag.totalApps, 1)

  const byDesc = filterPortalCatalog(catalog, '核电工艺')
  assert.deepEqual(byDesc.categories[0].apps.map(a => a.id), ['a2'])

  const multi = filterPortalCatalog(catalog, '助')
  assert.equal(multi.totalApps, 1)
})

test('filterPortalCatalog omits categories with no matching apps and does not mutate input', () => {
  const catalog = makeCatalog()
  const filtered = filterPortalCatalog(catalog, '图纸')
  assert.deepEqual(filtered.categories.map(c => c.id), ['c2'])
  assert.equal(filtered.totalApps, 1)
  assert.equal(catalog.categories[1].apps.length, 1)
  assert.equal(catalog.totalApps, 3)

  const none = filterPortalCatalog(catalog, '不存在的词xyz')
  assert.deepEqual(none, { categories: [], totalApps: 0 })
})

test('resolveViewFromPath resolves /portal route', () => {
  assert.equal(resolveViewFromPath('/portal'), 'portal')
  assert.equal(resolveViewFromPath('/portal/'), 'portal')
})
