# MiMo Podcast Studio

> 基于 **Xiaomi MiMo 大模型** 的音视频智能处理工具

## 功能特性

- **音视频解析**：支持 MP4、MP3、WAV、M4A、WEBM 等格式
- **智能降噪**：自动滤除背景噪声，提升转写准确度
- **静音裁剪**：自动移除静音段，大幅减少转写 token 消耗（30-50%）
- **AI 转写**：基于 MiMo V2 Omni 多模态模型，精准识别对话内容
- **播客脚本**：自动改编为主持人 + 嘉宾双人对谈的播客形式
- **TTS 合成**：使用 MiMo V2.5 TTS 生成双角色播客音频，支持多音色
- **本地存储**：历史记录保存在浏览器，支持随时查看和继续生成

## 快速开始

### 1. 安装依赖

```bash
cd mimo-podcast-studio
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入你的 Xiaomi MiMo API Key。

获取 Key：[MiMo 开放平台](https://platform.xiaomimimo.com)

### 3. 启动服务

```bash
python -m server.main
```

服务将在 `http://localhost:8000` 启动。

### 4. 使用流程

1. 上传音视频文件
2. 等待转写完成（提取音频 → 降噪 → AI 转写）
3. 预览转写文本和播客脚本
4. 确认无误后点击"生成播客音频"（TTS 合成）
5. 在线试听并下载 MP3

## 项目结构

```
mimo-podcast-studio/
├── .env.example          # 环境变量模板
├── .gitignore            # Git 忽略规则
├── requirements.txt       # Python 依赖
├── README.md              # 项目说明
├── uploads/               # 上传文件临时目录
├── output/                # 生成结果目录
├── frontend/
│   ├── index.html         # 主页面
│   ├── styles.css         # 样式（暗黑主题）
│   └── app.js             # 前端交互逻辑
└── server/
    ├── main.py            # FastAPI 主入口
    ├── config.py          # 配置管理
    └── services/
        ├── audio.py       # 音频处理（去噪、格式转换、拼接）
        ├── transcribe.py  # MiMo 转写服务
        ├── podcast.py     # 播客脚本生成
        └── tts.py         # MiMo TTS 语音合成
```

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | HTML5 + CSS3 + Vanilla JS |
| 后端 | FastAPI (Python) |
| AI 模型 | Xiaomi MiMo V2 Omni / V2 Pro / V2.5 TTS |
| 音频处理 | FFmpeg |

## Token 优化

| 策略 | 效果 |
|------|------|
| 降采样至 22050Hz 单声道 | 文件体积减少 ~60% |
| 静音裁剪（-50dB 阈值） | 音频时长减少 30-50% |
| 动态 max_completion_tokens | 根据时长自动设置，避免浪费 |
| 精简 system prompt | 减少 input token |
| TTS 4 线程并发生成 | 总耗时减少 ~60% |

## 注意事项

- 请确保 `ffmpeg` 已安装并加入系统 PATH
- `.env` 文件包含 API Key，已被 `.gitignore` 排除，不会提交到仓库
- TTS 语音合成会消耗 API 额度，建议先预览脚本再确认生成
