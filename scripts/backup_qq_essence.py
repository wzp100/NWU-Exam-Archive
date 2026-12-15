"""备份一个获准群的精华图片。默认离线，输出始终留在 incoming/ 下。"""
from __future__ import annotations

import argparse
import base64
import binascii
import html
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from qq_essence_media import (
    FORMATS, MAX_BYTES, Images, Network, Problem, image_url, likely_thumbnail, local_server,
    read_json, write_json,
)

ROOT = Path(__file__).resolve().parents[1] / "incoming" / "qq-essence" / "backup"
GROUP_FIELDS = ("group_id", "group_code", "groupCode", "groupId")
DEPTH = 6
MAX_PARTS = 5000
DATE = r"(?:\d{1,2}:\d{2}|昨天|前天|\d+天前|(?:\d{4}-)?\d{2}-\d{2})"
HEADER = re.compile(rf" {{3,}}[^\n]{{1,60}}? {DATE}发送·{DATE}由[^\n]{{1,35}}?设置")
IMAGE_NAME = re.compile(r"[^\r\n]+\.(?:png|jpe?g|webp|bmp|gif)", re.I)


def positive_id(value):
    return bool(isinstance(value, (int, str)) and re.fullmatch(r"[1-9][0-9]{0,18}", str(value)))


def check_group(obj, group):
    if not isinstance(obj, dict):
        raise Problem("消息格式无效")
    if any(str(obj[k]) != group for k in GROUP_FIELDS if k in obj):
        raise Problem("群号不符，已跳过")
    if obj.get("message_type") == "private":
        raise Problem("已跳过私聊")


def unpack(payload, group):
    """OneBot 响应、QQ群精华分页和 QQ Chat Exporter 的精华 JSON。"""
    if isinstance(payload, dict):
        check_group(payload, group)
        if (payload.get("status", "ok") != "ok" or payload.get("retcode", 0) != 0
                or payload.get("success") is False):
            raise Problem("导出的接口响应显示失败")
        payload = payload.get("data", payload)
    if isinstance(payload, dict):
        check_group(payload, group)
        payload = payload.get("msg_list", payload.get("messages"))
    if not isinstance(payload, list):
        raise Problem("未找到精华消息列表")
    if payload and all(isinstance(page, dict) and ("msg_list" in page or (
            isinstance(page.get("data"), dict) and "msg_list" in page["data"])) for page in payload):
        return [item for page in payload for item in unpack(page, group)]
    return payload


def captured_records(text):
    """恢复单次窗口导出的顺序，不能按相同日期和空正文合并图文卡片。"""
    if not isinstance(text, str) or "群精华" not in text:
        raise Problem("无法识别精华窗口记录")
    matches = list(HEADER.finditer(text))
    if not matches or len(matches) != text.count("发送·"):
        raise Problem("无法可靠拆分精华窗口记录")
    ends = [m.start() for m in matches[1:]] + [len(text)]
    rows = []
    for match, end in zip(matches, ends):
        body = text[match.end():end].strip().removesuffix("展开").strip()
        if IMAGE_NAME.fullmatch(body):
            rows.append({"image_names": [body]})
        else:
            rows.append({"text": body})
    return rows


def local_records(source, group):
    if source.is_dir():
        # 仅处理用户明确选中的单群图片目录。消息里的本地路径永远不会被打开。
        suffixes = {"." + ext for ext in FORMATS.values()} | {".jpeg"}
        return [p for p in sorted(source.iterdir()) if p.suffix.lower() in suffixes
                and p.is_file() and not p.is_symlink()]
    if source.suffix.lower() == ".txt":
        if source.stat().st_size > MAX_BYTES:
            raise Problem("链接清单过大")
        return [{"content": [{"type": "image", "url": line.strip()}]}
                for line in source.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    payload = read_json(source)
    if isinstance(payload, dict) and isinstance(payload.get("textInfo"), dict):
        check_group(payload, group)
        return captured_records(payload["textInfo"].get("document_text"))
    return unpack(payload, group)


def content(obj):
    for key in ("content", "msg_content", "message", "messages"):
        value = obj.get(key)
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, list) and not any(value):
            continue
        if isinstance(value, (list, dict, str)) and value:
            return value
    return None


