# 黔东南专属假日日历（州庆 · 苗年 · 侗年）

给 macOS / iOS 日历补上 iCloud「中国大陆节假日」里**没有**的黔东南本地假日，并做到**每年自动更新**。

订阅一次之后，每年 11–12 月州政府发布次年放假通知时，脚本会自动抓取、解析、重新生成日历，Mac 日历在刷新周期内自动同步，不需要你动手。

## 已收录

| 年份 | 州庆 | 苗年 | 侗年 |
|---|---|---|---|
| 2026 | 7/23（四）–7/24（五） | 11/15（日）+ 11/16（一）补假 | 12/9（三） |
| 2027 | 7/22（四）–7/23（五）* | 11/4（四） | 11/28（日）+ 11/29（一）补假 |

\* 2027 年州政府通知尚未发布，州庆为预估值；通知发布后会自动改成正式日期。

命名约定：法定假日标题带「（放假）」，含补假的标「（放假·补假）」；非放假的节庆带「（非放假）」。

另外附带 3 个非放假的民族节庆（日历标题带「非放假」，类别为「民族节庆」）：

| 节庆 | 农历 | 2026 | 2027 |
|---|---|---|---|
| 三月三（镇远报京） | 三月初三 | 4/19 | 4/9 |
| 姊妹节（台江·施秉） | 三月十五 | 5/1 | 4/21 |
| 芦笙会（黄平谷陇） | 九月二十七 | 11/5 | 10/26 |

## 工作原理

```
GitHub Actions（每周一 + 11/12 月每周四）
   ↓ 抓取 qdn.gov.cn「公示通告」列表
   ↓ 找到《…年节假日安排的通知》并解析州庆/苗年/侗年
   ↓ 更新 holidays.json → 生成 holidays.ics
   ↓ 提交回仓库 + 部署到 GitHub Pages
   ↓
Mac / iPhone 日历订阅该地址，自动刷新
```

- `qdn.gov.cn` 会拒绝境外 IP，所以脚本先直连，失败时自动改走 `r.jina.ai` 代理读取网页。
- 同一份通知只处理一次（对比 `holidays.json` 里的已有年份）。
- 每年 20 天一次的“心跳”提交，避免 GitHub 因 60 天无活动停用定时任务。
- 抓取或解析失败时，Actions 会失败并给你发邮件，线上旧数据不受影响。

## 一次性部署（约 5 分钟）

**1. 建一个公开仓库**

GitHub → New repository → 名称例如 `qdn-holidays` → 选 **Public** → Create。

**2. 上传本目录所有文件**

网页方式：仓库页 → Add file → Upload files → 把本目录里的**所有文件和文件夹**（包括隐藏的 `.github`）拖进去 → Commit。

命令行方式：

```bash
cd qdn-calendar
git init
git add .
git commit -m "init"
git branch -M main
git remote add origin https://github.com/<你的用户名>/qdn-holidays.git
git push -u origin main
```

**3. 允许 Actions 写仓库**

Settings → Actions → General → Workflow permissions → 选 **Read and write permissions** → Save。

**4. 开启 Pages**

Settings → Pages → Build and deployment → Source 选 **GitHub Actions**。

**5. 跑一次**

Actions → 「更新黔东南节假日日历」→ Run workflow（年份留空即可）。

跑完约 1 分钟，订阅地址生效：

```
https://<你的用户名>.github.io/qdn-holidays/holidays.ics
```

## 订阅日历

**Mac**：日历 App → 文件 → 新建日历订阅 → 粘贴上面的 https 链接 → 订阅 → 刷新频率建议「每小时」或「每天」。

**iPhone / iPad**：设置 → 日历 → 账户 → 添加账户 → 其他 → 添加已订阅的日历 → 粘贴链接。

**Android**：Google 日历网页版 → 其他日历 → 通过网址添加。

订阅后建议把颜色改成醒目的颜色（如红色），和「中国大陆节假日」区分开。

## 日常使用

- **什么都不用做**：每年通知发布后自动更新。
- **手动补录某一年**：Actions → Run workflow → year 填 `2028`。
- **改了 `holidays.json`**：本地执行 `python scripts/build_calendar.py` 后一起提交，或直接跑一次 workflow。
- **想加姊妹节、吃新节等非放假节庆**：在 `holidays.json` 里加条目即可（`build_calendar.py` 会自动生成事件）。

## 文件说明

| 文件 | 作用 |
|---|---|
| `holidays.json` | 数据源，按年份存州庆/苗年/侗年 |
| `holidays.ics` | 生成的日历文件（脚本产物，勿手改） |
| `index.html` | 订阅说明页（Pages 首页） |
| `status.json` | 上次检查时间、已处理年份 |
| `scripts/fetch_notice.py` | 抓取并解析州政府通知 |
| `scripts/build_calendar.py` | 生成并校验 ICS |
| `.github/workflows/update.yml` | 定时任务 |

## 数据来源

- 国务院办公厅节假日通知（全国部分由 iCloud 日历提供，本仓库不重复收录）
- 黔东南州政府「公示通告」：<https://www.qdn.gov.cn/xwzx_5871605/tzgg_5871613/gstg_5871614/>
- 《黔东南苗族侗族自治州自治条例》第六十八条：州庆 7 月 23 日放假 2 天；苗年（农历十月初七）、侗年（农历十一月初一）各放假 1 天；遇周六周日工作日补假。

本仓库为非官方整理，最终以州政府正式通知为准。
