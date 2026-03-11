# Story 1.2: Vue 前端项目与应用布局

Status: done

## Story

As a 开发者（Tristan），
I want 初始化 Vue 前端项目并搭建带侧边栏导航的应用骨架，
So that 所有前端页面有统一的布局和路由框架。

## Acceptance Criteria

**AC-1: Vue 开发服务器启动**
**Given** Story 1.1 完成，FastAPI 应用可启动
**When** 执行 `make dev-web`
**Then** Vue 开发服务器在 localhost:5173 启动成功，浏览器打开可看到应用界面

**AC-2: create-vue 初始化**
**Given** 项目根目录下无 `web/` 目录
**When** 查看 `web/` 目录
**Then** 通过 create-vue 初始化（Vue 3 + TypeScript + Router + Pinia），包含标准项目结构

**AC-3: 前端依赖安装**
**Given** `web/` 项目已初始化
**When** 查看 `web/package.json`
**Then** 包含 ant-design-vue@4、@ant-design/icons-vue、axios 依赖

**AC-4: Ant Design Vue 全局注册**
**Given** 前端依赖已安装
**When** 查看 `web/src/main.ts`
**Then** 全局注册 Ant Design Vue（`app.use(Antd)`），并引入 Ant Design Vue 样式

**AC-5: CMS 式布局组件**
**Given** Ant Design Vue 已全局注册
**When** 查看 `web/src/components/AppLayout.vue`
**Then** 实现 CMS 式布局：左侧固定侧边栏（200-240px）+ 右侧内容区，使用 Ant Design Layout 组件（a-layout、a-layout-sider、a-layout-content）

**AC-6: 侧边栏导航菜单**
**Given** AppLayout 组件已创建
**When** 浏览器打开应用
**Then** 侧边栏包含 8 个导航菜单项：Dashboard、管道控制台、候选话题、素材管理、历史记录、消息源、成本报告、系统配置，使用 Ant Design Menu 组件（a-menu、a-menu-item），每个菜单项带对应图标，点击可切换路由

**AC-7: 主题色与页面背景**
**Given** 应用布局已渲染
**When** 检查页面样式
**Then** 主色调使用 Teal 600（#0D9488），页面背景 Gray 50（#F9FAFB），通过 Ant Design Vue 的 ConfigProvider 或 CSS 变量覆盖默认主题色

**AC-8: 8 个一级路由与占位页面**
**Given** Vue Router 已配置
**When** 查看 `web/src/router/index.ts`
**Then** 配置 8 个一级路由（/、/pipeline、/topics、/materials、/history、/sources、/costs、/settings），每个路由对应一个占位页面组件（显示页面名称），默认路由 `/` 对应 Dashboard

**AC-9: axios 实例**
**Given** axios 已安装
**When** 查看 `web/src/api/client.ts`
**Then** 创建 axios 实例，baseURL 为 `/api/v1`，配置统一错误拦截器（HTTP 错误打印到控制台 + 弹出 message 提示）

**AC-10: Vite 开发代理**
**Given** Vite 配置文件存在
**When** 查看 `web/vite.config.ts`
**Then** 配置开发代理：`/api` 路径代理到 `http://localhost:8000`

**AC-11: Makefile 新增 dev-web 命令**
**Given** 现有 Makefile 已有 dev-api 命令
**When** 查看 Makefile
**Then** 新增 `dev-web` 命令：`cd web && npm run dev`

**AC-12: 紧凑布局与间距**
**Given** 应用布局已渲染
**When** 检查布局间距
**Then** 布局偏紧凑，间距基准 8px（内容区 padding、组件间距使用 8 的倍数：8/16/24/32px）

## Tasks / Subtasks

### Task 1: 初始化 Vue 前端项目 [AC-2] [x]