def redact(text, token=""):
    if token:
        text = text.replace(token, "[已省略]")
    text = re.sub(r"(?i)(https?://|file://|www\.)\S+", "[链接已省略]", text)
    text = re.sub(r"(?i)(?:cookie|authorization)\s*[:=：][^\r\n]*", "[敏感字段已省略]", text)
    text = re.sub(r"(?i)(?:token|rkey|bearer|密码|提取码)\s*[:=：]?\s*\S+",
                  "[敏感字段已省略]", text)
    return text.replace("\x00", "").encode("utf-8", "replace").decode("utf-8")


class Archive:
    def __init__(self, group, images, include_text=False, image_files=False):
        self.group = group
        self.images = images
        self.net = images.network
        self.include_text = include_text
        self.expand = self.net.port is not None and images.download
        self.image_files = self.expand and image_files
        self.linked_pictures = 0
        self.attachments = 0
        self.lookups = {}
        self.rows = []
        self.failures = []

    def fail(self, row, where, reason):
        self.failures.append({"record": row["record"], "position": where, "reason": str(reason)})

    def lookup(self, action, **params):
        # 同一条精华或转发可能重复出现，已过期的 ID 也只查一次。
        key = (action, tuple(params.items()))
        if key not in self.lookups:
            try:
                self.lookups[key] = (self.net.onebot(action, **params), None)
            except Problem as exc:
                self.lookups[key] = (None, str(exc))
        result, error = self.lookups[key]
        if error:
            raise Problem(error)
        return result

    def save_picture(self, row, where, data, *, attachment=False):
        origin = "attachment" if attachment else "image"
        link = data.get("original_url") or data.get("image_url") or data.get("url")
        file = data.get("file")
        inline = isinstance(file, str) and file.startswith("base64://")
        if not link and isinstance(file, str) and file.startswith(("http://", "https://")):
            link = file
        thumb = data.get("image_thumbnail_url") or data.get("thumbnail_url") or data.get("thumb_url")
        if not attachment:
            # 统计有可识别地址的图片位置，不在索引里保留带签名的地址。
            for candidate in (link, thumb):
                if not candidate:
                    continue
                try:
                    image_url(candidate)
                except Problem:
                    continue
                self.linked_pictures += 1
                break
        if not (inline or link or thumb):
            raise Problem("图片缺少可下载地址")
        preview = bool(data.get("is_thumbnail") is True or data.get("is_preview") is True
                       or (link and link == thumb) or likely_thumbnail(link))
        if inline:
            try:
                decoded = base64.b64decode(file[9:], validate=True)
            except (ValueError, binascii.Error):
                raise Problem("内嵌图片编码无效") from None
            info = self.images.save(decoded)
            row["images"].append({"position": where, "source_type": origin, "preview": preview, **info})
            if preview:
                self.fail(row, where, "仅取得预览图")
            return
        if preview:
            thumb, link = link or thumb, None
        reason = ""
        info = None
        if link:
            try:
                info = self.images.fetch(link)
            except Problem as exc:
                if not thumb or thumb == link or self.net.stopped or str(exc) == "待下载":
                    raise
                reason = str(exc)
        preview = info is None
        if preview:
            try:
                info = self.images.fetch(thumb)
            except Problem as exc:
                raise Problem(f"{reason or '缺少大图地址'}，预览图{exc}") from None
            self.fail(row, where, (reason + "，" if reason else "") + "仅取得预览图")
        row["images"].append({"position": where, "source_type": origin, "preview": preview, **info})

    def attachment(self, row, where, data, *, top_level):
        # NeroNet 的 file 段使用 name。原始精华导出使用 file_name。
        name = data.get("file_name") or data.get("name")
        if not isinstance(name, str) or not IMAGE_NAME.fullmatch(name):
            raise Problem("已跳过非图片附件或文件名缺失的附件")
        self.attachments += 1
        link = data.get("file_url") or data.get("url")
        thumb = data.get("file_thumbnail_url")
        if not link and self.image_files and top_level:
            file_id = data.get("file_id")
            size = data.get("file_size")
            if positive_id(size) and int(size) > MAX_BYTES:
                raise Problem("图片附件超过 25 MiB")
            if isinstance(file_id, str) and re.fullmatch(r"/?[a-zA-Z0-9_-]{1,512}", file_id):
                params = {"group_id": self.group, "file_id": file_id}
                bus = data.get("busid", data.get("file_bus_id"))
                if positive_id(bus):
                    params["busid"] = int(bus)
                result = self.lookup("get_group_file_url", **params)
                check_group(result, self.group)
                link = result.get("url")
        if not link and not thumb:
            if top_level and data.get("file_id") and not self.image_files:
                raise Problem("图片附件只有文件 ID，未启用 --image-files")
            raise Problem("图片附件缺少可用的下载地址")
        self.save_picture(row, where, {"url": link, "thumbnail_url": thumb}, attachment=True)

    def forward(self, data, seen):
        embedded = content(data)
        if embedded:
            return embedded, seen
        ref = data.get("id") or data.get("res_id") or data.get("forward_id") or data.get("message_id")
        if (not isinstance(ref, (int, str)) or isinstance(ref, bool)
                or not re.fullmatch(r"[!-~]{1,1024}", str(ref)) or str(ref) == "0"):
            raise Problem("合并转发缺少有效 ID")
        ref = str(ref)
        if ref in seen:
            raise Problem("合并转发循环引用")
        if not self.expand:
            raise Problem("合并转发未展开")
        result = self.lookup("get_forward_msg", id=ref)
        if isinstance(result, dict):
            check_group(result, self.group)
            result = result.get("messages")
        if not isinstance(result, list) or not result:
            raise Problem("合并转发内容为空")
        return result, seen | {ref}

    def walk(self, row, parts, prefix="", seen=frozenset(), depth=0):
        if depth > DEPTH:
            raise Problem("合并转发超过深度限制")
        if not isinstance(parts, list):
            parts = [parts]
        for i, part in enumerate(parts, 1):
            where = prefix + str(i)
            self.remaining -= 1
            if self.remaining < 0:
                if self.remaining == -1:
                    self.fail(row, where, "单条精华展开后超过消息段上限")
                return
            try:
                if isinstance(part, str):
                    part = {"type": "text", "text": part}
                check_group(part, self.group)
                kind = part.get("type") or str(part.get("msg_type", ""))
                data = part.get("data", part)
                check_group(data, self.group)
                if kind in ("image", "3"):
                    self.save_picture(row, where, data)
                elif kind in ("file", "4") or ("file_name" in data and "file_thumbnail_url" in data):
                    self.attachment(row, where, data, top_level=depth == 0)
                elif kind in ("text", "1"):
                    text = data.get("text")
                    if isinstance(text, str) and text.strip():
                        if "[CQ:image," in text or "[CQ:forward," in text:
                            self.fail(row, where, "字符串消息含 CQ 码，请改用数组格式")
                        elif re.fullmatch(r"\[精华消息内容类型 -?\d+\]", text):
                            self.fail(row, where, "接口只返回内容类型占位符")
                        elif self.include_text:
                            row.setdefault("text", []).append(redact(text, self.net.token))
                elif kind == "forward":
                    children, refs = self.forward(data, seen)
                    self.walk(row, children, where + ".", refs, depth + 1)
                elif kind in ("node", ""):
                    children = content(data)
                    if not children:
                        raise Problem("消息节点没有内容")
                    self.walk(row, children, where + ".", seen, depth + 1)
                elif kind not in ("face", "at", "reply"):
                    self.fail(row, where, "非图文或未识别的消息段")
            except Problem as exc:
                self.fail(row, where, exc)
            except OSError:
                self.fail(row, where, "本地文件读写失败")

    def process(self, number, msg):
        self.remaining = MAX_PARTS
        row = {"record": number, "images": []}
        self.rows.append(row)
        try:
            if isinstance(msg, Path):
                if msg.stat().st_size > MAX_BYTES:
                    raise Problem("图片超过 25 MiB")
                info = self.images.save(msg.read_bytes())
                row["images"].append({"position": "1", "preview": False, **info})
                return
            check_group(msg, self.group)
            mid = msg.get("message_id")
            seq = msg.get("msg_seq", msg.get("msgSeq"))
            if positive_id(mid):
                row["message_id"] = str(mid)
            if positive_id(seq):
                row["msg_seq"] = str(seq)
            parts = content(msg)
            if not parts and ("image_names" in msg or "text" in msg):
                # 旧的窗口文字清单只有文件名。标记缺图，不按文件名猜 URL。
                parts = []
                if msg.get("text"):
                    parts.append({"type": "text", "text": msg["text"]})
                if isinstance(msg.get("image_names"), list):
                    parts.extend({"type": "image"} for _ in msg["image_names"])
            if not parts and positive_id(mid) and self.expand:
                detail = self.lookup("get_msg", message_id=int(mid))
                check_group(detail, self.group)
                if str(detail.get("group_id")) != self.group or str(detail.get("message_id", mid)) != str(mid):
                    raise Problem("补查结果无法核对群号或消息 ID")
                parts = content(detail)
            if not parts:
                raise Problem("正文缺失或无法补查")
            self.walk(row, parts)
        except Problem as exc:
            self.fail(row, "-", exc)
        except OSError:
            self.fail(row, "-", "本地文件读写失败")

    def report(self, pack=False):
        folder = self.images.folder
        run = folder / "runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        run.mkdir(parents=True)
        files = [pic for row in self.rows for pic in row["images"]]
        summary = {
            "records": len(self.rows), "images": len(files),
            "linked_pictures": self.linked_pictures, "image_attachments": self.attachments,
            "unique": len({pic["sha256"] for pic in files}), "new": self.images.new,
            "previews": sum(pic["preview"] for pic in files), "issues": len(self.failures),
            "requests": self.net.count, "stop": self.net.stopped,
        }
        if pack and files:
            summary["packed"] = pack_images(run, folder, self.rows)
        write_json(run / "index.json", {"group_id": self.group, "summary": summary, "records": self.rows})
        write_json(run / "failures.json", self.failures)
        write_gallery(run, self.rows, self.failures, summary)
        return run, summary


