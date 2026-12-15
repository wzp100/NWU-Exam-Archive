"""群精华的本机 OneBot 读取、受限图片下载和按内容去重。"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

MAX_BYTES = 25 * 1024 * 1024
MAX_PIXELS = 40_000_000
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "BMP": "bmp"}
HOSTS = {"gchat.qpic.cn", "multimedia.nt.qq.com.cn", "multimedia.nt.qq.com"}
DIGEST_HOST = "group-digest-pi-1251316161.file.myqcloud.com"
FILE_HOSTS = {"cqc-download.ftn.qq.com", "tjc-download.ftn.qq.com", "grouptalk.c2c.qq.com"}
ACTIONS = {"get_essence_msg_list", "get_msg", "get_forward_msg", "get_group_file_url"}


class Problem(Exception):
    """可以写入报告的固定原因。不要传入服务端原文、地址、账号或令牌。"""


class MissingImage(Problem):
    def __init__(self, status):
        self.status = status
        super().__init__(f"图片不可用（HTTP {status}）")


def read_json(path: Path):
    if path.stat().st_size > MAX_BYTES:
        raise Problem("输入文件过大")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError):
        raise Problem("输入不是有效的 UTF-8 JSON") from None


def write_json(path: Path, obj):
    # 每次创建独立的临时文件，避免覆盖已有的同名 .tmp 或跟随其链接。
    stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    part = Path(stream.name)
    try:
        with stream:
            json.dump(obj, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def image_url(url: str) -> str:
    # 不信任群消息中的路径。只升级旧图床的 HTTP，不拼接资源 ID 或替换尺寸。
    if not isinstance(url, str) or not url.isascii() or re.search(r"[\x00-\x20\\\x7f#]", url):
        raise Problem("图片地址格式无效")
    try:
        parts = urlsplit(url)
    except ValueError:
        raise Problem("图片地址格式无效") from None
    host = parts.netloc.lower()
    if host == DIGEST_HOST:
        # 精华页使用专用的腾讯云存储桶，不能信任所有用户可创建的云存储域名。
        if (parts.scheme != "https" or not re.fullmatch(r"/[A-Za-z0-9_.-]+", parts.path)
                or parts.path in ("/.", "/..")):
            raise Problem("群精华图片地址格式无效")
    elif host in FILE_HOSTS:
        if parts.scheme != "https" or not re.fullmatch(r"/ftn_handler/[0-9a-fA-F]+/?", parts.path):
            raise Problem("群文件下载地址格式无效")
    elif host not in HOSTS:
        raise Problem("非允许的 QQ 图片地址")
    if (parts.scheme not in ("http", "https")
            or not parts.path.startswith("/") or parts.path.startswith("//") or len(url) > 8192):
        raise Problem("非允许的 QQ 图片地址")
    return parts._replace(scheme="https", netloc=host).geturl()


def likely_thumbnail(url):
    """只标记有明确缩略尺寸的旧图床链接，不凭图片分辨率认定原图。"""
    if not isinstance(url, str):
        return False
    return bool(re.match(r"^https?://gchat\.qpic\.cn/gchatpic_new/[^?]+/"
                         r"(?:100|140|198|220|320|400|640)(?:\?|$)", url, re.I))


def local_server(path: Path) -> tuple[int, str]:
    """只读取用户指定的 NapCat 或 NeroNet 服务配置，不读取 QQ 登录信息。"""
    conf = read_json(path)
    if not isinstance(conf, dict) or ("network" in conf) == ("networks" in conf):
        raise Problem("请选择一份 NapCat 或 NeroNet 的 OneBot 服务配置")
    try:
        if "networks" in conf:
            # NeroNet 2.3 省略 enabled 表示启用，默认监听回环地址。
            server, = [s for s in conf["networks"]["httpServers"] if s.get("enabled", True) is not False]
            if server.get("enabled", True) is not True or server.get("path", "/") != "/":
                raise Problem("NeroNet 需要启用根路径 / 的 HTTP 服务")
            if server.get("messageFormat", "array") != "array":
                raise Problem("请使用 NeroNet 的 array 消息格式")
            host, token = server.get("host", "127.0.0.1"), server["accessToken"]
        else:
            server, = [s for s in conf["network"]["httpServers"] if s["enable"] is True]
            host, token = server["host"], server["token"]
        port = server["port"]
        if (host == "127.0.0.1" and type(port) is int and 1 <= port <= 65535
                and isinstance(token, str) and re.fullmatch(r"[!-~]{1,1024}", token)):
            return port, token
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    raise Problem("配置须仅启用一个带令牌的 127.0.0.1 HTTP 服务")


class Network:
    """所有接口及图片共用一次运行的预算。无自动重试、重定向或系统代理。"""

    def __init__(self, budget: int, port: int | None = None, token: str = "", *, confirm_batch=None):
        self.budget = budget
        self.batch_size = budget
        self.confirm_batch = confirm_batch
        self.port = port
        self.token = token
        self.count = 0
        self.stopped = ""

    def stop(self, reason):
        self.stopped = reason
        raise Problem(reason)

    def request(self, connection, path, body=None, headers=None):
        if self.stopped:
            raise Problem("本轮联网已停止")
        if self.count >= self.budget:
            # 仅在显式开启分批确认时复用内存里的列表。拒绝后不再询问或发请求。
            if self.confirm_batch is None or not self.confirm_batch(self.count, self.batch_size):
                self.confirm_batch = None
                raise Problem("已达本轮请求上限")
            self.budget += self.batch_size
        if self.count:
            time.sleep(5)
        self.count += 1
        try:
            connection.request("POST" if body is not None else "GET", path, body, headers or {})
            with connection.getresponse() as response:
                if response.status != 200:
                    if response.status in (404, 410) and body is None:
                        raise MissingImage(response.status)
                    self.stop(f"HTTP {response.status}，已停止联网")
                mime = response.headers.get_content_type()
                if mime == "text/html":
                    self.stop("收到网页，已停止联网")
                if body is None and not (mime.startswith("image/") or mime == "application/octet-stream"):
                    self.stop("图片响应类型异常，已停止联网")
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    self.stop("响应超过 25 MiB，已停止联网")
                if data.lstrip().startswith((b"<", b"{", b"[")) and body is None:
                    self.stop("收到非图片响应，已停止联网")
                size = response.getheader("Content-Length")
                if size and size != str(len(data)):
                    self.stop("响应不完整，已停止联网")
                return data
        except (OSError, http.client.HTTPException, ValueError):
            self.stop("网络、证书或响应异常，已停止联网")
        finally:
            connection.close()

    def onebot(self, action: str, **params):
        if action not in ACTIONS or self.port is None:
            raise Problem("未启用该接口")
        headers = {"Content-Type": "application/json"}
        if self.token:
            if not re.fullmatch(r"[!-~]{1,1024}", self.token):
                raise Problem("本机接口令牌格式异常")
            headers["Authorization"] = "Bearer " + self.token
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        raw = self.request(conn, "/" + action, json.dumps(params).encode(), headers)
        try:
            result = json.loads(raw)
        except (ValueError, RecursionError):
            self.stop("本机接口未返回有效 JSON")
        if (not isinstance(result, dict) or result.get("status") != "ok"
                or result.get("retcode") != 0 or "data" not in result):
            if action != "get_essence_msg_list" and isinstance(result, dict):
                reason = result.get("wording") or result.get("message")
                # NeroNet 为旧精华建立占位 ID，get_msg 可能查不到对应的完整消息。
                if (action == "get_msg" and result.get("status") == "failed"
                        and result.get("retcode") == 100 and reason == "NERONET_MESSAGE_NOT_FOUND"):
                    raise Problem("NeroNet 未保存完整消息，无法补查")
                if (action == "get_group_file_url" and result.get("status") == "failed"
                        and result.get("retcode") == 100 and isinstance(reason, str)
                        and re.fullmatch(r"NERONET_MEDIA_URL_FAILED: server refused \(-?\d+ 文件不存在\)", reason)):
                    raise Problem("群文件不存在")
                if reason in ("消息不存在", "消息不存在或已过期", "消息已过期或者为内层消息，无法获取转发消息"):
                    raise Problem("原消息不存在或已过期")
            self.stop(f"{action} 失败，已停止联网")
        return result["data"]

    def download(self, url):
        parts = urlsplit(image_url(url))
        conn = http.client.HTTPSConnection(parts.netloc, timeout=15)
        target = parts.path + ("?" + parts.query if parts.query else "")
        return self.request(conn, target)


def inspect_image(data: bytes):
    """按实际文件格式验图，原字节不做转码。"""
    if len(data) > MAX_BYTES:
        raise Problem("图片超过 25 MiB")
    try:
        with Image.open(io.BytesIO(data), formats=list(FORMATS)) as im:
            if im.width * im.height > MAX_PIXELS:
                raise Problem("图片像素过多")
            ext = FORMATS[im.format]
            width, height = im.size
            im.verify()
        with Image.open(io.BytesIO(data), formats=list(FORMATS)) as im:
            im.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise Problem("图片无效、损坏或格式不支持") from None
    digest = hashlib.sha256(data).hexdigest()
    return {"file": f"images/{digest}.{ext}", "sha256": digest,
            "width": width, "height": height, "bytes": len(data)}


class Images:
    def __init__(self, folder: Path, network: Network, download: bool):
        self.folder = folder
        self.network = network
        self.download = download
        self.directory = folder / "images"
        if self.directory.resolve() != self.directory.absolute():
            raise Problem("输出目录含有路径重定向")
        self.directory.mkdir(parents=True, exist_ok=True)
        self.cache_path = folder / "cache.json"
        if (self.cache_path.is_symlink() or (folder / "runs").resolve() != (folder / "runs").absolute()):
            raise Problem("索引文件或输出目录含有路径重定向")
        self.cache = read_json(self.cache_path) if self.cache_path.exists() else {}
        if not isinstance(self.cache, dict):
            raise Problem("本地图片缓存索引无效")
        self.new = 0

    def save(self, data):
        info = inspect_image(data)
        dest = self.folder / info["file"]
        try:
            stream = dest.open("xb")
        except FileExistsError:
            if (dest.is_symlink() or not dest.is_file()
                    or dest.stat().st_size != len(data) or dest.read_bytes() != data):
                raise Problem("同名文件校验不符，已保留原文件")
        else:
            try:
                with stream:
                    stream.write(data)
            except BaseException:
                dest.unlink(missing_ok=True)
                raise
            self.new += 1
        return info

    def fetch(self, value):
        url = image_url(value)
        key = hashlib.sha256(url.encode()).hexdigest()
        old = self.cache.get(key)
        if old in (404, 410):
            raise MissingImage(old)
        if isinstance(old, str) and re.fullmatch(r"[0-9a-f]{64}\.(jpg|png|gif|webp|bmp)", old):
            path = self.directory / old
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_BYTES:
                info = inspect_image(path.read_bytes())
                if info["file"] == "images/" + old:
                    return info
                raise Problem("缓存文件校验不符")
        if not self.download:
            raise Problem("待下载")
        try:
            data = self.network.download(url)
            info = self.save(data)
        except MissingImage as error:
            self.cache[key] = error.status
            write_json(self.cache_path, self.cache)
            raise
        self.cache[key] = Path(info["file"]).name
        write_json(self.cache_path, self.cache)
        return info
