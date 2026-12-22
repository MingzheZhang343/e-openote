# progress.md — `e-openote` 开发过程与当前进度

> 最后更新：`2026-12-21`  
> 当前版本：`v1.0.4`（TLC Studio 新增 `CAM` / `p-Anisaldehyde` 显色模式、单点颜色预设与自定义色板、颜色文字描述 `color_note`，并同步导出至 PDF）

---

## 一、开发过程时间线

| 阶段 | 完成内容 | 结果 |
| :--- | :--- | :--- |
| **1. 需求定位** | 明确产品定位，打造可离线日常使用的个人化学电子实验记录本 —— **`e-openote`**（无 ChemDraw / MestReNova 也能完整离线运行）。 | 完成方案定型 |
| **2. 环境检查与依赖安装** | 检查工作区与 Python 环境（`Python 3.10.11`、`Git 2.54.0`、`FastAPI`、`pandas`、`openpyxl`、`reportlab` 已就绪），安装 `rdkit-2026.9.2` 并验证支持 `SetACS1996Mode`。 | 完成 |
| **3. 后端核心构建** | 搭建 `backend/`：`models.py`（数据模型）、`reagent_db.py`（约 70 种常用试剂库）、`stoichiometry.py`（自动计量引擎）、`chemistry.py`（RDKit + ACS SVG + `.cdxml` 读写）、`nmr_parser.py`（CSV/TSV/TXT/JCAMP-DX 解析）、`storage.py`（本地文件系统与防路径穿越）、`exporters.py`（Excel/CSV/PDF 导出）、`main.py`（FastAPI 路由）。 | 完成 |
| **4. 离线前端构建** | 搭建零 CDN、零 Node.js 的 `frontend/`：`index.html`、`css/styles.css` 及 `api.js`、`stoichiometry.js`、`mol-editor.js`、`tlc-drawer.js`、`nmr-viewer.js`、`app.js`。 | 完成 |
| **5. 示例与文档** | 创建 Suzuki-Miyaura 偶联（含合成 400 MHz ¹H NMR 与双板 TLC）、HATU 酰胺化演示实验、`.cdxml` 样例与双语 `README.md`。 | 完成 |
| **6. 测试与服务探活** | 编写并运行 4 组自动化测试（`tests/`），11/11 通过；初始化 Git 仓库（仅在 `e-openote/` 内）；启动服务并探活 5 个核心端点，全部返回 HTTP 200。 | 完成 |
| **7. 双击图标与文档归档** | 为 `run.py` 加入单实例端口检测；生成定制 `e-openote.ico` 图标；编写 `Start e-openote.bat`、`create_shortcut.ps1` 并生成双击快捷方式 `e-openote.lnk`；整理 `openote.md`（目标）与本文件 `progress.md`（进度）。 | 完成 |
| **8. v1.0.1 试用反馈升级** | **TLC Studio 重做**（双环高亮选中、横向 $R_f$ 参考线、斑点快选条、拖拽零卡顿、`Size/Tailing/Intensity` 滑块+精确数值、`极淡25%/较淡50%/正常80%/很浓100%` 预设、`同 Rf 统一大小/拖尾`）；**数据库扩容至 294 种（仅 39.9 KB）**（含全系催化金属 Pd/Ni/Cu/Co/Mn/Cr/Mo/W/Ru/Rh/Ir/Pt/Au/Ag/Fe/光敏剂/稀土与主族路易斯酸/配体/碱/溶剂）+ **个人库 `data/custom_reagents.json`**；**画分子器升级**（顶部名称/化学式/金属催化剂快速解析栏、公式角标卡片、常用金属按钮、自定义元素、103 元素折叠周期表、`Save to My Library`）。 | 完成 |
| **9. v1.0.2 交互修复与防缓存** | 后端添加 `Cache-Control: no-store` 防浏览器旧缓存 + 前端资源 `?v=1.0.2` + 侧栏实时版本/试剂数徽章 + `run.py` 启动时检测旧版后台；提升 `.autocomplete-menu` `z-index`（高于弹窗，自动补全不再被遮挡）与 `.toast` `z-index`；画分子器新增 `Brush: X` 状态徽章、点空画布可直接单独放置金属原子（如 `Pd`/`K`）、`Resolve / Load` 空值与旧后端 404 友好提示；TLC 滑块改为拖动时就地更新 SVG 属性（不再拖到一半卡断）。 | 完成 |
| **10. v1.0.3 输入体验与 AI-Ready PDF** | 修复化学计量/溶剂/产物表格中选中重输数值（如 `1.2` → `0.2`）时输入 `0`/`0.` 提前触发重算结算并销毁焦点的 bug（改为瞬态输入跳过自动重算、失焦或回车提交，并通过 `StoichUI.syncValues` 原地刷新DOM 与 `recalcSeq` 防止异步乱序覆盖）；PDF 实验报告在试剂/溶剂/产物表中显示对应 SMILES，并新增全宽 `Chemical Structures & SMILES (AI-Readable)` 区块（含 `Reaction SMILES`），方便 AI 直接读取。 | 完成 |
| **11. v1.0.4 TLC 显色与斑点颜色** | 新增 `CAM (Hanessian's Stain)` 与独立 `p-Anisaldehyde Stain` 显色模式（保留 `Vanillin Stain`）；`TLCSpot` 新增 `color_note` 字段且默认 `color=""` 跟随显色剂；所有显色模式下均支持单个斑点选择颜色（`Auto` + 11 种预设色圆点 + 自定义取色器实时预览）与填写颜色描述；`同 Rf 统一外观` 一并同步颜色与颜色描述；SVG 悬停显示 `Rf / 备注 / 颜色描述`；PDF 报告的 TLC 汇总列自动带上备注与颜色描述。 | 完成 |

