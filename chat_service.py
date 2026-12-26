# ================================================================
# 第一部分：取工具（import）
# 每一行 import 都是"去仓库取一件现成的工具"，取完下面才能用
# ================================================================

import json                          # 处理 JSON 文本的工具（这版没用到，可删）
import os                            # 读系统变量（取密钥用）
import sys                           # 管终端输出（改编码、防乱码）
from datetime import datetime        # 拿"日期时间"这个类（get_now 里用它取当前时间）
from pathlib import Path             # 处理文件路径（定位 key.env 用）

import requests                      # 发网络请求（跟豆包服务器说话用）
from dotenv import load_dotenv       # 读 .env 文件（把 key.env 里的密钥读进来）


# ================================================================
# 第二部分：配置（密钥、地址、信封）
# ================================================================

# 告诉 Windows 终端：输出用 UTF-8，否则 print 中文可能花屏
sys.stdout.reconfigure(encoding="utf-8")

# 读密钥。拆开看：
#   __file__                  = 这个脚本自己的路径
#   Path(__file__).parent     = 它所在的文件夹
#   再拼 "key.env"            = 脚本旁边那个密钥文件
# load_dotenv 会把里面 DOUBAO_API_KEY=xxx 读成"系统变量"
load_dotenv(Path(__file__).parent / "key.env")

# 从系统变量里把密钥取出来，存进 API_KEY
API_KEY = os.getenv("DOUBAO_API_KEY")

# 取不到就停，打印提示后直接退出（防呆：没密钥后面全白搭）
if not API_KEY:
    raise SystemExit("没读到 API_KEY：检查 key.env 是否和脚本在同一目录，内容是否为 DOUBAO_API_KEY=你的密钥")

# 服务器地址（API）——送到哪扇门，固定不变
API_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"

# 推理接入点编号——进了门找哪个模型，换模型就换这串
MODEL_NAME = "ep-20261215171142-wbpxj"

# 信封：贴在请求外面的信息
headers = {
    "Content-Type": "application/json",      # 告诉服务器：我发的是 JSON 格式
    "Authorization": f"Bearer {API_KEY}",    # 通行证。f 不能漏，漏了密钥不会被替换
}


# ================================================================
# 第三部分：人设（系统提示词）
# 给模型定的规矩，每次对话都会先发一遍
# ================================================================

SYSTEM_PROMPT = (
    "你是一个简洁务实的技术助手。"                        # 身份
    "回答控制在三句话以内。"                              # 长度限制
    "不使用 emoji，不使用夸张的赞美和奉承，不主动追问。"    # 语气限制
    "需要当前日期时间时，必须调用 get_now 工具，不要自己猜。"  # 逼它用工具，别瞎编
)


# ================================================================
# 第四部分：工具（让模型能"叫人干活"）
# ================================================================

# 4.1 真正干活的函数：问你的电脑"现在几点"
def get_now():
    # weekday() 返回 0~6（周一是 0），拿这个数字去那串汉字里取对应位置的字
    week = "一二三四五六日"[datetime.now().weekday()]
    # strftime 把时间按模板写成文字，再拼上"星期X"
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S") + f" 星期{week}"


# 4.2 登记表：名字 → 函数。模型报名字，程序靠它找到该跑哪个函数
AVAILABLE = {"get_now": get_now}