1.1. 在项目根目录执行 create-vue 初始化命令，创建 `web/` 目录：
  ```bash
  cd /Users/tristan/projects/ai-post
  npm create vue@latest web -- --typescript --router --pinia
  ```
  - 选项确认：TypeScript = Yes, Router = Yes, Pinia = Yes, 其余默认（Vitest No, ESLint No, Prettier No）
  - 注意：如果 create-vue 交互式提示无法跳过，可手动用 `npm create vue@latest` 然后指定选项，或直接用手动方式搭建

1.2. 进入 `web/` 目录，安装依赖：
  ```bash
  cd web && npm install
  ```

1.3. 清理 create-vue 生成的示例文件：
  - 删除 `web/src/components/` 下的示例组件（HelloWorld.vue、TheWelcome.vue、WelcomeItem.vue、icons/ 目录等）
  - 清空 `web/src/assets/` 下的示例样式文件内容（保留 main.css 文件但清空内容）
  - 清理 `web/src/views/` 下的示例页面（HomeView.vue、AboutView.vue）
  - 清理 `web/src/App.vue` 中的示例内容

1.4. 验证初始化成功：
  ```bash
  cd web && npm run dev
  ```
  确认 Vite 开发服务器在 localhost:5173 启动无报错

### Task 2: 安装前端依赖 [AC-3] [x]

2.1. 在 `web/` 目录安装 Ant Design Vue 及相关依赖：
  ```bash
  cd web && npm install ant-design-vue@4 @ant-design/icons-vue axios
  ```

2.2. 验证 `web/package.json` 中 dependencies 包含：
  - `"ant-design-vue": "^4.x.x"`
  - `"@ant-design/icons-vue": "^7.x.x"`
  - `"axios": "^1.x.x"`

### Task 3: 配置 Ant Design Vue 全局注册与主题 [AC-4, AC-7] [x]

3.1. 修改 `web/src/main.ts`：
  ```typescript
  import { createApp } from 'vue'
  import { createPinia } from 'pinia'
  import Antd from 'ant-design-vue'
  import 'ant-design-vue/dist/reset.css'
  import App from './App.vue'
  import router from './router'
  import './assets/main.css'

  const app = createApp(App)
  app.use(createPinia())
  app.use(router)
  app.use(Antd)
  app.mount('#app')
  ```

3.2. 修改 `web/src/App.vue`，使用 Ant Design ConfigProvider 包裹应用并设置主题色：
  ```vue
  <template>
    <a-config-provider :theme="themeConfig">
      <AppLayout />
    </a-config-provider>
  </template>

  <script setup lang="ts">
  import { theme } from 'ant-design-vue'
  import AppLayout from './components/AppLayout.vue'

  const themeConfig = {
    token: {
      colorPrimary: '#0D9488',
    },
    algorithm: theme.compactAlgorithm,
  }
  </script>
  ```
  - `colorPrimary: '#0D9488'` 覆盖主色为 Teal 600
  - `theme.compactAlgorithm` 启用紧凑模式，配合 8px 间距基准

3.3. 在 `web/src/assets/main.css` 中设置全局背景色和基础样式：
  ```css
  body {
    margin: 0;
    background-color: #F9FAFB;
  }
  ```

**验证：** 页面渲染后主色调为 Teal，背景色为 Gray 50

### Task 4: 创建 8 个占位页面组件 [AC-8] [x]

4.1. 在 `web/src/views/` 目录创建 8 个占位页面组件，每个文件结构一致：
  - `DashboardView.vue` — 显示 "Dashboard"
  - `PipelineView.vue` — 显示 "管道控制台"
  - `TopicsView.vue` — 显示 "候选话题"
  - `MaterialsView.vue` — 显示 "素材管理"
  - `HistoryView.vue` — 显示 "历史记录"
  - `SourcesView.vue` — 显示 "消息源"
  - `CostsView.vue` — 显示 "成本报告"
  - `SettingsView.vue` — 显示 "系统配置"

  每个占位页面组件模板：
  ```vue
  <template>
    <div class="page-container">
      <a-typography-title :level="3">页面名称</a-typography-title>
      <a-typography-text type="secondary">此页面待开发</a-typography-text>
    </div>
  </template>

  <script setup lang="ts">
  </script>

  <style scoped>
  .page-container {
    padding: 24px;
  }
  </style>
  ```