---

## 二、当前功能进度总览

| 模块 | 目标说明 | 状态 | 主要文件 |
| :--- | :--- | :--- | :--- |
| **M1 实验台账** | 新建、编辑、搜索、状态筛选、复制、删除 | 已完成 | `backend/storage.py`, `frontend/js/app.js` |
| **M2 自动计量表** | 限制反应物联动、密度/摩尔浓度/纯度、溶剂模式、产率/质量守恒预警、70+ 试剂补全 | 已完成 | `backend/stoichiometry.py`, `backend/reagent_db.py`, `frontend/js/stoichiometry.js` |
| **M3 化学结构 & CDXML** | 离线 2D 画分子器、RDKit 性质与 ACS-1996 反应式 SVG、`.cdxml` 双向读写 | 已完成 | `backend/chemistry.py`, `frontend/js/mol-editor.js` |
| **M4 TLC Studio** | 多板标签、泳道编辑、拖拽测 $R_f$、7 种显色模式、SVG 快照 | 已完成 | `frontend/js/tlc-drawer.js` |
| **M5 记录本 & NMR** | 结构化记录本、拖拽附件、1D NMR 缩放/平移/积分/峰表、PDF/图片预览、本地打开 | 已完成 | `backend/nmr_parser.py`, `frontend/js/nmr-viewer.js` |
| **M6 导出 & 启动器** | 双表 Excel、CSV、PDF 实验报告、双击图标启动（含单实例检测） | 已完成 | `backend/exporters.py`, `run.py`, `Start e-openote.bat`, `e-openote.lnk` |

---

## 三、已通过的验证记录

1. **自动化单元与集成测试**（`python -m unittest discover -s tests -v` — **13/13 全部通过**）
   - `test_stoichiometry.py`：Suzuki 偶联手算校验、5× 放大、60% NaH 纯度折算、2.5 M *n*-BuLi 体积计算、产率 `>105%` / 质量守恒 `<70%` 预警 — **5/5 通过**
   - `test_chemistry.py`：4-溴苯甲醚 SMILES/Molblock 往返解析、`.cdxml` 导入导出往返验证、反应式 SVG 渲染、**12 种碱/金属催化剂/水合物/光敏剂（含 `Pd2(dba)3`、`NiCl2(dme)`、`Co(OAc)2·4H2O`、`FeCl3·6H2O`、`[Ir(ppy)2(dtbbpy)]PF6`、`XPhos Pd G3`）统一解析**、**手绘 `Pd` 配合物 Molblock 解析** — **5/5 通过**
   - `test_nmr_parser.py`：演示 CSV 谱图解析、JCAMP-DX `.jdx` 解析 — **2/2 通过**
   - `test_api.py`：健康检查（`reagents_count >= 240`）、演示数据初始化、试剂搜索、化学解析、**`/api/chem/resolve` 解析与 `/api/reagents/custom` 增查删**、CRUD、TLC SVG 保存、附件上传与 NMR JSON、CDXML 上传/导出、Excel/CSV/PDF 导出校验 — **1/1 通过**
2. **本地服务探活**
   - `/`、` /api/health`、`/api/experiments`、`/api/reagents?q=thf`、`/api/export/excel` 均返回 **HTTP 200**。
3. **隐私与 Git 安全**
   - `data/experiments/` 与 `*.lnk` 已加入 `.gitignore`，未发表实验数据与本机快捷方式路径不会被提交。

---

## 四、当前阶段与下一步计划

- **当前状态**：`v1.0.4` 已完成发布前清理（`.gitignore` 屏蔽 `data/`、`*.lnk`、密钥与日志，并补充 MIT `LICENSE` 与免责声明），可运行 `Start e-openote.bat` 启动或运行 `create_shortcut.ps1` 在本地生成 `e-openote.lnk` 快捷方式。
- **下一步建议**：
  1. 在首次启动后体验 `EXP-2026-001`（Suzuki 偶联）与 `EXP-2026-002`（HATU 酰胺化）；
  2. 根据日常实验习惯持续迭代（如中/英界面切换、一键放大向导、与 `EDBO+` 贝叶斯优化联动）。
