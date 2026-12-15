"""只用合成消息、内存图片和本机模拟 OneBot，不连接 QQ。"""
import base64
import contextlib
import http.client
import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from email.message import Message
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

import backup_qq_essence as backup
import qq_essence_media as media


def png(color="white"):
    buffer = io.BytesIO()
    Image.new("RGB", (18, 26), color).save(buffer, "PNG")
    return buffer.getvalue()


URL = "https://gchat.qpic.cn/gchatpic_new/example/name/0?rkey=not-a-real-token"
THUMB = URL.replace("/0?", "/198?")
PIC = {"type": "image", "data": {"file": "", "url": URL}}
GROUP = "123456"


def response(data=b"", status=200, content_type="image/png"):
    result = Mock(status=status, headers=Message())
    result.headers["Content-Type"] = content_type
    result.getheader.return_value = str(len(data))
    result.read.side_effect = lambda limit: data[:limit]
    return contextlib.nullcontext(result)


class BackupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.port = 3100
        self.net = media.Network(5, self.port, "test-secret")
        self.folder = self.root / GROUP
        self.images = media.Images(self.folder, self.net, True)
        self.archive = backup.Archive(GROUP, self.images, include_text=True)
        for name, target in (("https", "http.client.HTTPSConnection"), ("sleep", "time.sleep")):
            m = patch(target)
            setattr(self, name, m.start())
            self.addCleanup(m.stop)
        self.cdn = self.https.return_value

    def run_cli(self, *args):
        output = io.StringIO()
        with patch.object(backup, "ROOT", self.root), contextlib.redirect_stdout(output):
            rc = backup.main(["--group", GROUP, *map(str, args)])
        run = sorted((self.folder / "runs").iterdir())[-1]
        data = media.read_json(run / "index.json")
        return rc, data, media.read_json(run / "failures.json")

    def check_private(self, *secrets):
        for file in self.folder.rglob("*"):
            if file.suffix in (".html", ".json"):
                text = file.read_text(encoding="utf-8")
                for value in secrets:
                    self.assertNotIn(value, text)

    def test_onebot_real_http_and_authenticated_images_separate(self):
        calls = []
        results = {
            "get_essence_msg_list": [
                {"message_id": 11, "content": [PIC]},
                {"message_id": 12, "content": []},
                {"message_id": 13, "content": [{"type": "forward", "data": {"id": "abc"}}]},
            ],
            "get_msg": {"group_id": int(GROUP), "message_id": 12, "message": [PIC]},
            "get_forward_msg": {"messages": [{"message": [PIC]}]},
        }

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                params = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, params, self.headers.get("Authorization")))
                buf = json.dumps({"status": "ok", "retcode": 0, "data": results[self.path[1:]]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(buf)

            def log_message(self, *args):
                pass

        self.cdn.getresponse.side_effect = [response(png())]
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with patch.dict(os.environ, ONEBOT_TOKEN="test-secret"):
                    rc, data, issues = self.run_cli("--onebot-port", server.server_port, "--download")
            finally:
                server.shutdown()
                worker.join(3)
        self.assertEqual((rc, issues), (0, []))
        self.assertEqual([c[:2] for c in calls], [
            ("/get_essence_msg_list", {"group_id": GROUP}),
            ("/get_msg", {"message_id": 12}), ("/get_forward_msg", {"id": "abc"}),
        ])
        self.assertTrue(all(c[2] == "Bearer test-secret" for c in calls))
        self.assertEqual(data["summary"]["requests"], 4)
        self.assertEqual(data["summary"]["images"], 3)
        self.assertEqual(data["summary"]["unique"], 1)
        self.cdn.request.assert_called_once_with("GET", URL.split(".cn")[1], None, {})
        self.assertEqual(self.sleep.call_count, 3)
        self.sleep.assert_called_with(5)
        self.check_private("test-secret", "not-a-real-token", "gchat.qpic.cn")

    def test_no_request_for_bad_id_or_provided_content(self):
        self.net.onebot = Mock()
        for n, value in enumerate([None, "0", 0, True, -1, "x", "01", 1.5]):
            self.archive.process(n, {"message_id": value, "msg_seq": 99, "content": []})
        self.archive.process(9, {"message_id": 3, "content": [{"type": "text", "data": {"text": "试题"}}]})
        self.archive.process(10, {"message_id": 5, "content": [{"type": "image", "data": {"file": "X:/bad"}}]})
        self.net.onebot.assert_not_called()
        self.assertEqual(len(self.archive.failures), 9)
        self.assertEqual(self.archive.rows[8]["text"], ["试题"])

    def test_wrong_group_rejected_in_wrapper_detail_and_nested_forward(self):
        with self.assertRaises(media.Problem):
            backup.unpack({"groupCode": 999, "messages": []}, GROUP)
        self.net.onebot = Mock(return_value={"group_id": 888, "message": [PIC]})
        self.archive.process(1, {"group_code": 999, "content": [PIC]})
        self.archive.process(2, {"message_id": 5})
        self.archive.process(3, {"content": [{"type": "forward", "data": {
            "id": "example", "content": [{"group_id": 999, "message": [PIC]}]}}]})
        self.archive.process(4, {"message_type": "private", "message": [PIC]})
        self.net.onebot.assert_called_once_with("get_msg", message_id=5)
        self.assertEqual(len(self.archive.failures), 4)
        self.https.assert_not_called()

    def test_forward_nodes_reuse_and_recursion(self):
        ref = {"type": "forward", "data": {"id": "ref"}}
        self.net.onebot = Mock(return_value={"messages": [
            {"type": "node", "data": {"content": [], "message": [PIC, ref]}}]})
        self.cdn.getresponse.side_effect = [response(png())]
        self.archive.process(1, {"content": [ref, ref]})
        self.net.onebot.assert_called_once_with("get_forward_msg", id="ref")
        self.assertEqual(len(self.archive.rows[0]["images"]), 2)
        self.assertEqual(len(self.archive.failures), 2)
        self.assertIn("循环", self.archive.failures[0]["reason"])
        deep = PIC
        for _ in range(10):
            deep = {"type": "node", "data": {"content": [deep]}}
        self.archive.process(2, {"content": [deep]})
        self.assertIn("深度", self.archive.failures[-1]["reason"])

    def test_bare_links_qce_and_group_page(self):
        txt = self.root / "urls.txt"
        txt.write_text(URL + "\n", encoding="utf-8-sig")
        qce = self.root / "qce.json"
        media.write_json(qce, {"groupCode": GROUP, "messages": [
            {"msgSeq": 123, "senderNick": "昵称", "content": [{"type": "image", "url": URL}]}]})
        page = self.root / "page.json"
        media.write_json(page, {"retcode": 0, "data": {"msg_list": [
            {"group_code": GROUP, "msg_content": [
                {"msg_type": 1, "text": "资料 " + URL}, {"msg_type": 3, "image_url": URL}]}]}})
        with patch.object(http.client, "HTTPConnection") as api:
            rc, index, issues = self.run_cli("--input", txt, qce, page)
            self.assertEqual((rc, len(issues), index["summary"]["requests"]), (1, 3, 0))
            self.assertTrue(all(f["reason"] == "待下载" for f in issues))
            self.https.assert_not_called()
            self.cdn.getresponse.side_effect = [response(png())]
            rc, index, issues = self.run_cli("--input", txt, qce, page, "--download")
            api.assert_not_called()
        self.assertEqual(index["records"][1]["msg_seq"], "123")
        self.assertEqual((rc, index["summary"]["images"], index["summary"]["unique"]), (0, 3, 1))
        self.check_private("昵称", "资料 ", "not-a-real-token")

    def test_failure_cache_and_preview(self):
        self.cdn.getresponse.side_effect = [response(status=404), response(png())]
        message = {"msg_content": [{"msg_type": 3, "image_url": URL, "image_thumbnail_url": THUMB}]}
        for _ in range(2):
            archive = backup.Archive(GROUP, media.Images(self.folder, self.net, True))
            archive.process(1, message)
            self.assertTrue(archive.rows[0]["images"][0]["preview"])
            self.assertIn("仅取得预览图", archive.failures[0]["reason"])
        self.assertEqual(self.net.count, 2)
        archive.process(2, {"content": [{"type": "image", "data": {"url": THUMB}}]})
        self.assertTrue(archive.rows[1]["images"][0]["preview"])
        self.assertEqual(self.net.count, 2)

    def test_embedded_images_multi_page_and_ordered_zip(self):
        blob = "base64://" + base64.b64encode(png()).decode()
        second = "base64://" + base64.b64encode(png("red")).decode()
        large = {"type": "image", "data": {"file": blob}}
        small = {"type": "image", "data": {"file": second, "is_preview": True}}
        first = {"group_code": GROUP, "msg_list": [{"content": [large, small]}]}
        path = self.root / "pages.json"
        media.write_json(path, [{"data": first}, {"msg_list": [{"message": [large]}]}])
        rc, index, issues = self.run_cli("--input", path, "--pack")
        self.assertEqual((rc, len(issues)), (1, 1))
        self.assertEqual(index["summary"]["packed"], 2)
        self.assertEqual(index["summary"]["images"], 3)
        self.assertEqual(index["summary"]["previews"], 1)
        self.assertEqual(index["summary"]["requests"], 0)
        self.https.assert_not_called()
        bundle, = (self.folder / "runs").glob("*/images.zip")
        gallery = (bundle.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="duplicates"', gallery)
        self.assertIn('id="previews"', gallery)
        self.assertIn('href="#record-2"', gallery)
        self.assertIn('href="#record-1"', gallery)
        self.assertIn('href="images.zip"', gallery)
        with zipfile.ZipFile(bundle) as z:
            self.assertEqual(z.namelist(), ["0001-01.png", "previews/0001-02.png"])
            self.assertEqual(z.read("0001-01.png"), png())
            self.assertEqual(z.read("previews/0001-02.png"), png("red"))
        self.check_private("base64://")
        large["data"]["file"] = "base64://??"
        self.archive.process(1, {"message": [large]})
        self.assertIn("编码无效", self.archive.failures[0]["reason"])

    def test_server_config_loopback_only_and_list_mode(self):
        path = self.root / "onebot11.json"
        server = {"enable": True, "host": "127.0.0.1", "port": self.port, "token": "test-secret"}
        for extra in [{"host": "0.0.0.0"}, {"port": True}, {"token": ""}, {"enable": False}]:
            media.write_json(path, {"network": {"httpServers": [{**server, **extra}]}})
            with self.assertRaises(media.Problem):
                media.local_server(path)
        media.write_json(path, {"network": {"httpServers": [server, server]}})
        with self.assertRaises(media.Problem):
            media.local_server(path)
        media.write_json(path, {"network": {"httpServers": [server]}})
        data = {"status": "ok", "retcode": 0, "data": [
            {"message_id": 1, "content": []}, {"message_id": 2, "content": [PIC]}]}
        with patch.object(http.client, "HTTPConnection") as api:
            api.return_value.getresponse.return_value = response(
                json.dumps(data).encode(), content_type="application/json")
            rc, index, issues = self.run_cli("--onebot-config", path)
            api.assert_called_once_with("127.0.0.1", self.port, timeout=30)
            method, action, _, headers = api.return_value.request.call_args.args
        self.assertEqual((method, action), ("POST", "/get_essence_msg_list"))
        self.assertEqual(headers["Authorization"], "Bearer test-secret")
        self.assertEqual((rc, index["summary"]["requests"], len(issues)), (1, 1, 2))
        self.check_private("test-secret", "not-a-real-token")
        self.https.assert_not_called()

    def test_neronet_local_settings(self):
        path = self.root / "onebot_test.json"
        node = {"name": "http-default", "host": "127.0.0.1", "port": self.port,
                "path": "/", "accessToken": "test-secret", "messageFormat": "array"}

        def config(*nodes):
            return {"mode": "snapshot", "networks": {"httpServers": list(nodes)}}

        media.write_json(path, config(node, {**node, "enabled": False}))
        self.assertEqual(media.local_server(path), (self.port, "test-secret"))
        for extra in ({"host": "0.0.0.0"}, {"enabled": False}, {"accessToken": ""},
                      {"path": "/custom"}, {"messageFormat": "string"}, {"port": False}):
            media.write_json(path, config({**node, **extra}))
            with self.assertRaises(media.Problem):
                media.local_server(path)
        for invalid in (config(node, node), config(None), {**config(node), "network": {}}):
            media.write_json(path, invalid)
            with self.assertRaises(media.Problem):
                media.local_server(path)

    def test_neronet_inventory_does_not_download_or_persist_links(self):
        path = self.root / "onebot_test.json"
        media.write_json(path, {"networks": {"httpServers": [
            {"host": "127.0.0.1", "port": self.port, "accessToken": "test-secret"}]}})
        records = [
            {"message_id": 1, "content": [PIC, PIC, {"type": "image", "data": {"url": ""}}]},
            {"message_id": 2, "content": [{"type": "file", "data": {
                "name": "样图.jpg", "file_id": "/id-secret", "file_size": 100, "busid": 102}}]},
            {"message_id": 3, "content": [{"type": "text", "data": {"text": "[精华消息内容类型 5]"}}]},
            {"message_id": 4, "group_id": 999, "content": [PIC]},
        ]
        with patch.object(http.client, "HTTPConnection") as api:
            payload = {"status": "ok", "retcode": 0, "data": records}
            api.return_value.getresponse.return_value = response(
                json.dumps(payload).encode(), content_type="application/json")
            rc, index, issues = self.run_cli("--onebot-config", path, "--budget", 1)
            api.return_value.request.assert_called_once()
            _, endpoint, args, headers = api.return_value.request.call_args.args
            self.assertEqual((endpoint, json.loads(args)), ("/get_essence_msg_list", {"group_id": GROUP}))
            self.assertEqual(headers["Authorization"], "Bearer test-secret")
        self.assertEqual(rc, 1)
        info = index["summary"]
        self.assertEqual((info["linked_pictures"], info["image_attachments"], info["images"]), (2, 1, 0))
        self.assertIn("占位符", issues[-2]["reason"])
        self.assertEqual(info["requests"], 1)
        self.https.assert_not_called()
        self.check_private("test-secret", "id-secret", "样图.jpg", "not-a-real-token")

    def test_neronet_stub_does_not_prevent_later_images(self):
        stub = {"status": "failed", "retcode": 100, "data": None, "wording": "NERONET_MESSAGE_NOT_FOUND"}
        records = [{"message_id": 11, "content": []}, {"message_id": 12, "content": [PIC]},
                   {"message_id": 13, "content": [{"type": "image", "data": {"file": "", "url": ""}}]}]
        replies = [{"status": "ok", "retcode": 0, "data": records}, stub]
        self.cdn.getresponse.return_value = response(png())
        with patch.object(http.client, "HTTPConnection") as api:
            api.return_value.getresponse.side_effect = [
                response(json.dumps(item).encode(), content_type="application/json") for item in replies]
            rc, index, issues = self.run_cli("--onebot-port", self.port, "--download")
            self.assertEqual(api.return_value.request.call_count, 2)
        self.assertEqual((rc, index["summary"]["unique"], index["summary"]["stop"]), (1, 1, ""))
        self.assertEqual([i["record"] for i in issues], [1, 3])
        self.assertIn("NeroNet", issues[0]["reason"])
        for action, code in [("get_msg", 1400), ("get_essence_msg_list", 100)]:
            net = media.Network(5, self.port)
            with patch.object(http.client, "HTTPConnection") as api:
                api.return_value.getresponse.return_value = response(
                    json.dumps({**stub, "retcode": code}).encode(), content_type="application/json")
                with self.assertRaises(media.Problem):
                    net.onebot(action)
                self.assertTrue(net.stopped)

    def test_neronet_file_lookup_is_optional_and_scoped(self):
        url = "https://cqc-download.ftn.qq.com/ftn_handler/AB12CD34/?fname=photo-id"
        info = {"file_id": "/photo-id", "name": "题目.jpg", "busid": 102, "file_size": 123}
        file = {"type": "file", "data": info}
        self.net.onebot = Mock(return_value={"url": url})
        self.archive.process(1, {"content": [file]})
        self.assertIn("--image-files", self.archive.failures[0]["reason"])
        archive = backup.Archive(GROUP, self.images, image_files=True)
        archive.process(2, {"group_id": 999, "content": [file]})
        archive.process(3, {"content": [{"type": "node", "data": {"content": [file]}}]})
        for n, fields in enumerate([{"name": "其他.pdf"}, {"file_size": media.MAX_BYTES + 1},
                                    {"file_id": "x?token=anything"}], 4):
            archive.process(n, {"content": [{"type": "file", "data": {**info, **fields}}]})
        self.net.onebot.assert_not_called()
        self.https.assert_not_called()
        self.cdn.getresponse.return_value = response(png())
        archive.process(7, {"content": [file, file]})
        self.net.onebot.assert_called_once_with(
            "get_group_file_url", group_id=GROUP, file_id="/photo-id", busid=102)
        self.cdn.request.assert_called_once_with("GET", "/ftn_handler/AB12CD34/?fname=photo-id", None, {})
        run, summary = archive.report()
        self.assertEqual((summary["images"], summary["unique"], summary["issues"]), (2, 1, 5))
        self.assertEqual(archive.rows[-1]["images"][0]["source_type"], "attachment")
        self.assertIn('id="attachments"', (run / "index.html").read_text(encoding="utf-8"))
        self.check_private("photo-id", "题目.jpg")
        for unsafe in [url.replace("https:", "http:"), url.replace("/ftn_handler/", "/other/"),
                       url.replace("AB12CD34", "unsafe"), url.replace("qq.com", "qq.com.example")]:
            with self.assertRaises(media.Problem):
                media.image_url(unsafe)

    def test_deleted_file_is_local_failure_but_denial_stops(self):
        def refused(reason, code=100):
            result = {"status": "failed", "retcode": code, "data": None,
                      "wording": f"NERONET_MEDIA_URL_FAILED: server refused (98765 {reason})"}
            return response(json.dumps(result).encode(), content_type="application/json")

        with patch.object(http.client, "HTTPConnection") as api:
            api.return_value.getresponse.side_effect = [
                refused("文件不存在"), refused("文件不存在", 1400), refused("权限不足")]
            with self.assertRaisesRegex(media.Problem, "群文件不存在"):
                self.net.onebot("get_group_file_url", group_id=GROUP, file_id="test")
            self.assertFalse(self.net.stopped)
            for _ in range(2):
                net = media.Network(2, self.port)
                with self.assertRaisesRegex(media.Problem, "停止联网"):
                    net.onebot("get_group_file_url", group_id=GROUP, file_id="test")
                self.assertTrue(net.stopped)

    def test_budget_resume_uses_validated_local_files(self):
        path = self.root / "list.txt"
        path.write_text(URL + "\n" + URL.replace("/name/", "/other/"), encoding="utf-8")
        self.cdn.getresponse.side_effect = [response(png()), response(png("red"))]
        rc, index, issues = self.run_cli("--input", path, "--download", "--budget", 1)
        self.assertEqual((rc, index["summary"]["new"], len(issues)), (1, 1, 1))
        self.assertIn("上限", issues[0]["reason"])
        rc, index, issues = self.run_cli("--input", path, "--download", "--budget", 1)
        self.assertEqual((rc, index["summary"]["new"], index["summary"]["unique"]), (0, 1, 2))
        rc, index, _ = self.run_cli("--input", path, "--start", 2)
        self.assertEqual((rc, index["records"][0]["record"], index["summary"]["requests"]), (0, 2, 0))
        self.assertEqual(self.cdn.request.call_count, 2)
        self.check_private("not-a-real-token", "qpic.cn")

    def test_confirmed_batches_keep_one_snapshot_and_stop_on_enter(self):
        data = [{"message_id": n, "content": [{"type": "image", "data": {
            "url": URL.replace("/name/", f"/photo-{n}/")}}]} for n in range(4)]
        payload = json.dumps({"status": "ok", "retcode": 0, "data": data}).encode()
        with patch.object(http.client, "HTTPConnection") as api, \
                patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=["y", ""]) as ask:
            api.return_value.getresponse.return_value = response(payload, content_type="application/json")
            self.cdn.getresponse.side_effect = [response(png()), response(png("red")), response(png("blue"))]
            rc, result, issues = self.run_cli("--onebot-port", self.port, "--download", "--budget", 2,
                                               "--confirm-batches")
            api.return_value.request.assert_called_once()
            self.assertEqual(ask.call_count, 2)
        self.assertEqual((rc, result["summary"]["requests"], result["summary"]["images"]), (1, 4, 3))
        self.assertEqual([item["record"] for item in issues], [4])
        self.assertIn("上限", issues[0]["reason"])
        self.check_private("not-a-real-token")

    def test_confirmation_cannot_restart_after_denial(self):
        confirm = Mock(return_value=True)
        network = media.Network(1, confirm_batch=confirm)
        self.cdn.getresponse.return_value = response(status=429)
        for link in (URL, THUMB):
            with self.assertRaises(media.Problem):
                network.download(link)
        self.assertEqual(network.count, 1)
        confirm.assert_not_called()
        with patch("builtins.input", side_effect=EOFError):
            self.assertFalse(backup.confirm_batch(5, 5))

    def test_forward_expansion_bounded(self):
        with patch.object(backup, "MAX_PARTS", 5):
            ref = {"type": "forward", "data": {"id": "abc"}}
            self.net.onebot = Mock(return_value={"messages": [
                {"message": [{"type": "text", "text": "文字"}] * 3}]})
            self.archive.process(1, {"content": [ref] * 100})
        self.net.onebot.assert_called_once()
        self.assertEqual(len(self.archive.failures), 1)
        self.assertIn("上限", self.archive.failures[0]["reason"])

    def test_duplicate_expired_messages_are_not_retried(self):
        self.net.onebot = Mock(side_effect=media.Problem("原消息不存在或已过期"))
        for n in range(2):
            self.archive.process(n, {"message_id": 123})
            self.archive.process(n, {"message": [{"type": "forward", "data": {"id": "123"}}]})
        self.assertEqual(self.net.onebot.call_count, 2)
        self.assertEqual(len(self.archive.failures), 4)

    def test_text_opt_in_still_filters_credentials(self):
        text = "资料 test-secret\nAuthorization: Bearer not-real\nCookie: account=private; id=3\n链接 " + URL
        self.archive.process(1, {"content": [{"type": "text", "text": text}]})
        self.archive.report()
        self.assertIn("资料", self.archive.rows[0]["text"][0])
        self.check_private("test-secret", "account=private", "not-real", "not-a-real-token", "rkey=")

    def test_image_attachment_thumbnail_is_not_full_size(self):
        self.cdn.getresponse.side_effect = [response(png())]
        self.archive.process(1, {"msg_content": [
            {"msg_type": 99, "file_name": "文件.JPG", "file_thumbnail_url": URL},
            {"msg_type": 99, "file_name": "资料.docx", "file_thumbnail_url": THUMB},
        ]})
        self.assertEqual(self.net.count, 1)
        self.assertTrue(self.archive.rows[0]["images"][0]["preview"])
        self.assertIn("仅取得预览图", self.archive.failures[0]["reason"])
        self.assertEqual(len(self.archive.failures), 2)

    def test_unexpected_response_type_and_partial_body_stop(self):
        data = png()
        self.cdn.getresponse.return_value = response(data, content_type="application/json")
        with self.assertRaisesRegex(media.Problem, "类型异常"):
            self.net.download(URL)
        reply = response(data)
        reply.__enter__().getheader.return_value = str(len(data) + 1)
        self.cdn.getresponse.return_value = reply
        with self.assertRaisesRegex(media.Problem, "不完整"):
            media.Network(1).download(URL)

    def test_api_error_hides_server_text_and_stops(self):
        failure = {"status": "failed", "retcode": 1403, "wording": "secret-" + URL}
        with patch.object(http.client, "HTTPConnection") as api:
            api.return_value.getresponse.return_value = response(
                json.dumps(failure).encode(), content_type="application/json")
            self.archive.process(1, {"message_id": 100})
            self.archive.process(2, {"message_id": 101, "content": [PIC]})
            api.return_value.request.assert_called_once()
        self.cdn.request.assert_not_called()
        run, summary = self.archive.report()
        self.assertEqual((summary["requests"], summary["issues"]), (1, 2))
        self.assertIn("get_msg", summary["stop"])
        self.check_private("test-secret", "secret-", "not-a-real-token")

    def test_only_named_images_and_no_text_injection(self):
        self.archive.process(1, {"text": "<script>123</script> " + URL, "image_names": ["a.png"]})
        self.archive.process(2, {"content": [{"type": "text", "data": {"text": "[CQ:forward,id=x]"}}]})
        run, info = self.archive.report()
        self.assertEqual(info["requests"], 0)
        self.assertEqual(info["issues"], 2)
        self.assertIn("&lt;script&gt;", (run / "index.html").read_text(encoding="utf-8"))
        self.check_private("not-a-real-token", "CQ:forward")

    def test_desktop_capture_preserves_empty_records_and_order(self):
        header = "     模拟昵称 2025-12-10发送·2025-12-11由管理员设置"
        rows = backup.captured_records("群精华-模拟" + header * 3 + "  abc...2.jpg" + header + " 补充 展开")
        self.assertEqual(rows, [{"text": ""}, {"text": ""}, {"image_names": ["abc...2.jpg"]},
                                {"text": "补充"}])
        with self.assertRaises(media.Problem):
            backup.captured_records("群精华 没有正确的分隔符 发送·")

    def test_local_assets_match_by_content_not_filename(self):
        directory = self.root / "本地素材"
        directory.mkdir()
        for n in ("一.jpg", "二.png"):
            (directory / n).write_bytes(png())
        (directory / "坏图.png").write_bytes(b"<html>")
        rc, index, issues = self.run_cli("--input", directory)
        self.assertEqual((rc, len(issues)), (1, 1))
        self.assertEqual((index["summary"]["unique"], index["summary"]["images"]), (1, 2))
        self.assertEqual(len(list(self.images.directory.glob("*.png"))), 1)
        self.assertEqual(self.run_cli("--input", directory)[1]["summary"]["new"], 0)
        self.https.assert_not_called()

    def test_guard_budget_and_status_stop(self):
        for status in (302, 401, 403, 429, 500, 503, 200):
            net = media.Network(3)
            self.cdn.getresponse.side_effect = [response(b"<html>verify</html>", status)]
            for url in (URL, THUMB):
                with self.assertRaises(media.Problem):
                    net.download(url)
            self.assertTrue(net.stopped)
            self.assertEqual(net.count, 1)
        net = media.Network(1)
        self.cdn.getresponse.side_effect = [response(png())]
        net.download(URL)
        with self.assertRaisesRegex(media.Problem, "上限"):
            net.download(THUMB)
        self.assertEqual(net.count, 1)

    def test_url_validation_and_storage(self):
        for url in ["file:///C:/Users", "https://127.0.0.1/test", "https://gchat.qpic.cn@localhost/i",
                    "https://gchat.qpic.cn:443/x", "https://gchat.qpic.cn.evil.example/img",
                    "https://gchat.qpic.cn//other", "https://[", "https://gchat.qpic.cn/\nvalue"]:
            with self.assertRaises(media.Problem):
                self.images.fetch(url)
        self.https.assert_not_called()
        self.assertEqual(media.image_url(URL.replace("https:", "http:")), URL)
        with self.assertRaises(media.Problem):
            self.net.onebot("send_msg")
        with patch.object(media, "MAX_BYTES", 2), self.assertRaises(media.Problem):
            self.images.save(png())
        with patch.object(media, "MAX_PIXELS", 2), self.assertRaises(media.Problem):
            self.images.save(png())
        photo = self.images.save(png())
        path = self.folder / photo["file"]
        path.write_bytes(b"keep")
        with self.assertRaises(media.Problem):
            self.images.save(png())
        self.assertEqual(path.read_bytes(), b"keep")

    def test_digest_bucket_and_group_file_hosts_are_narrow(self):
        bucket = "group-digest-pi-1251316161.file.myqcloud.com"
        direct = f"https://{bucket}/example_1-name.jpg"
        download = "https://tjc-download.ftn.qq.com/ftn_handler/0123ABCD/?fname=demo"
        for url in (direct, download):
            self.assertEqual(media.image_url(url), url)
        for unsafe in (direct.replace(bucket, "untrusted-001.file.myqcloud.com"),
                       direct.replace(bucket, bucket + ".example.org"),
                       direct.replace("https:", "http:"), direct + "/other",
                       f"https://{bucket}/..", f"https://{bucket}/%2f", f"https://{bucket}/",
                       download.replace("https:", "http:"), download.replace("ftn_handler", "other"),
                       download.replace("tjc-download", "other")):
            with self.assertRaises(media.Problem):
                self.images.fetch(unsafe)
        self.https.assert_not_called()
        self.cdn.getresponse.side_effect = [response(png()), response(png("red"))]
        self.archive.process(1, {"content": [{"type": "image", "data": {"url": direct}}]})
        self.net.onebot = Mock(return_value={"url": download})
        with_files = backup.Archive(GROUP, self.images, image_files=True)
        with_files.process(2, {"content": [{"type": "file", "data": {
            "file_id": "/demo", "name": "例子.png", "busid": 102}}]})
        self.assertEqual(self.net.count, 2)
        self.assertFalse(self.archive.failures or with_files.failures)
        self.check_private(bucket, "ftn_handler", "example_1-name")


if __name__ == "__main__":
    unittest.main()