# 4.3 说明书：会随请求一起发给模型（模型只看它，永远看不到上面的函数代码）
TOOLS = [
    {
        "type": "function",                       # 固定写 function
        "function": {
            "name": "get_now",                     # 必须和函数名、登记表的键一字不差
            "description": "获取当前的日期、时间和星期。",  # 给模型看：这工具能干什么
            # 这工具不需要任何输入，所以 properties 和 required 都是空的
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    }
]


# ================================================================
# 第五部分：对话前的准备
# ================================================================

# 历史列表：开头先放一条"设定"。整个程序里真正会变的就它
messages = [{"role": "system", "content": SYSTEM_PROMPT}]

print("输入内容回车发送；/reset 清空历史；退出 结束。\n")


# ================================================================
# 第六部分：主循环（一轮一轮地跟人对话）
# ================================================================

while True:

    # 6.1 收输入。strip() 去掉首尾空格
    user_input = input("你：").strip()

    # 6.2 空输入或退出词 → 结束程序
    if not user_input or user_input in ("退出", "exit", "q"):
        break

    # 6.3 /reset 或"重置" → 清空历史（只留设定），继续等下一句
    if user_input in ("/reset", "重置"):
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        print("已清空历史。\n")
        continue

    # 6.4 滑动窗口：超过 11 条就砍掉中间老的，只留开头设定 + 最近 10 条
    if len(messages) > 11:
        del messages[1:-10]
        # 裁完如果列表开头是孤立的 tool 结果，继续删——否则接口会报错
        while len(messages) > 1 and messages[1]["role"] == "tool":
            del messages[1]

    # 6.5 记下"这轮开始前历史有多长"，后面出错时好整体回滚
    mark = len(messages)

    # 6.6 把用户这句话记进历史
    messages.append({"role": "user", "content": user_input})

    # 用来装最终答案。拿到之前是 None
    reply = None

    # ============================================================
    # 第七部分：内层循环——发请求 → 可能被要求调工具 → 再发
    # 最多转 5 次，防止死循环
    # ============================================================
    for step in range(5):

        # 7.1 组装请求内容（信纸）
        data = {
            "model": MODEL_NAME,      # 用哪个模型
            "messages": messages,     # 整个历史都发过去
            "tools": TOOLS,           # 附上说明书，模型才知道有哪些工具
            "temperature": 0.7,       # 随机度
        }

        # 7.2 发请求
        try:
            response = requests.post(API_URL, headers=headers, json=data, timeout=60)
        except requests.RequestException as e:
            # 网络异常：把这轮加的历史全撤掉，跳出内层循环等下一句输入
            print(f"网络出错：{e}\n")
            del messages[mark:]
            break

        # 7.3 服务器说没办成
        if response.status_code != 200:
            print(f"调用失败 {response.status_code}：{response.text}\n")
            del messages[mark:]
            break

        # 7.4 拆回信，取出这次模型给的 message
        msg = response.json()["choices"][0]["message"]
        tool_calls = msg.get("tool_calls")   # 空 = 直接答；有值 = 要调工具

        # 7.5 没有工具调用 → 它直接给了答案，这就是最终回复
        if not tool_calls:
            reply = msg.get("content") or ""
            break

        # 7.6 有工具调用：先把模型这个请求原样记进历史（不记它后面会忘）
        messages.append({
            "role": "assistant",
            "content": msg.get("content"),
            "tool_calls": tool_calls,
        })

        # 7.7 逐个处理它要调的工具
        for tc in tool_calls:
            name = tc["function"]["name"]                       # 想调哪个工具
            raw_args = tc["function"].get("arguments") or "{}"  # 参数（这里是空）
            print(f"[调用工具] {name}({raw_args})")              # 打出来，看得见它在干嘛

            func = AVAILABLE.get(name)                          # 去登记表里查
            if func is None:
                result = f"没有名为 {name} 的工具"
            else:
                try:
                    result = func()                             # 真正执行
                except Exception as e:
                    result = f"工具执行出错：{e}"

            # 7.8 把执行结果作为 tool 消息塞回历史
            # tool_call_id 必须和模型给的 id 对上，否则接口报错
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": str(result),
            })


    # ============================================================
    # 第八部分：收尾
    # ============================================================

    # 8.1 reply 还是 None，说明上面是出错跳出来的，没拿到答案
    if reply is None:
        continue

    # 8.2 打印答案，并把它也记进历史（下一轮它才记得自己说过什么）
    print(f"豆包：{reply}\n")
    messages.append({"role": "assistant", "content": reply})