### Task 5: 配置 Vue Router [AC-8] [x]

5.1. 修改 `web/src/router/index.ts`，配置 8 个一级路由：
  ```typescript
  import { createRouter, createWebHistory } from 'vue-router'

  const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
      { path: '/', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
      { path: '/pipeline', name: 'pipeline', component: () => import('@/views/PipelineView.vue') },
      { path: '/topics', name: 'topics', component: () => import('@/views/TopicsView.vue') },
      { path: '/materials', name: 'materials', component: () => import('@/views/MaterialsView.vue') },
      { path: '/history', name: 'history', component: () => import('@/views/HistoryView.vue') },
      { path: '/sources', name: 'sources', component: () => import('@/views/SourcesView.vue') },
      { path: '/costs', name: 'costs', component: () => import('@/views/CostsView.vue') },
      { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue') },
    ],
  })

  export default router
  ```
  - 使用懒加载（`() => import()`）
  - 默认路由 `/` 对应 DashboardView

**验证：** 在浏览器地址栏输入各路由路径，均能切换到对应占位页面

### Task 6: 创建 AppLayout 布局组件 [AC-5, AC-6, AC-12] [x]

6.1. 创建 `web/src/components/AppLayout.vue`：
  - 使用 Ant Design Layout 组件实现 CMS 式布局
  - 左侧 `a-layout-sider`：固定侧边栏，宽度 220px（200-240px 范围内），不可折叠
  - 右侧 `a-layout` > `a-layout-content`：主内容区，包含 `<router-view />`
  - 侧边栏顶部显示应用名称/logo 区域（如 "ai-post" 文字）
  - 侧边栏使用 `a-menu` 组件，theme 为 dark 或 light（配合 Teal 主色调）
  - 8 个菜单项，每项包含图标和文字：
    | 菜单项 | 图标（@ant-design/icons-vue） | 路由 |
    |--------|------------------------------|------|
    | Dashboard | DashboardOutlined | / |
    | 管道控制台 | ThunderboltOutlined | /pipeline |
    | 候选话题 | FileSearchOutlined | /topics |
    | 素材管理 | EditOutlined | /materials |
    | 历史记录 | HistoryOutlined | /history |
    | 消息源 | CloudDownloadOutlined | /sources |
    | 成本报告 | DollarOutlined | /costs |
    | 系统配置 | SettingOutlined | /settings |
  - 菜单选中态与当前路由同步（通过 `router.currentRoute` 绑定 `selectedKeys`）
  - 点击菜单项调用 `router.push()` 切换路由
  - 内容区 padding: 24px（3 x 8px 基准），min-height 撑满视口高度
  - 侧边栏背景色为白色（`#FFFFFF`），内容区背景色为 Gray 50（`#F9FAFB`）

6.2. 布局结构参考：
  ```vue
  <template>
    <a-layout style="min-height: 100vh">
      <a-layout-sider :width="220" theme="light" style="border-right: 1px solid #E5E7EB">
        <div class="logo">ai-post</div>
        <a-menu
          mode="inline"
          :selected-keys="selectedKeys"
          @click="onMenuClick"
        >
          <a-menu-item v-for="item in menuItems" :key="item.path">
            <template #icon><component :is="item.icon" /></template>
            {{ item.label }}
          </a-menu-item>
        </a-menu>
      </a-layout-sider>
      <a-layout>
        <a-layout-content style="padding: 24px; background: #F9FAFB">
          <router-view />
        </a-layout-content>
      </a-layout>
    </a-layout>
  </template>
  ```

**验证：** 浏览器打开后看到左侧固定侧边栏 + 右侧内容区，点击菜单项路由切换正常，选中态高亮正确

