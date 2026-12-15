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

普通图片接受 `gchat.qpic.cn`、`multimedia.nt.qq.com.cn` 和 `multimedia.nt.qq.com` 的 HTTPS 请求，旧图床的 HTTP 地址会升级到 HTTPS。群精华存储桶仅接受 `group-digest-pi-1251316161.file.myqcloud.com` 的单层 HTTPS 对象路径。群文件仅接受 `cqc-download.ftn.qq.com`、`tjc-download.ftn.qq.com` 和 `grouptalk.c2c.qq.com` 的 HTTPS `/ftn_handler/` 文件路径。脚本不跟随重定向，不打开消息里的本地文件路径。正文中的普通链接不会触发下载。

## 从已登录的本机 OneBot 读取

[腾讯 QQ 软件许可及服务协议](https://ti.qq.com/agreement/index.html) 第 8.2.5 和 8.3 条涉及未经授权的第三方取数和账号限制。小号和低频访问仍有风险。[NapCat 原仓库](https://github.com/NapNeko/NapCatQQ) 已宣布结束。优先使用已有的授权导出文件。

确认本机服务已经登录且只监听回环地址。可选择 NapCat 的 `onebot11.json`，或 NeroNet 的 `config/onebot_<账号>.json`。应恰好启用一个带令牌的 `127.0.0.1` HTTP 服务，使用根路径 `/` 和 `array` 消息格式。脚本不会搜索配置或启动 QQ。

```powershell
$group = Read-Host '请输入获准备份的群号'
$conf = Read-Host '请输入本机 OneBot 服务配置文件的完整路径'
python scripts/backup_qq_essence.py --group $group --onebot-config $conf --download --budget 5 --pack
```

其他兼容实现可将 `--onebot-config $conf` 换成 `--onebot-port 3000`，端口按本机配置调整。此时从环境变量 `ONEBOT_TOKEN` 读取可选的访问令牌。令牌只随本机 OneBot 请求发送。不要把令牌放在命令行、截图、Git 或聊天里。

1. 每次显式选择 OneBot 模式均会调用一次 `get_essence_msg_list`。去掉 `--download` 仅请求列表，仍会访问本机服务。
2. 优先读取列表的 `content`。只在缺少内容、有有效 `message_id` 且启用下载时调用 `get_msg`，再核对群号和消息 ID。不会用 `msg_seq` 代替 ID。
3. 先读合并转发内嵌内容。需要远端展开时仅在 OneBot 下载模式调用 `get_forward_msg`。相同转发 ID 在一次运行中只成功读取一次，遇到循环或过深嵌套就记录问题。
4. 图片优先使用响应里提供的大图链接。仅有明确的缩略图时仍保存预览并记录缺图。无法仅凭地址或分辨率保证返回的是原图。
5. 如需下载以文件形式发送的照片，在上面的下载命令末尾加 `--image-files`。脚本只会为该群精华直接附带的图片文件调用 `get_group_file_url`，不枚举群文件或查询转发中的文件 ID。取地址和取图片分别计入预算。只返回 IP、其他域名或缺少地址时记入待核对清单。NeroNet 明确返回文件不存在时，仅记录该附件失败。权限或网络异常仍会停止整轮联网。

[历史精华接口源码](https://github.com/Creep-debug/NapCatQQ/blob/72912f293924f43463b5976b01fc094a8ae11481/packages/napcat-onebot/action/group/GetGroupEssence.ts) 显示，服务端可能自行翻页并并行查询消息，部分消息 ID 由接口生成，未必能补查。脚本的请求计数不包含服务端自行发出的请求。不要循环请求全量列表。

### NeroNet 2.3.1 的只读检查

如只想确认精华列表里有多少图片，可以用下面的命令代替下载命令。它只向本机发一次列表请求。NeroNet 会自行分页，每页请求 50 条，20 页后仍未结束会报错。输出中 `records` 是处理的记录数，`linked_pictures` 是带可识别地址的普通图片位置数，`image_attachments` 是图片附件数。重复位置分别计数，地址是否有效要在实际下载时才能确认。未下载的图片会标记待处理。

```powershell
python scripts/backup_qq_essence.py --group $group --onebot-config $conf --budget 1
```

[NeroNet 的解析实现](https://github.com/RinkaSK/NeroNet/blob/v2.3.1/app/index.mjs#L29786-L29833)只保留普通图片的 `image_url`。上游只有缩略图时，接口可能返回空地址。部分分享或合并转发只返回文字摘要，无法据此还原转发 ID。新建的[占位消息](https://github.com/RinkaSK/NeroNet/blob/v2.3.1/app/index.mjs#L34345-L34361)在补查时可能返回 `NERONET_MESSAGE_NOT_FOUND`，脚本会记录后继续处理。

脚本的单群限制仅适用于本次备份。[NeroNet 的隐私说明](https://github.com/RinkaSK/NeroNet/blob/v2.3.1/PRIVACY.md)指出它会保存所接账号收发的消息。根据[部署说明](https://github.com/RinkaSK/NeroNet/blob/v2.3.1/docs/DEPLOY.md#L175-L231)，默认还会响应 `#状态`。建议使用获准的独立账号，关闭状态回复和无关服务。仅检查列表时可用节点的 `actionPolicy` 只允许 `get_essence_msg_list`，并用 `groupIds` 指定一个群。无需开放网页凭据接口。

## 看结果和补图

每个群的输出在 `incoming/qq-essence/backup/<群号>/`，整个 `incoming/` 已由 Git 忽略。保留目录结构，直接打开运行结束时显示的 `index.html`。

- `images/` 存放通过校验的原始文件字节，用 SHA-256 去重，内容相似的照片分别保留。
- `runs/<时间>/` 下有本次核对页、`index.json` 和 `failures.json`。每个图片位置都会保留。核对页可筛选含图片附件、重复图片或预览图的记录。内容完全相同的图片会标注其他出现位置。加 `--pack` 可按消息序号和图号生成去重的 `images.zip`，仅有预览的图片放进 `previews/`。没有图片时跳过打包。
- `cache.json` 只保存地址摘要与本地文件名或 404、410 状态。相同链接可以跳过已校验的文件和已知失效的请求。新地址可重新尝试。消息中的下载地址、接口令牌不写入索引。
- 默认不保存正文。需要文字时加 `--include-text`，会省略常见链接和部分敏感字段。仍需人工核对个人信息、图片元数据和公开权限，切勿直接把备份作为投稿材料。
- `--budget` 是本次脚本发出的接口与图片请求总数，默认 5，范围为 1 至 20。请求串行执行，间隔至少 5 秒。遇到拒绝访问、限流、异常网页或网络故障时停止联网。没有自动重试。
- 精华较多时，下载命令可加 `--confirm-batches`，让 `--budget` 限制每一批。达到上限后在终端输入 `y` 才会继续下一批，直接回车停止联网并写出报告。整个过程只读取一次列表，临时链接只保留在内存中。遇到权限或限流错误依然立即停止。
- 对顺序稳定的本地清单，可以使用 `--start N` 从第 N 条继续，或按原命令重跑利用缓存。实时列表可能重排，不能把序号当成稳定的消息 ID。保留旧索引核对差异。

退出码 0 表示本轮没有已知问题，1 表示索引中有待处理项，2 表示参数、配置或文件读写异常。测试命令只使用合成资料和本机模拟服务。

```powershell
python -m unittest discover -s scripts -p 'test_qq_essence.py' -v
```
