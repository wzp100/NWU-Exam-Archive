# 备份一个 QQ 群的精华图片

只处理账号有权访问且获准备份的资料。首次使用先在仓库根目录执行 `python -m pip install -r requirements.txt`，需要 Python 3.10 或更新版本。下方命令使用 PowerShell。

## 已有图片或导出文件

选择只含目标群精华的文件夹、JSON 或图片直链清单。没有群号的导出文件、图片目录和 TXT 无法自动核实来源，需要使用人确认归属。脚本会跳过标有其他群号的记录和私聊消息。

```powershell
$group = Read-Host '请输入获准备份的群号'
python scripts/backup_qq_essence.py --group $group --input incoming/photos --pack
```

图片目录只读取第一层。也可以把 `incoming/photos` 换成以下输入。

| 输入 | 处理方式 |
| --- | --- |
| 精华 JSON | 支持 OneBot 数组或响应包、`msg_list` 分页、含 `messages` 的导出和内嵌图片 |
| UTF-8 TXT | 每行一条从该群精华取得的 QQ 图片地址。不要放网页、Cookie 或账号令牌 |
| 旧窗口的 `textInfo.document_text` | 选择一份加载完整的记录。保留同日的空卡片和文件名占位，不能由此还原图片地址 |

`--input` 可以同时指定多个同群文件，按传入顺序处理。默认不联网。加 `--download` 后，脚本可以直接下载导出中的图片，无需安装 NapCat。

```powershell
python scripts/backup_qq_essence.py --group $group --input incoming/essence.json --download --budget 5 --pack
```

只接受 `gchat.qpic.cn`、`multimedia.nt.qq.com.cn` 和 `multimedia.nt.qq.com` 的 HTTPS 图片请求。旧 HTTP 地址会升级到 HTTPS。不跟随重定向，不打开消息里出现的本地文件路径。正文中的普通链接不会触发下载。

## 从已登录的本机 OneBot 读取

[腾讯 QQ 软件许可及服务协议](https://ti.qq.com/agreement/index.html) 第 8.2.5 和 8.3 条涉及未经授权的第三方取数和账号限制。小号和低频访问仍有风险。[NapCat 原仓库](https://github.com/NapNeko/NapCatQQ) 已宣布结束。优先使用已有的授权导出文件。

确认本机服务已经登录且只监听回环地址。以下示例直接读取用户指定的 NapCat 配置，要求恰好一个启用的 HTTP 服务，地址为 `127.0.0.1` 且已设置令牌。保持消息格式为 `array`。

```powershell
$conf = Read-Host '请输入本机 onebot11.json 完整路径'
python scripts/backup_qq_essence.py --group $group --onebot-config $conf --download --budget 5 --pack
```

其他兼容实现可将 `--onebot-config $conf` 换成 `--onebot-port 3000`，端口按本机配置调整。此时从环境变量 `ONEBOT_TOKEN` 读取可选的访问令牌。令牌只随本机 OneBot 请求发送。不要把令牌放在命令行、截图、Git 或聊天里。

1. 每次显式选择 OneBot 模式均会调用一次 `get_essence_msg_list`。去掉 `--download` 仅请求列表，仍会访问本机服务。
2. 优先读取列表的 `content`。只在缺少内容、有有效 `message_id` 且启用下载时调用 `get_msg`，再核对群号和消息 ID。不会用 `msg_seq` 代替 ID。
3. 先读合并转发内嵌内容。需要远端展开时仅在 OneBot 下载模式调用 `get_forward_msg`。相同转发 ID 在一次运行中只成功读取一次，遇到循环或过深嵌套就记录问题。
4. 图片优先使用响应里提供的大图链接。仅有明确的缩略图时仍保存预览并记录缺图。无法仅凭地址或分辨率保证返回的是原图。

[历史精华接口源码](https://github.com/Creep-debug/NapCatQQ/blob/72912f293924f43463b5976b01fc094a8ae11481/packages/napcat-onebot/action/group/GetGroupEssence.ts) 显示，服务端可能自行翻页并并行查询消息，部分消息 ID 由接口生成，未必能补查。脚本的请求计数不包含服务端自行发出的请求。不要循环请求全量列表。

## 看结果和补图

每个群的输出在 `incoming/qq-essence/backup/<群号>/`，整个 `incoming/` 已由 Git 忽略。保留目录结构，直接打开运行结束时显示的 `index.html`。

- `images/` 存放通过校验的原始文件字节，用 SHA-256 去重，内容相似的照片分别保留。
- `runs/<时间>/` 下有本次核对页、`index.json` 和 `failures.json`。每个图片位置都会保留。加 `--pack` 可按消息序号生成去重的 `images.zip`，仅有预览的图片放进 `previews/`。没有图片时跳过打包。
- `cache.json` 只保存地址摘要与本地文件名或 404、410 状态。相同链接可以跳过已校验的文件和已知失效的请求。新地址可重新尝试。消息中的下载地址、接口令牌不写入索引。
- 默认不保存正文。需要文字时加 `--include-text`，会省略常见链接和部分敏感字段。仍需人工核对个人信息、图片元数据和公开权限，切勿直接把备份作为投稿材料。
- `--budget` 是本次脚本发出的接口与图片请求总数，默认 5，范围为 1 至 20。请求串行执行，间隔至少 5 秒。遇到拒绝访问、限流、异常网页或网络故障时停止联网。没有自动重试。
- 对顺序稳定的本地清单，可以使用 `--start N` 从第 N 条继续，或按原命令重跑利用缓存。实时列表可能重排，不能把序号当成稳定的消息 ID。保留旧索引核对差异。

退出码 0 表示本轮没有已知问题，1 表示索引中有待处理项，2 表示参数、配置或文件读写异常。测试命令只使用合成资料和本机模拟服务。

```powershell
python -m unittest discover -s scripts -p 'test_qq_essence.py' -v
```
