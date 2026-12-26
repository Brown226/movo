import { defineAsyncComponent } from 'vue'
import LoginModal from '../../components/LoginModal.vue'
import type { ProductUiExtension } from '../contracts'

const engineeringProductUi: ProductUiExtension = {
  extensionId: 'huashu.engineering',
  loginModal: LoginModal,
  sidebarActions: defineAsyncComponent(() => import('../../components/engineering/EngineeringSidebarAction.vue')),
  inboxPage: defineAsyncComponent(() => import('../../components/engineering/EngineeringWorkbenchPage.vue')),
}

export default engineeringProductUi