def pack_images(run, folder, rows):
    """按消息顺序打包，重复内容只放一份，预览图单独存放。"""
    seen = set()
    with zipfile.ZipFile(run / "images.zip", "x") as bundle:
        for preview in (False, True):
            for row in rows:
                for index, pic in enumerate(row["images"], 1):
                    if pic["preview"] != preview or pic["sha256"] in seen:
                        continue
                    seen.add(pic["sha256"])
                    file = folder / pic["file"]
                    name = f'{row["record"]:04d}-{index:02d}{file.suffix}'
                    if preview:
                        name = "previews/" + name
                    bundle.write(file, name)
    return len(seen)


def write_gallery(run, rows, failures, summary):
    """本地核对页只引用按内容命名的图片，保留重复文件对应的所有消息位置。"""
    occurrences = {}
    for row in rows:
        for n, pic in enumerate(row["images"], 1):
            occurrences.setdefault(pic["sha256"], []).append((row["record"], n))

    lines = ["""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>群精华图片核对</title><style>
*{box-sizing:border-box}
body{max-width:90rem;margin:auto;padding:clamp(14px,4vw,52px);color:#17372f;background:#f5f6f1;
font:16px/1.7 system-ui,"Microsoft YaHei",sans-serif}
h1{font:700 clamp(28px,5vw,44px)/1.4 SimSun,serif;letter-spacing:.04em;margin:.25em 0}
p{margin:.5rem 0}a{color:#006459;text-underline-offset:.2rem}a:focus-visible,input:focus-visible+label{outline:3px solid #86511c}
nav{display:flex;align-items:center;gap:1rem;flex-wrap:wrap;margin:1.2rem 0}
nav a:first-child{background:#006459;color:white;border-radius:.5rem;padding:.46rem .9rem;text-decoration:none}
small{color:#006459;font-weight:600}b,#issues{color:#86511c}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(8rem,1fr));gap:.7rem;margin:1rem 0}
.stats p{margin:0;background:#e2eee7;padding:.6rem 1rem;border-left:3px solid #006459}
.stats strong{display:block;font-size:1.7rem;line-height:1.35}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(18rem,100%),1fr));gap:1rem;margin:1rem 0}
article{background:white;overflow-wrap:anywhere;min-width:0;padding:1rem;border-radius:.75rem;border:1px solid #d9e2dc}
article:target,#issues:target{outline:3px solid #006459}
article h2{font-size:1rem;margin:0 0 .5rem}
figure{margin:0 0 .3rem}figure+figure{border-top:1px solid #d9e2dc;padding-top:1rem}
img{display:block;width:100%;height:18rem;object-fit:contain;background:#f6f6f1;border-radius:6px;margin:.5rem 0}
figcaption{font-size:.9rem;color:#49665a}figcaption b{display:block}
input{position:absolute;clip-path:inset(50%);height:1px;width:1px;overflow:hidden}
label{display:inline-block;margin:4px 6px 4px 0;padding:4px 15px;border:1px solid #becfc6;border-radius:2rem;cursor:pointer;background:white}
input:checked+label{color:white;background:#006459;border-color:#006459}
#attachments:checked~.grid article:not(.attachments),#duplicates:checked~.grid article:not(.duplicates),
#previews:checked~.grid article:not(.previews){display:none}
#issues{padding:1rem;border-radius:.75rem;background:#f6ecdd}#issues h2{margin:0;font-size:1.15rem}
footer{margin-top:2rem;border-top:1px solid #d5dfd8;padding-top:1rem;font-size:.9rem}
</style></head><body><header id="top"><small>本地归档　/　未公开</small><h1>群精华图片核对</h1>"""]
    lines.append('<div class="stats">')
    for key, label in [("records", "精华记录"), ("images", "已保存位置"), ("unique", "不同图片"),
                       ("previews", "仅有预览"), ("issues", "待核对项")]:
        lines.append(f'<p><strong>{summary[key]}</strong>{label}</p>')
    lines.append('</div>')
    lines.append(f'<p>普通图片中有 {summary["linked_pictures"]} 处带可识别的链接，'
                 f'另有 {summary["image_attachments"]} 个图片附件。点图可查看保存的版本。</p>')
    lines.append('<nav>')
    if summary.get("packed"):
        lines.append(f'<a href="images.zip" download>下载 {summary["packed"]} 张图片</a>')
    lines.append('<a href="index.json">图片索引</a><a href="failures.json">待核对清单</a>')
    if failures:
        lines.append('<a href="#issues">查看原因 ↓</a>')
    lines.append('</nav></header><main>')
    for key, label, show in [
        ("all", "全部记录", True),
        ("attachments", "图片附件", any(p.get("source_type") == "attachment" for r in rows for p in r["images"])),
        ("duplicates", "重复图片", summary["images"] > summary["unique"]),
        ("previews", "仅有预览", summary["previews"]),
    ]:
        if show:
            checked = " checked" if key == "all" else ""
            lines.append(f'<input type="radio" name="filter" id="{key}"{checked}><label for="{key}">{label}</label>')
    lines.append('<section class="grid">')
    for row in rows:
        number, photos = row["record"], row["images"]
        if not photos and not row.get("text"):
            continue
        classes = []
        if any(p.get("source_type") == "attachment" for p in photos):
            classes.append("attachments")
        if any(len(occurrences[p["sha256"]]) > 1 for p in photos):
            classes.append("duplicates")
        if any(p["preview"] for p in photos):
            classes.append("previews")
        lines.append(f'<article id="record-{number}" class="{" ".join(classes)}"><h2>第 {number:03d} 条</h2>')
        for text in row.get("text", []):
            lines.append(f"<p>{html.escape(text)}</p>")
        for n, pic in enumerate(photos, 1):
            url = "../../" + pic["file"]
            kind = "图片附件" if pic.get("source_type") == "attachment" else "图片"
            lines.append(f'<figure><a href="{url}"><img loading="lazy" src="{url}" '
                         f'alt="第 {number} 条{kind} {n}"></a><figcaption>{kind} {n}　'
                         f'{pic["width"]} × {pic["height"]}　{pic["bytes"] / 1024:.0f} KiB')
            if pic["preview"]:
                lines.append("<b>仅取得预览图</b>")
            duplicates = occurrences[pic["sha256"]]
            if len(duplicates) > 1:
                other = [f'<a href="#record-{r}">第 {r:03d} 条图 {i}</a>'
                         for r, i in duplicates if (r, i) != (number, n)]
                lines.append('<b>相同图片也见于' + "、".join(other) + '</b>')
            lines.append('</figcaption></figure>')
        lines.append("</article>")
    lines.append('</section></main>')
    if failures:
        lines.append('<section id="issues"><h2>待核对</h2><ul>')
        for issue in failures:
            label = f'第 {issue["record"]} 条 · {issue["position"]}' if issue["record"] else "本轮"
            lines.append(f'<li>{label}　{html.escape(issue["reason"])}</li>')
        lines.append('</ul></section>')
    lines.append('<footer>以消息序号和图号标记位置，按文件内容去重。'
                 '照片可能含有个人信息，清晰度和公开权限需人工核对。　'
                 '<a href="#top">回到顶部 ↑</a></footer></body></html>')
    (run / "index.html").write_text("\n".join(lines), encoding="utf-8")


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--group", required=True, help="只处理该群，须为正整数")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, nargs="+", help="精华 JSON、逐行图片链接 TXT 或单群图片目录")
    source.add_argument("--onebot-port", "--napcat-port", type=int, help="显式读取本机 OneBot 精华列表")
    source.add_argument("--onebot-config", type=Path, help="指定本机 NapCat 或 NeroNet 的 OneBot 配置")
    p.add_argument("--download", action="store_true", help="下载图片，接口模式下允许补查和展开转发")
    p.add_argument("--image-files", action="store_true", help="额外查询精华中图片附件的群文件地址")
    p.add_argument("--budget", type=int, default=5, help="本轮接口和图片请求总数，默认 5，最多 20")
    p.add_argument("--confirm-batches", action="store_true", help="每批达到预算后在终端确认是否继续，复用同一份列表")
    p.add_argument("--start", type=int, default=1, help="从第几条开始处理，默认 1")
    p.add_argument("--include-text", action="store_true", help="在本地索引中保留图文的文字部分")
    p.add_argument("--pack", action="store_true", help="将本轮不同图片按消息序号打成 ZIP")
    args = p.parse_args(argv)
    if not positive_id(args.group) or not 1 <= args.budget <= 20 or args.start < 1:
        p.error("请检查群号、请求上限（1 至 20）和起始序号（从 1 开始）")
    if args.onebot_port is not None and not 1 <= args.onebot_port <= 65535:
        p.error("本机端口超出范围")
    if args.image_files and (args.input or not args.download):
        p.error("--image-files 需要本机 OneBot 接口及 --download")
    if args.confirm_batches and (not args.download or not sys.stdin or not sys.stdin.isatty()):
        p.error("--confirm-batches 需要交互终端及 --download")
    return args


