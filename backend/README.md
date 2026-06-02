# AI 算卦后端

## 初始化

```powershell
python backend/tools/build_guas_json.py
```

## 启动

```powershell
$env:DEEPSEEK_KEY="sk-xxxx"
python -m backend.app
```

默认地址：`http://127.0.0.1:5000`

## 接口

- `POST /api/cast`
- `POST /api/interpret`
- `POST /api/rate`
- `GET /api/export.csv`
- `GET /api/health`

没有配置 `DEEPSEEK_KEY` 时，后端会返回保守的本地兜底解读，方便前端联调；配置 Key 后自动调用 DeepSeek JSON 模式。

