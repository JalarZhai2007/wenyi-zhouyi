# 问易 · 周易 AI 问卦

古法金钱卦起卦，AI 依《周易》本经卦爻辞解卦；并把六十四卦的全部卦辞、爻辞当作数据，用情感分析、文本聚类、网络科学与机器学习层层透视，为这套三千年的符号系统画一张语义地图。

> 人大「新文科人工智能导论」期末项目 ·「人工智能 + 周易」

## 在线访问

部署到 Render 后把网址填在这里：**<https://你的应用名.onrender.com>**

- `/` — 问卦页：起卦并由 AI 依经文解卦
- `/map.html` — 卦象地图：七个数据发现 + 可交互语义地图（鼠标悬停看每卦卦辞）

> 免费实例闲置后会休眠，首次打开需约 30–60 秒唤醒，属正常现象。

## 本地运行

```bash
pip install -r backend/requirements.txt          # 安装依赖
# 在 backend/.env 写入 DEEPSEEK_KEY=sk-你的密钥
python -m backend.app                             # 启动，访问 http://127.0.0.1:5000
```

未配置密钥时仍可起卦，解卦会自动退回基于经文的规则版本，不会报错。

## 技术栈

- **后端**：Flask，单进程同时托管前端静态页与 `/api` 接口
- **解卦**：DeepSeek（OpenAI 兼容接口），失败时回退规则解卦
- **数据分析**：scikit-learn、networkx 等（见 `analysis/`，结果图已内置于前端）
- **前端**：原生 HTML/CSS/JS，交互地图由 Plotly 渲染

## 部署（Render）

仓库已含 `render.yaml`，在 Render 选 **New + → Blueprint** 连接本仓库即可。需在后台填入环境变量 `DEEPSEEK_KEY`（其余有默认值）。

> ⚠️ 上线后任何访问者点「起卦」都会消耗你的 DeepSeek 余额，链接请仅在小组内分享，并建议在 DeepSeek 后台设置消费上限。