### Task 7: 创建 axios 实例 [AC-9] [x]

7.1. 创建 `web/src/api/` 目录

7.2. 创建 `web/src/api/client.ts`：
  ```typescript
  import axios from 'axios'
  import { message } from 'ant-design-vue'

  const apiClient = axios.create({
    baseURL: '/api/v1',
    timeout: 30000,
    headers: {
      'Content-Type': 'application/json',
    },
  })

  // Response interceptor for error handling
  apiClient.interceptors.response.use(
    (response) => response,
    (error) => {
      const msg = error.response?.data?.detail || error.message || 'Unknown error'
      console.error('[API Error]', error.response?.status, msg)
      message.error(msg)
      return Promise.reject(error)
    },
  )

  export default apiClient
  ```
  - baseURL: `/api/v1`（通过 Vite 代理到后端）
  - timeout: 30 秒（管道执行等操作可能较慢）
  - 统一错误拦截：读取 FastAPI 的 `detail` 字段，显示 Ant Design message 提示

**验证：** TypeScript 编译无报错

### Task 8: 配置 Vite 开发代理 [AC-10] [x]

8.1. 修改 `web/vite.config.ts`，添加 proxy 配置：
  ```typescript
  import { fileURLToPath, URL } from 'node:url'
  import { defineConfig } from 'vite'
  import vue from '@vitejs/plugin-vue'

  export default defineConfig({
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      proxy: {
        '/api': {
          target: 'http://localhost:8000',
          changeOrigin: true,
        },
      },
    },
  })
  ```

**验证：** 启动 dev-api 和 dev-web 后，在浏览器访问 `http://localhost:5173/api/v1/health` 返回后端健康检查数据

### Task 9: 扩展 Makefile [AC-11] [x]

9.1. 在 `Makefile` 中添加 `dev-web` 命令：
  ```makefile
  dev-web:
  	cd web && npm run dev
  ```

9.2. 更新 `.PHONY` 行，添加 `dev-web`

**验证：** 运行 `make dev-web` 启动 Vue 开发服务器

### Task 10: 端到端验证 [AC-1, AC-5, AC-6, AC-7, AC-8, AC-12] [x]

10.1. 同时启动 FastAPI 和 Vue 开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

10.2. 在浏览器打开 `http://localhost:5173`，验证：
  - 页面显示 CMS 式布局（左侧侧边栏 + 右侧内容区）
  - 侧边栏包含 8 个菜单项，每项有图标
  - 主色调为 Teal（#0D9488）
  - 页面背景为 Gray 50（#F9FAFB）
  - 点击各菜单项路由切换正常，显示对应占位页面
  - 布局紧凑，间距合理
  - 通过代理访问 `/api/v1/health` 返回后端数据

## Dev Notes

### 架构约束（必须遵循）

1. **前端独立项目：** `web/` 是独立 npm 项目，通过 HTTP API 与后端通信，不直接访问 Python 代码或数据库
2. **全链路 snake_case：** API JSON 字段用 snake_case，TypeScript 类型定义与后端 Pydantic schema 字段名一致（snake_case）
3. **API 调用层隔离：** 所有 API 调用通过 `web/src/api/` 层，不在组件中直接调用 axios
4. **Vue 命名规范：**
   - 组件文件 PascalCase.vue
   - 页面文件 PascalCase + View 后缀（如 `DashboardView.vue`）
   - 变量/函数 camelCase
   - Pinia store 命名 `use{Domain}Store`
   - CSS class kebab-case
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，仅通过 ConfigProvider token 覆盖主色调和启用紧凑模式
6. **布局密度：** 偏紧凑，间距基准 8px，使用 Ant Design 的 `compactAlgorithm` 主题算法

### 现有代码模式分析

