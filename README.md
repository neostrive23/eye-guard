# Eye Guard · 护眼助手

Windows 本地护眼提醒工具：Fluent 风格浅色界面、居中离屏提醒、系统托盘、自定义定时任务和执行复盘。

![界面预览，使用演示数据](docs/screenshot.png)

## 功能

- **用眼节奏**：默认活跃用屏 20 分钟提醒远眺；累计 60 分钟后预告 60 秒，再使用 Windows 锁屏，目标休息 10 分钟。间隔均可修改。
- **居中提醒**：20 秒远眺遮罩和锁屏前预告放在屏幕中央；保留提前结束或跳过入口并记录结果。
- **定时任务**：指定日期一次、每天、周一至周五或分钟间隔。支持新增、编辑、启停、预览和删除。
- **突出自己的话**：任务填写了正文，就只显示用户正文；没有正文时才使用随机语句。
- **随机语句**：内置 32 句健康、运动、亲子、人生与诗词等主题语句，可逐行修改。
- **系统托盘**：关闭窗口收起到眼睛图标；双击打开，右键查看任务、暂停或退出。
- **本地复盘**：每日活跃用屏估计、夜间用屏估计、休息执行率、提前解锁与跳过记录。

## 安装和启动

支持 **Windows 10 / 11，64 位**。

### 免安装 EXE（普通用户推荐）

在 [Releases](https://github.com/neostrive23/eye-guard/releases/latest) 下载 **`EyeGuard.exe`**，双击即可运行，**不需要安装 Python 或依赖**。
也提供附带许可证和说明的 Windows ZIP 包，解压后双击其中的 `EyeGuard.exe`。

首次启动需要几秒钟解压内置运行库。程序未进行商业代码签名，Windows 可能显示未知发布者提示。

### 从源码运行

开发者可使用 64 位 Python **3.11 或 3.13**：

1. 安装 [Python for Windows](https://www.python.org/downloads/windows/)。
2. 下载本仓库 ZIP 并解压到普通可写目录。
3. 双击 **`install.cmd`**，创建项目虚拟环境并安装依赖。首次安装需要联网。
4. 双击 **`start.cmd`**。

也可以在 PowerShell 中运行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe modern_app.py
```

不安装开机自启。关闭窗口会收起到托盘；**退出托盘菜单才会停止程序**。
Windows 可能把托盘图标放入“∧”隐藏区域，可由用户将其拖到外侧。

## 数据和隐私

公开源码和演示截图**不包含任何实际用户的提醒、日志、备份或本机路径**。
首次启动会生成默认配置和空任务列表，不会从源码目录导入个人文件。

程序数据默认保存在：

```text
%LOCALAPPDATA%\EyeGuard\
  settings.json           用眼节奏设置
  reminder_config.json    用户语句、任务和待提醒队列
  data\events.jsonl       本机活动与提醒事件
  data\state.json         最近运行状态
  复盘报告.html            用户主动生成的本地报告
```

可通过环境变量 `EYE_GUARD_HOME` 指定独立数据目录。删除源码不会自动删除个人数据。
日志可能包含用户自己设置的提醒名称；分享日志或数据目录前请自行检查。

应用不截屏、不记录键盘输入内容、不读取网页和聊天内容、不上传数据、没有账户或遥测。
**应用运行本身不需要联网**；安装依赖、GitHub 操作以及用户主动打开外部链接除外。

## 使用说明与边界

- 用屏时长根据本次 Windows 会话的键鼠活动估算；默认无操作 2 分钟后停止累计。阅读长文或看视频时可开启“阅读 / 视频模式”。
- Windows 锁屏仍可由用户正常解锁。连续离开可交互桌面达到目标时长才记为设备休息达标；提前解锁、跳过或中断不算达标。
- **执行率 = 达标设备休息计划数 / 已触发计划数**。自然离屏休息单列，不能证明实际远眺或眼睛休息，也不覆盖手机和其他设备。
- 定时任务按 **北京时间 UTC+8** 运行，使用钟表时间；“周一至周五”不判断法定节假日或调休。
- 定时任务只弹窗，不锁屏；程序退出或电脑休眠时不会提醒，也不唤醒电脑。休息预告优先；其他提醒排队，超过 5 分钟不补弹。
- 该工具用于用眼习惯提醒，不诊断或治疗视力问题。

## 开发和测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe modern_app.py --smoke-test
```

测试使用独立临时数据；`--smoke-test` 不会实际锁屏。
CI 在 Windows 的 Python 3.11 和 3.13 上运行。

### 构建免安装版本

在 Windows 上使用公开源码和公开依赖即可重新构建：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe tools/build_windows.py
```

输出为 `dist/EyeGuard.exe`。构建脚本只收集 Python 模块和许可证，不收集用户数据目录。
可以使用接口兼容、经过修改的 Qt/PySide6 依赖重新运行该构建流程；本项目不限制为调试库修改而进行的逆向工程。
依赖来源与许可证见 `licenses/SOURCES.md` 和程序左下角“关于与许可证”。

代码结构：`engine.py` 负责计时状态机，`reminders.py` 负责任务和语句，
`modern_app.py` / `modern_widgets.py` / `modern_style.py` 提供界面，
`windows_platform.py` 只封装必需的 Windows API。

欢迎提交 Issue 和 Pull Request。报告问题时请勿附带个人提醒正文、完整数据目录或未经检查的日志。

## License

[MIT](LICENSE)。第三方依赖保留其许可证，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