def confirm_batch(count, size):
    try:
        answer = input(f"已请求 {count} 次。是否继续下一批最多 {size} 次请求？输入 y 继续，回车停止联网。")
    except EOFError:
        return False
    return answer.strip().lower() == "y"


def main(argv=None):
    args = parse_args(argv)
    try:
        port, token = args.onebot_port, ""
        if args.onebot_config:
            port, token = local_server(args.onebot_config)
        elif port:
            token = os.environ.get("ONEBOT_TOKEN", "")
        net = Network(args.budget, port, token, confirm_batch=confirm_batch if args.confirm_batches else None)
        images = Images(ROOT / args.group, net, args.download)
        archive = Archive(args.group, images, args.include_text, args.image_files)
        try:
            if port:
                records = unpack(net.onebot("get_essence_msg_list", group_id=args.group), args.group)
            else:
                records = [row for src in args.input for row in local_records(src, args.group)]
            for number, msg in enumerate(records, 1):
                if number >= args.start:
                    archive.process(number, msg)
        except Problem as exc:
            archive.fail({"record": 0}, "-", exc)
        except KeyboardInterrupt:
            archive.fail({"record": 0}, "-", "已手动停止")
        run, summary = archive.report(args.pack)
        print(json.dumps(summary, ensure_ascii=False))
        print("本地索引", run / "index.html")
        return 1 if archive.failures else 0
    except Problem as exc:
        print(str(exc), file=sys.stderr)
    except (OSError, UnicodeError):
        print("本地读写失败，请检查文件、编码与权限。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
