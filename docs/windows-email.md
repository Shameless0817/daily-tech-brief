# 在 Windows 设置每日邮件提醒

准备一个允许授予发信权限的 Microsoft 365 账户，并确认终端能运行 `python` 和 `pwsh`。以下步骤使用 PowerShell 7.4 或更高版本。**在已克隆到电脑的仓库文件夹里打开终端**，然后执行命令。

## 1. 填写地址和时间

打开本机的 `settings.json`。首次配置时，可以复制 `settings.example.json` 并将副本命名为 `settings.json`。把 `mailbox` 填为自己的登录邮箱，把 `daily_time` 填为需要的本地时间，例如 `09:00`。已配置过兴趣词的用户直接编辑现有文件即可。[配置说明](settings.md)

## 2. 授权自己的邮箱

```powershell
pwsh -File ./launch.ps1 -Action authorize
```

程序会打开微软登录页。根据终端提示，将本次设备码输入微软页面，登录与 `mailbox` 一致的账户并同意 `Mail.Send`。首次使用时，脚本会在当前 Windows 用户下安装 Microsoft Graph 认证模块。看到 **「邮箱已连接」** 后继续。

如果点击 `.cmd` 链接只看到脚本文字，请从 Windows 文件资源管理器进入本机仓库目录，在该目录的终端运行上面的命令。设备码过期时，重新运行同一条命令获取新码。如果学校或公司要求管理员批准，可以先用 `python brief.py` 生成本地阅读页。

## 3. 登记并核对提醒

```powershell
pwsh -File ./launch.ps1 -Action schedule
pwsh -File ./launch.ps1 -Action status
```

检查输出里的 **`NextRunTime`** 和 **「邮箱已连接」**。邮件将在任务触发时提交，正文包含当期条目和原文链接。任务以当前 Windows 用户的登录会话运行，错过计划时间后会在设备和会话可用时补跑。

更改 `daily_time` 后，再执行一次 `schedule`。要暂停邮件，在 Windows 任务计划程序中找到 `DailyTechBrief` 并选择「禁用」。运行错误记录在仓库的 `out/data/运行.log`。

[返回首页](../README.md)
