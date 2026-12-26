import 'core-js/modules/es.promise.with-resolvers';
import 'core-js/modules/es.promise.try';
import 'core-js/modules/es.array.at';
import 'core-js/modules/es.array.with';
import 'core-js/modules/es.object.has-own';
import 'core-js/modules/web.structured-clone';
import 'core-js/modules/web.url.parse';

import {
  installAbortSignalAnyPolyfill,
  installReadableStreamAsyncIteratorPolyfill,
} from './utils/legacyBrowserPolyfills';

installReadableStreamAsyncIteratorPolyfill(globalThis);
installAbortSignalAnyPolyfill(globalThis);
