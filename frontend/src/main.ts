import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import './styles.css'

import HostOrder from './views/HostOrder.vue'
import ChefPrep from './views/ChefPrep.vue'
import ServingBoard from './views/ServingBoard.vue'
import ProgressBoard from './views/ProgressBoard.vue'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/order' },
    { path: '/order', component: HostOrder, name: 'order' },
    { path: '/chef', component: ChefPrep, name: 'chef' },
    { path: '/serve', component: ServingBoard, name: 'serve' },
    { path: '/progress', component: ProgressBoard, name: 'progress' },
  ],
})

createApp(App).use(router).mount('#app')
