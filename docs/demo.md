# 阶段九演示流程

## 在独立库重放浏览器回归

从仓库根目录执行。准备好 Python 依赖和专用 `TEST_DB_*` 配置，测试库应已迁移到 `0007_agent_proposals`。脚本会在回滚事务内建立两组演示账号和数据，使用本机 8000 端口提供构建后的页面与 API。执行期间关闭占用该端口的开发实例。

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
Push-Location backend
try {
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.rag_browser_demo
} finally { Pop-Location }
```

默认使用已安装的 Google Chrome。使用 Playwright 配套 Chromium 时，在 frontend 目录执行 `npx.cmd --no-install playwright install chromium`，再给 Python 演示命令加上 `--channel chromium`。默认回归使用固定向量，仍然经过真实上传接口、worker、MySQL、权限过滤和浏览器页面。只在需要联调已配置的真实模型时显式添加 `--real-model`。

## 答辩演示

| 操作 | 现场可核对的结果 |
| --- | --- |
| 访问 API 的 `/health` 和 `/ready`，打开浏览器 Network 的响应头 | 两个接口在完整环境下均返回 200，每次调用均有独立的 `X-Request-ID`。旧版本数据库会使就绪检查返回 503。 |
| 用有文档上传权限的账号上传含“差旅报销申请须在返程后七天内提交。”的 UTF-8 文档 | 版本从等待处理进入 ready；运维可按版本状态查看数据库计数。 |
| 询问差旅报销提交期限，点击来源；再问文档没有覆盖的问题 | 前一回答可在原文及行号处核对，后一回答提示依据不足。切换到另一个组织的账号，直接读取该片段应返回 404。 |
| 在任务助手中创建任务提议，先核对预览，再确认执行 | 任务详情可见新增任务，任务历史标明助手来源。刷新查看原提议仍指向同一任务，重复执行同一编号可核对幂等性。 |
| 查看实验报告中的同一问题，对比词法、向量和关闭检索的结果 | 可以逐题核对答案、引用位置、模型用量和耗时，再查看 Agent 的越权拒绝与确认用例。 |

人工操作请使用专用演示组织和独立测试库。自动回归在结束时回滚，人工操作通过普通 API 提交后会保留。实验和恢复演练各自有独立入口。[实验报告](experiments.md) · [部署与恢复手册](deployment.md)
