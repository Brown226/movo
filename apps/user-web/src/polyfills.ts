/**
 * Win7 / Chrome 109（及部分老 360 极速内核）兼容 polyfill 入口。
 * 必须在 `main.ts` 第一行引入（早于 Vue、路由与组件库初始化）。
 */
import 'core-js/modules/es.promise.with-resolvers'
import 'core-js/modules/es.promise.try'
import 'core-js/modules/es.array.at'
import 'core-js/modules/es.array.with'
import 'core-js/modules/es.object.has-own'
import 'core-js/modules/web.structured-clone'
import 'core-js/modules/web.url.parse'

import {
  installAbortSignalAnyPolyfill,
  installReadableStreamAsyncIteratorPolyfill,
} from './utils/legacyBrowserPolyfills'

installReadableStreamAsyncIteratorPolyfill(globalThis)
installAbortSignalAnyPolyfill(globalThis)
