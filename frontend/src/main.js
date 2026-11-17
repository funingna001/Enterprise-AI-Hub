import { createApp } from 'vue'
import App from './App.vue'
// 统一加载业务组件样式，组件本身仍在视图中按需导入。
import 'element-plus/dist/index.css'
import './style.css'

createApp(App).mount('#app')
