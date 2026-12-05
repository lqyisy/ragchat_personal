// Vue 应用入口
// createApp 创建一个 Vue 应用实例，传入根组件 App.vue
// use(router) 注册路由，mount('#app') 把应用挂载到 index.html 里的 <div id="app">
import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import './style.css'

createApp(App).use(router).mount('#app')