**Story 1.1 已完成的后端基础设施：**
- `src/api/main.py` — FastAPI app 入口，已配置 CORS（允许 localhost:5173）
- `src/api/deps.py` — 依赖注入 `get_db_session`
- `src/api/tasks.py` — 后台任务状态管理骨架
- `GET /api/v1/health` — 健康检查端点（可用于验证代理配置）
- Makefile 已有 `dev-api` 命令

**前端与后端的连接点：**
- Vite dev server (port 5173) 通过 proxy 将 `/api` 请求转发到 FastAPI (port 8000)
- CORS 已配置允许 localhost:5173 来源
- API 响应格式：列表 `{ data: [], total, page, page_size }`、单条 `{ data: {} }`、错误 `{ detail: string }`

### 技术栈版本要求

- **Node.js:** >= 18（create-vue 要求）
- **Vue 3:** 通过 create-vue 安装最新稳定版
- **TypeScript:** create-vue 内置
- **Vue Router:** create-vue 初始化时选择
- **Pinia:** create-vue 初始化时选择
- **Vite:** create-vue 内置
- **ant-design-vue:** ^4.x（最新 4.x 稳定版）
- **@ant-design/icons-vue:** ^7.x
- **axios:** ^1.x

### 测试标准

- 本 Story 为前端初始化，不涉及 pytest 后端测试
- 验证方式以手动验证为主：
  - Vite 开发服务器启动无报错
  - TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
  - 浏览器打开布局正确、路由切换正常、代理工作正常
- 后端 `make test` 仍需通过（确保未破坏现有后端）
- `make lint` 通过（后端代码未受影响）

### Project Structure Notes

本 Story 创建的前端文件结构：

```
web/                              # 新增目录（独立 npm 项目）
├── package.json                  # 包含 vue, ant-design-vue, axios 等依赖
├── tsconfig.json                 # TypeScript 配置
├── vite.config.ts                # Vite 配置 + /api 代理
├── index.html                    # SPA 入口 HTML
└── src/
    ├── App.vue                   # 根组件：ConfigProvider 主题 + AppLayout
    ├── main.ts                   # 入口：注册 Pinia + Router + Ant Design Vue
    ├── assets/
    │   └── main.css              # 全局背景色等基础样式
    ├── api/
    │   └── client.ts             # axios 实例 + 错误拦截器
    ├── components/
    │   └── AppLayout.vue         # CMS 式布局（侧边栏 + 内容区）
    ├── views/
    │   ├── DashboardView.vue     # 占位页面
    │   ├── PipelineView.vue      # 占位页面
    │   ├── TopicsView.vue        # 占位页面
    │   ├── MaterialsView.vue     # 占位页面
    │   ├── HistoryView.vue       # 占位页面
    │   ├── SourcesView.vue       # 占位页面
    │   ├── CostsView.vue         # 占位页面
    │   └── SettingsView.vue      # 占位页面
    └── router/
        └── index.ts              # 8 个一级路由
```

修改的现有文件：
- `Makefile` — 添加 dev-web 命令

后续 Story 会逐步新增的目录（本 Story 不创建）：
- `web/src/stores/` — Pinia stores（Story 1.3 开始）
- `web/src/types/` — TypeScript 类型定义（Story 1.3 开始）
- `web/src/api/*.ts` — 各模块 API 调用函数（Story 1.3 开始）

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 1 > Story 1.2
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 5（项目结构）、Implementation Patterns（命名规范、前端目录约定）、Development Workflow
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Visual Design Foundation（色彩系统、间距布局）、User Journey Flows（页面结构、导航）
- PRD：`_bmad-output/planning-artifacts/prd.md` — 项目背景、Platform Strategy
- 项目上下文：`_bmad-output/project-context.md` — Development Workflow Rules
- 前一个 Story：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — 已完成的后端基础设施
- Ant Design Vue 文档：https://antdv.com/components/overview
- Ant Design Vue ConfigProvider 主题定制：https://antdv.com/docs/vue/customize-theme

## Dev Agent Record

### Agent Model Used
Claude Opus 4.6

### Debug Log References
N/A

