# 水厂自然语言查询与澄清

这是可单独运行的个人模块。通过文字查询 1 号机加池的最新记录、历史趋势、均值和示例词条。缺少多个条件时系统一次列出所有缺项。补充后仍有缺项、条件冲突或请求涉及设备控制时，系统停止查询。

## 本地运行

进入 `modules/query-clarification` 目录，使用 Python 3.11 创建并激活虚拟环境，然后运行以下命令。

```shell
python -m pip install -r requirements.txt
python -m unittest -v
python -m streamlit run app.py --server.port 8516
```

在浏览器打开 [本机查询页](http://127.0.0.1:8516)。Python 服务只监听本机地址。仓库的静态首页保持原样，GitHub Pages 无法直接执行 Python。

### 试用案例 001

| 提问 | 补充 | 预期结果 |
| --- | --- | --- |
| 机加池最新泥位 | 无 | 10 时的读数为 1.800 m |
| 查泥位趋势 | 一号池，近30分钟 | 含起止时刻的 31 个点 |
| 机加池过去一小时的平均泥位 | 无 | 61 个样本，均值 1.650 m |
| 查泥位趋势 | 一号池 | 仍缺时间，终止 |
| 打开排泥阀 | 无 | 拒绝执行 |

默认使用规则解析。侧栏可切换到字符级 TF-IDF 和逻辑回归分类器，也可以关闭追问。切换案例或设置会清空当前会话。

## 组内接入

[engine.py](engine.py) 的 `query` 返回意图、槽位、缺项、冲突、状态、函数名与结果。下面是可直接运行的 Python 示例。

```python
from engine import query

first = query("查泥位趋势")
if first["state"] == "NEED_CLARIFICATION":
    answer = query("一号池，近30分钟", previous=first)
    print(answer["message"])
```

[QueryWorkspace.vue](QueryWorkspace.vue) 是可选的 Vue 3 组件。宿主提供 `caseId` 和异步 `query` 属性，并以案例编号作为组件的 key。请求对象包括 `case_id`、`question` 和可空的 `supplement`。宿主将它们传给后端，按上面的示例在服务端重算首轮，再按需补充，返回引擎结果。宿主自行提供通信层，Streamlit 入口可独立使用。

需要传入上游预计算样本时，宿主先核对 0.2 版数据格式和来源，再通过组件引用调用 `acceptTranscript(sample)`。组件读取 `normalization.normalized_text`，供用户确认或改写，导入后不会自动查询。

## 数据与评测范围

[demo_data.py](demo_data.py) 在内存中生成两组模拟观测及少量分类示例。使用六个模拟测点，每组覆盖 08:00 至 10:00。词条仅用于展示引用格式，不能用作现场操作依据。无需下载实验语料、模型权重或接入生产系统。

[脱敏测试摘要](TEST_SUMMARY.md) 分开记录公开示例测试与原开发环境验证结果。
