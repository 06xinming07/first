# chat_service

调用豆包大模型（火山方舟）的命令行聊天脚本。支持多轮对话、流式输出、提示词设定、滑动窗口裁剪和工具调用（get_now 读取本机当前时间）。

## 运行

1. 安装依赖：

```powershell
pip install requests python-dotenv
```

2. 在脚本旁边新建 `key.env`，内容一行：

```
DOUBAO_API_KEY=你的密钥
```

不加引号，等号两边不留空格。

3. 运行：

```powershell
python chat_service.py
```

## 使用

- 输入内容回车发送
- `/reset` 或 `重置` 清空对话历史
- `退出`、`exit`、`q` 结束

## 文件说明

- `chat_service.py` 主程序
- `.gitignore` 忽略规则（虚拟环境、`key.env`、缓存、IDE 配置）
- `key.env` 本地密钥文件，不进版本库，需自己创建

## 说明

- `MODEL_NAME` 用的是推理接入点编号，换模型就换这一串
- 问当前时间时模型会调用 `get_now` 工具，读的是本机系统时间