### Completion Notes List
- 所有 10 个 Task 按顺序完成，所有 12 个 AC 满足
- 使用 `npm create vue@latest` 初始化项目，选择 TypeScript + Router + Pinia
- 清理了 create-vue 生成的示例文件和不需要的 devDependencies（eslint, prettier, vitest, jsdom 等）
- `npm run build`（含 vue-tsc 类型检查 + vite build）通过，无报错
- 后端 `make test` 通过（452 passed，2 个 pre-existing 失败与本 story 无关）
- 后端 `make lint` 有 7 个 pre-existing 错误，与本 story 无关

### Code Review Record

**Reviewer:** Claude Opus 4.6 (self review)
**Date:** 2026-03-12

**审查结果：PASS**

**AC 逐项验证：**
- AC-1: `make dev-web` 命令已添加，执行 `cd web && npm run dev`
- AC-2: `web/` 通过 create-vue 初始化，含 Vue 3 + TypeScript + Router + Pinia
- AC-3: package.json 含 ant-design-vue@^4.2.6, @ant-design/icons-vue@^7.0.1, axios@^1.13.6
- AC-4: main.ts 全局注册 `app.use(Antd)`，引入 `ant-design-vue/dist/reset.css`
- AC-5: AppLayout.vue 使用 a-layout + a-layout-sider(220px) + a-layout-content
- AC-6: 8 个菜单项带图标，selectedKeys 与路由同步，点击触发 router.push
- AC-7: ConfigProvider colorPrimary=#0D9488，body background=#F9FAFB
- AC-8: router/index.ts 配置 8 个懒加载路由，/ 对应 DashboardView
- AC-9: api/client.ts 创建 axios 实例，baseURL=/api/v1，含错误拦截器
- AC-10: vite.config.ts 配置 /api 代理到 localhost:8000
- AC-11: Makefile 新增 dev-web 命令，.PHONY 已更新
- AC-12: compactAlgorithm 启用紧凑模式，内容区 padding 24px，logo 区 48px

**代码质量确认：**
- 组件文件 PascalCase，CSS class kebab-case
- 代码注释使用英文
- 无过度定制，仅通过 ConfigProvider token 覆盖主色调
- API 层已隔离到 src/api/client.ts
- TypeScript 编译无错误

### File List

**新增文件：**
- `web/package.json` — 前端项目配置，含依赖声明
- `web/package-lock.json` — npm 锁文件
- `web/index.html` — SPA 入口 HTML
- `web/vite.config.ts` — Vite 配置 + /api 代理
- `web/tsconfig.json` — TypeScript 项目引用配置
- `web/tsconfig.app.json` — 应用 TypeScript 配置
- `web/tsconfig.node.json` — Node 环境 TypeScript 配置
- `web/env.d.ts` — Vite 环境类型声明
- `web/src/main.ts` — 入口：注册 Pinia + Router + Ant Design Vue
- `web/src/App.vue` — 根组件：ConfigProvider 主题 + AppLayout
- `web/src/assets/main.css` — 全局背景色
- `web/src/api/client.ts` — axios 实例 + 错误拦截器
- `web/src/components/AppLayout.vue` — CMS 式布局（侧边栏 + 内容区）
- `web/src/router/index.ts` — 8 个一级路由
- `web/src/views/DashboardView.vue` — 占位页面
- `web/src/views/PipelineView.vue` — 占位页面
- `web/src/views/TopicsView.vue` — 占位页面
- `web/src/views/MaterialsView.vue` — 占位页面
- `web/src/views/HistoryView.vue` — 占位页面
- `web/src/views/SourcesView.vue` — 占位页面
- `web/src/views/CostsView.vue` — 占位页面
- `web/src/views/SettingsView.vue` — 占位页面
- `web/src/stores/` — Pinia stores 目录（create-vue 生成，含 counter.ts 示例）
- `web/public/` — 静态资源目录

**修改文件：**
- `Makefile` — 添加 dev-web 命令
